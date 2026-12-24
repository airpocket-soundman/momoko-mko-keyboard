// Hardware-independent keyboard logic.  Everything is constexpr so that
// logic_test.cpp can check it while compiling, on every board.
#pragma once
#include <stdint.h>

namespace mko {

constexpr int kKeyCount = 3;                              // M, K, O
constexpr uint8_t kUsage[kKeyCount] = {0x10, 0x0E, 0x12}; // HID usage ids
constexpr uint8_t kMaskM = 1, kMaskK = 2, kMaskO = 4;
constexpr uint8_t kPairChord = kMaskM | kMaskO;
constexpr uint8_t kDriveChord = kMaskM | kMaskK;

constexpr uint32_t kDebounceMs = 5;
constexpr uint8_t kHueStep = 33;       // hue advance per press, of 256

// A reading counts once it has been stable for kDebounceMs.
class Debouncer {
 public:
  // raw / return value: one bit per key, 1 = pressed.
  constexpr uint8_t update(uint8_t raw, uint32_t now) {
    for (int i = 0; i < kKeyCount; i++) {
      const uint8_t bit = 1 << i;
      if ((raw ^ raw_) & bit) {
        since_[i] = now;
      } else if (((raw ^ state_) & bit) && now - since_[i] >= kDebounceMs) {
        state_ ^= bit;
      }
    }
    raw_ = raw;
    return state_;
  }

 private:
  uint8_t raw_ = 0, state_ = 0;
  uint32_t since_[kKeyCount] = {};
};

enum class Link : uint8_t { None, Usb, Ble };

// Decides where the keys go: USB when a computer is there, else Bluetooth.
class Router {
 public:
  struct Step {
    Link release;    // send "nothing pressed" here first (None = skip)
    Link link;       // send `keys` here (None = nothing to send)
    uint8_t keys;
  };

  constexpr Step update(uint8_t pressed, bool usb_ready, bool ble_ready) {
    const Link want = usb_ready ? Link::Usb : ble_ready ? Link::Ble : Link::None;
    Step step{Link::None, Link::None, 0};
    if (want != active_) {
      const bool old_alive = (active_ == Link::Usb && usb_ready) ||
                             (active_ == Link::Ble && ble_ready);
      if (sent_ && old_alive) step.release = active_;
      active_ = want;
      sent_ = 0;
      held_over_ = pressed;  // a key held across a switch must not retype
    }
    held_over_ &= pressed;
    const uint8_t keys = pressed & ~held_over_;
    if (active_ != Link::None && keys != sent_) {
      step.link = active_;
      step.keys = keys;
    }
    return step;
  }

  // Call when the report in Step went out; otherwise it is offered again.
  constexpr void sent(uint8_t keys) { sent_ = keys; }
  constexpr Link active() const { return active_; }

 private:
  Link active_ = Link::None;
  uint8_t sent_ = 0, held_over_ = 0;
};

// ---------------------------------------------------------------- modes
// Hold K         -> Select: press M/K/O for channel 1/2/3.
// Hold M + O     -> Pair:   press M/K/O for the channel to pair;
//                           hold M + O again to cancel.
// Hold M + K     -> ShowDrive: offer the settings page as a USB drive.
// Select and Pair end in Confirm, which blinks twice while typing already works.
enum class Mode : uint8_t { Normal, Select, Pair, Confirm };
enum class Event : uint8_t { None, SelectChannel, PairChannel, CancelPair, ShowDrive };

constexpr uint32_t kMuteMs = 200;  // stops the computer's key repeat
constexpr uint32_t kSelectHoldMs = 2000;
constexpr uint32_t kPairHoldMs = 3000;
constexpr uint32_t kDriveHoldMs = 3000;
constexpr uint32_t kCancelHoldMs = 2000;
constexpr uint32_t kSelectTimeoutMs = 10000;
constexpr uint32_t kPairTimeoutMs = 120000;
constexpr uint32_t kConfirmMs = 600;

class ModeControl {
 public:
  // Without Bluetooth only the drive chord works.
  constexpr explicit ModeControl(bool ble = true) : ble_(ble) {}
  constexpr void hold_times(uint32_t select_ms, uint32_t pair_ms) {
    select_ms_ = select_ms;
    pair_ms_ = pair_ms;
  }

  struct Step {
    Event event;
    uint8_t channel;  // 0..2, for the event
    uint8_t typing;   // keys that should reach the computer
  };

  constexpr Step update(uint8_t pressed, uint8_t current, uint32_t now) {
    Step step{Event::None, 0, 0};
    const uint8_t fresh = pressed & ~last_;
    last_ = pressed;
    muted_ &= pressed;
    if (!pressed) blocked_ = false;
    if (pressed != hold_) {
      hold_ = pressed;
      hold_since_ = now;
    }
    const uint32_t held = blocked_ ? 0 : now - hold_since_;

    switch (mode_) {
      case Mode::Normal:
        channel_ = current;
        if (held >= kMuteMs &&
            (pressed == kDriveChord ||
             (ble_ && (pressed == kMaskK || pressed == kPairChord))))
          muted_ |= pressed;
        if (pressed == kDriveChord && held >= kDriveHoldMs) {
          step.event = Event::ShowDrive;
          blocked_ = true;
        } else if (!ble_) {
          break;
        } else if (pressed == kMaskK && held >= select_ms_) {
          enter(Mode::Select, now);
        } else if (pressed == kPairChord && held >= pair_ms_) {
          enter(Mode::Pair, now);
          step.event = Event::PairChannel;
        }
        break;
      case Mode::Select:
        if (fresh) {
          channel_ = first_key(fresh);
          step.event = Event::SelectChannel;
          enter(Mode::Confirm, now);
        } else if (now - since_ >= kSelectTimeoutMs) {
          enter(Mode::Normal, now);
        }
        break;
      case Mode::Pair:
        if ((pressed == kPairChord && held >= kCancelHoldMs) ||
            now - since_ >= kPairTimeoutMs) {
          channel_ = current;
          step.event = Event::CancelPair;
          enter(Mode::Normal, now);
        } else if (fresh) {
          channel_ = first_key(fresh);
          since_ = now;
          step.event = Event::PairChannel;
        }
        break;
      case Mode::Confirm:
        if (now - since_ >= kConfirmMs) mode_ = Mode::Normal;
        break;
    }
    step.channel = channel_;
    if (mode_ == Mode::Normal || mode_ == Mode::Confirm)
      step.typing = pressed & ~muted_;
    return step;
  }

  // The settings page can start and stop pairing too.
  constexpr void begin_pair(uint8_t channel, uint32_t now) {
    enter(Mode::Pair, now);
    channel_ = channel;
  }
  constexpr void cancel(uint32_t now) {
    if (mode_ != Mode::Normal) enter(Mode::Normal, now);
  }
  constexpr void paired(uint32_t now) {
    if (mode_ == Mode::Pair) enter(Mode::Confirm, now);
  }
  constexpr Mode mode() const { return mode_; }
  constexpr uint8_t channel() const { return channel_; }

  // Light of the selected channel's key.
  constexpr bool key_light(uint32_t now) const {
    const uint32_t t = now - since_;
    switch (mode_) {
      case Mode::Select: return true;
      case Mode::Pair: return t / 250 % 2 == 0;
      case Mode::Confirm: return t < kConfirmMs && t / 150 % 2 == 0;
      default: return false;
    }
  }
  // Same message on the XIAO's own LED: as many flashes as the channel
  // number, then a pause.  Fast flashes = pairing.
  constexpr bool board_light(uint32_t now) const {
    if (mode_ == Mode::Confirm) return key_light(now);
    if (mode_ == Mode::Normal) return false;
    const uint32_t beat = mode_ == Mode::Pair ? 200 : 400;
    const uint32_t t = (now - since_) % (beat * (channel_ + 1) + 800);
    return t < beat * (channel_ + 1) && t % beat < beat / 2;
  }

 private:
  static constexpr uint8_t first_key(uint8_t keys) {
    return keys & 1 ? 0 : keys & 2 ? 1 : 2;
  }
  constexpr void enter(Mode mode, uint32_t now) {
    mode_ = mode;
    since_ = now;
    muted_ = last_;    // keys used for the menu are not typed
    blocked_ = true;   // and cannot start another hold until released
  }

  bool ble_;
  uint32_t select_ms_ = kSelectHoldMs, pair_ms_ = kPairHoldMs;
  Mode mode_ = Mode::Normal;
  uint8_t channel_ = 0, last_ = 0, muted_ = 0, hold_ = 0;
  bool blocked_ = true;  // ignore keys held since power-on
  uint32_t hold_since_ = 0, since_ = 0;
};

// ------------------------------------------------------------- channels
struct Address {  // 6 bytes as sent over the air, plus the type
  uint8_t bytes[6] = {};
  uint8_t type = 0;
  constexpr bool operator==(const Address& o) const {
    for (int i = 0; i < 6; i++)
      if (bytes[i] != o.bytes[i]) return false;
    return type == o.type;
  }
};

// Remembers who is paired on which channel.  Every channel has its own
// Bluetooth address, renewed on each pairing, so a computer only ever
// finds the channel it belongs to.  Stored in flash as is.
struct ChannelBook {
  uint32_t magic = kMagic;
  uint8_t current = 0;
  uint8_t paired[kKeyCount] = {};
  Address own[kKeyCount];
  Address peer[kKeyCount];

  static constexpr uint32_t kMagic = 0x4D4B4F31;  // "MKO1"
  constexpr bool valid() const {
    return magic == kMagic && current < kKeyCount;
  }
  // Records a new pairing.  Returns true if `old` is not used any more
  // and its keys should be erased.
  constexpr bool pair(uint8_t ch, const Address& self, const Address& host,
                      Address& old) {
    const bool had = paired[ch];
    old = peer[ch];
    // A host keeps one set of keys for us: it can only be on one channel.
    for (int i = 0; i < kKeyCount; i++)
      if (paired[i] && peer[i] == host) paired[i] = 0;
    own[ch] = self;
    peer[ch] = host;
    paired[ch] = 1;
    current = ch;
    return had && !(old == host);
  }
};

struct Report {  // boot keyboard layout
  uint8_t modifiers = 0, reserved = 0, keys[6] = {};
};

struct Rgb {
  uint8_t r, g, b;
  constexpr bool operator==(const Rgb& o) const {
    return r == o.r && g == o.g && b == o.b;
  }
};

constexpr Rgb hue_to_rgb(uint8_t hue, uint8_t level) {
  const int x = hue * 6;                    // 0..1530, 256 per sector
  const uint8_t up = (x & 255) * level / 255;
  const uint8_t down = level - up;
  switch (x >> 8) {
    case 0: return {level, up, 0};
    case 1: return {down, level, 0};
    case 2: return {0, level, up};
    case 3: return {0, down, level};
    case 4: return {up, 0, level};
    default: return {level, 0, down};
  }
}

}  // namespace mko
