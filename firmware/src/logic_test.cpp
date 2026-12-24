// Compile-time tests: a failure stops the build.
#include "settings.h"

namespace mko {
namespace {

constexpr bool debounce() {
  Debouncer d;
  if (d.update(0, 0) != 0) return false;
  if (d.update(kMaskM, 10) != 0) return false;         // edge
  if (d.update(0, 12) != 0) return false;              // bounce
  if (d.update(kMaskM, 13) != 0) return false;
  if (d.update(kMaskM, 17) != 0) return false;         // 4 ms: too early
  if (d.update(kMaskM, 18) != kMaskM) return false;    // 5 ms: counts
  if (d.update(kMaskM | kMaskO, 20) != kMaskM) return false;
  if (d.update(kMaskO, 25) != (kMaskM | kMaskO)) return false;  // independent
  return d.update(kMaskO, 30) == kMaskO;
}
static_assert(debounce(), "debounce");

constexpr bool debounce_clock_wrap() {
  Debouncer d;
  d.update(kMaskK, 0xFFFFFFFEu);
  return d.update(kMaskK, 2) == 0 && d.update(kMaskK, 3) == kMaskK;
}
static_assert(debounce_clock_wrap(), "millis() wrap");

constexpr bool usb_preferred() {
  Router r;
  auto s = r.update(0, true, true);
  if (s.link != Link::None || r.active() != Link::Usb) return false;
  s = r.update(kMaskM, true, true);
  if (s.link != Link::Usb || s.keys != kMaskM) return false;
  s = r.update(kMaskM, true, true);                    // not sent yet: retry
  if (s.link != Link::Usb) return false;
  r.sent(kMaskM);
  if (r.update(kMaskM, true, true).link != Link::None) return false;
  s = r.update(0, true, true);
  return s.link == Link::Usb && s.keys == 0;
}
static_assert(usb_preferred(), "USB first, retry, release");

constexpr bool switch_links() {
  Router r;
  r.update(0, false, true);
  auto s = r.update(kMaskO, false, true);
  if (s.link != Link::Ble) return false;
  r.sent(kMaskO);
  s = r.update(kMaskO, true, true);                    // cable plugged in
  if (s.release != Link::Ble || s.link != Link::None) return false;
  s = r.update(kMaskO | kMaskK, true, true);           // held O stays silent
  if (s.link != Link::Usb || s.keys != kMaskK) return false;
  r.sent(kMaskK);
  s = r.update(0, true, true);
  if (s.link != Link::Usb || s.keys != 0) return false;
  r.sent(0);
  s = r.update(kMaskO, true, true);                    // pressed again: types
  return s.keys == kMaskO;
}
static_assert(switch_links(), "switching USB/Bluetooth");

constexpr bool dead_link_not_released() {
  Router r;
  r.update(0, true, false);
  r.update(kMaskM, true, false);
  r.sent(kMaskM);
  auto s = r.update(kMaskM, false, false);
  return s.release == Link::None && s.link == Link::None &&
         r.active() == Link::None;
}
static_assert(dead_link_not_released(), "unplugged");

// Steps through time in 1 ms ticks like the main loop.
struct Bench {
  ModeControl m;
  uint32_t now = 1000;
  uint8_t current = 0;
  int typed_edges = 0, selects = 0, pairs = 0, cancels = 0, drives = 0;
  uint8_t channel = 9, typing = 0;
  constexpr void run(uint8_t pressed, uint32_t ms) {
    for (uint32_t i = 0; i < ms; i += 10, now += 10) {
      const auto s = m.update(pressed, current, now);
      if (s.typing & ~typing) typed_edges++;
      typing = s.typing;
      if (s.event == Event::SelectChannel) selects++, current = s.channel;
      if (s.event == Event::PairChannel) pairs++;
      if (s.event == Event::CancelPair) cancels++;
      if (s.event == Event::ShowDrive) drives++;
      if (s.event != Event::None) channel = s.channel;
    }
  }
};

constexpr bool plain_typing() {
  Bench b;
  b.run(0, 50);
  const uint8_t word[] = {kMaskM, kMaskO, kMaskM, kMaskO, kMaskK, kMaskO};
  for (uint8_t k : word) {
    b.run(k, 80);
    if (b.typing != k) return false;
    b.run(0, 40);
  }
  b.run(kMaskM, 5000);  // holding M alone just repeats
  return b.typed_edges == 7 && b.typing == kMaskM && !b.selects && !b.pairs &&
         b.m.mode() == Mode::Normal;
}
static_assert(plain_typing(), "momoko");

constexpr bool select_channel() {
  Bench b;
  b.run(0, 50);
  b.run(kMaskK, 150);
  if (b.typing != kMaskK) return false;           // typed at once
  b.run(kMaskK, 100);
  if (b.typing) return false;                     // repeat stopped
  b.run(kMaskK, 1700);
  if (b.m.mode() != Mode::Normal) return false;   // 1.95 s
  b.run(kMaskK, 100);
  if (b.m.mode() != Mode::Select || b.m.channel() != 0) return false;
  if (!b.m.key_light(b.now)) return false;        // current one is lit
  b.run(0, 500);
  b.run(kMaskO, 100);
  if (b.selects != 1 || b.channel != 2 || b.m.mode() != Mode::Confirm)
    return false;
  b.run(kMaskO, 700);
  return b.m.mode() == Mode::Normal && b.typed_edges == 1 && !b.typing;
}
static_assert(select_channel(), "hold K, press O");

constexpr bool select_k_does_not_reenter() {
  Bench b;
  b.run(0, 50);
  b.run(kMaskK, 2100);
  b.run(0, 100);
  b.run(kMaskK, 5000);
  return b.selects == 1 && b.channel == 1 && b.m.mode() == Mode::Normal;
}
static_assert(select_k_does_not_reenter(), "choosing K while holding it");

constexpr bool select_timeout() {
  Bench b;
  b.run(0, 50);
  b.run(kMaskK, 2100);
  b.run(0, 10100);
  return b.m.mode() == Mode::Normal && !b.selects;
}
static_assert(select_timeout(), "select times out");

constexpr bool confirm_blinks_twice() {
  Bench b;
  b.run(0, 50);
  b.run(kMaskK, 2100);
  b.run(0, 100);
  int flashes = 0;
  bool lit = false;
  b.run(kMaskM, 10);
  if (b.m.mode() != Mode::Confirm) return false;
  for (uint32_t t = 0; t < 1000; t++) {
    const bool l = b.m.key_light(b.now - 10 + t);
    if (l && !lit) flashes++;
    lit = l;
  }
  return flashes == 2;
}
static_assert(confirm_blinks_twice(), "two blinks");

constexpr bool pair_channel() {
  Bench b;
  b.current = 1;
  b.run(0, 50);
  b.run(kMaskM, 50);                              // not pressed together
  b.run(kPairChord, 3050);
  if (b.m.mode() != Mode::Pair || b.pairs != 1 || b.channel != 1) return false;
  b.run(kMaskO, 50);                              // let go one by one
  b.run(0, 300);
  if (b.pairs != 1 || b.typing) return false;
  b.run(kMaskO, 100);
  b.run(0, 100);
  if (b.pairs != 2 || b.channel != 2) return false;
  b.m.paired(b.now);
  if (b.m.mode() != Mode::Confirm || b.m.channel() != 2) return false;
  b.current = 2;
  b.run(0, 700);
  return b.m.mode() == Mode::Normal && !b.cancels && b.typed_edges == 2;
}
static_assert(pair_channel(), "hold M+O, press O, pair");

constexpr bool pair_cancel() {
  Bench b;
  b.current = 1;
  b.run(0, 50);
  b.run(kPairChord, 9000);                        // one hold cannot cancel
  if (b.m.mode() != Mode::Pair) return false;
  b.run(0, 100);
  b.run(kPairChord, 2100);
  if (b.cancels != 1 || b.channel != 1 || b.m.mode() != Mode::Normal)
    return false;
  b.run(kPairChord, 5000);
  return b.m.mode() == Mode::Normal;
}
static_assert(pair_cancel(), "cancel pairing");

constexpr bool pair_timeout() {
  Bench b;
  b.run(0, 50);
  b.run(kPairChord, 3050);
  b.run(0, 120100);
  return b.cancels == 1 && b.m.mode() == Mode::Normal;
}
static_assert(pair_timeout(), "pairing times out");

constexpr bool held_at_power_on() {
  Bench b;
  b.run(kPairChord, 5000);
  return b.m.mode() == Mode::Normal && !b.pairs;
}
static_assert(held_at_power_on(), "keys held at power-on");

constexpr bool board_led_counts() {
  for (uint8_t key = 0; key < kKeyCount; key++) {
    Bench b;
    b.run(0, 50);
    b.run(kPairChord, 3050);
    b.run(0, 100);
    b.run(1 << key, 10);
    int flashes = 0;
    bool lit = false;
    // Pairing with key: since_ restarts on the press.
    for (uint32_t t = 0; t < 200u * (key + 1) + 800; t += 10) {
      const bool l = b.m.board_light(b.now - 10 + t);
      if (l && !lit) flashes++;
      lit = l;
    }
    if (flashes != key + 1) return false;
  }
  return true;
}
static_assert(board_led_counts(), "flashes = channel number");

constexpr Address address(uint8_t x) {
  Address a;
  a.bytes[0] = x;
  a.type = 1;
  return a;
}

constexpr bool channel_book() {
  ChannelBook b;
  Address old;
  if (!b.valid() || b.paired[0]) return false;
  if (b.pair(0, address(1), address(10), old)) return false;  // nobody before
  if (b.pair(1, address(2), address(11), old)) return false;
  if (b.current != 1 || !b.paired[0] || !b.paired[1]) return false;
  // Another host on channel 1: forget the first one.
  if (!b.pair(0, address(3), address(12), old)) return false;
  if (!(old == address(10)) || !(b.own[0] == address(3))) return false;
  // Same host again: its keys are the new ones, keep them.
  if (b.pair(0, address(4), address(12), old)) return false;
  // Host 11 moves from channel 2 to 3.
  if (b.pair(2, address(5), address(11), old)) return false;
  if (b.paired[1] || !b.paired[2]) return false;
  // Channel 2 is free, so nothing to forget there.
  return !b.pair(1, address(6), address(13), old);
}
static_assert(channel_book(), "channel book");

constexpr bool drive_chord() {
  Bench b;
  b.run(0, 50);
  b.run(kDriveChord, 2900);
  if (b.drives || b.typing) return false;
  b.run(kDriveChord, 5000);
  if (b.drives != 1 || b.m.mode() != Mode::Normal) return false;
  Bench no_ble;
  no_ble.m = ModeControl(false);
  no_ble.run(0, 50);
  no_ble.run(kMaskK, 5000);                       // K repeats as usual
  if (no_ble.typing != kMaskK) return false;
  no_ble.run(0, 50);
  no_ble.run(kPairChord, 5000);
  if (no_ble.pairs || no_ble.typing != kPairChord) return false;
  no_ble.run(0, 50);
  no_ble.run(kDriveChord, 3100);
  return no_ble.drives == 1;
}
static_assert(drive_chord(), "hold M+K, with and without Bluetooth");

constexpr bool pairing_from_page() {
  Bench b;
  b.run(0, 50);
  b.m.begin_pair(2, b.now);
  b.run(0, 100);
  if (b.m.mode() != Mode::Pair || b.m.channel() != 2 || b.pairs) return false;
  b.m.cancel(b.now);
  b.run(0, 10);
  return b.m.mode() == Mode::Normal;
}
static_assert(pairing_from_page(), "pairing from the page");

constexpr Settings kDefaults = default_settings();
static_assert(make_report(kDefaults, 0).keys[0] == 0, "empty report");
static_assert(make_report(kDefaults, kMaskM).keys[0] == 0x10, "M");
static_assert(make_report(kDefaults, kMaskK).keys[0] == 0x0E, "K");
static_assert(make_report(kDefaults, kMaskO).keys[0] == 0x12, "O");
static_assert(make_report(kDefaults, 7).keys[2] == 0x12 &&
                  make_report(kDefaults, 7).keys[3] == 0, "all three");
static_assert(sizeof(Report) == 8, "boot report size");

constexpr bool bad_settings_are_repaired() {
  Settings s = default_settings();
  s.kind = Kind(200);
  s.usage[1] = 0xE0;
  s.sleep_min = 0;
  s.looks[6].brightness = 255;
  s.looks[6].period_ms = 1;                       // no strobe
  sanitize(s);
  return s.kind == Kind::Touch && s.usage[1] == 0x0E && s.sleep_min == 1 &&
         s.looks[6].brightness == 100 && s.looks[6].period_ms == 2000;
}
static_assert(bad_settings_are_repaired(), "sanitize");

constexpr bool touch_colour() {
  Lights a;
  const Look& l = kLooks[int(Kind::Touch)];
  a.update(Kind::Touch, l, 0, 10);
  if (!(a.colour(0) == kNight)) return false;
  a.update(Kind::Touch, l, kMaskM, 100);
  const Rgb first = a.colour(0);
  if (first == kNight || !(a.colour(1) == kNight)) return false;
  a.update(Kind::Touch, l, kMaskM, 5000);
  if (!(a.colour(0) == first)) return false;      // lit while held
  a.update(Kind::Touch, l, 0, 5300);
  if (a.colour(0) == kNight || a.colour(0) == first) return false;
  a.update(Kind::Touch, l, 0, 5600);
  if (!(a.colour(0) == kNight)) return false;
  a.update(Kind::Touch, l, kMaskM, 5700);
  return !(a.colour(0) == first);                 // next colour
}
static_assert(touch_colour(), "fade and colour change");

constexpr bool ripple() {
  Lights a;
  const Look& l = kLooks[int(Kind::Ripple)];      // 700 ms, 175 per key
  a.update(Kind::Ripple, l, kMaskM, 1000);
  if (a.colour(0) == kNight || !(a.colour(1) == kNight)) return false;
  a.update(Kind::Ripple, l, 0, 1200);
  if (a.colour(1) == kNight || !(a.colour(2) == kNight)) return false;
  a.update(Kind::Ripple, l, 0, 1400);
  if (a.colour(2) == kNight) return false;
  a.update(Kind::Ripple, l, 0, 2100);
  return a.colour(0) == kNight && a.colour(1) == kNight && a.colour(2) == kNight;
}
static_assert(ripple(), "ripple");

constexpr bool echo_returns() {
  Lights a;
  const Look& l = kLooks[int(Kind::Echo)];        // 250 ms from key to key
  a.update(Kind::Echo, l, kMaskM, 1000);
  a.update(Kind::Echo, l, 0, 1050);
  a.update(Kind::Echo, l, 0, 1550);
  if (a.colour(2) == kNight) return false;        // reached O
  a.update(Kind::Echo, l, 0, 2050);               // back at K from O's edge
  if (a.colour(1) == kNight) return false;
  a.update(Kind::Echo, l, 0, 2300);
  if (a.colour(0) == kNight) return false;        // and at M
  a.update(Kind::Echo, l, 0, 2800);
  return a.colour(0) == kNight && a.colour(1) == kNight && a.colour(2) == kNight;
}
static_assert(echo_returns(), "echo");

constexpr bool press_effects() {
  Lights a;
  a.update(Kind::All, kLooks[int(Kind::All)], kMaskK, 1000);
  if (a.colour(0) == kNight || !(a.colour(0) == a.colour(2))) return false;
  Lights s;                                       // rises for 600 ms
  const Look& soak = kLooks[int(Kind::Soak)];
  s.update(Kind::Soak, soak, kMaskM, 1000);
  s.update(Kind::Soak, soak, 0, 1050);
  s.update(Kind::Soak, soak, 0, 1300);
  const int early = s.colour(0).r;
  s.update(Kind::Soak, soak, 0, 1600);
  const int top = s.colour(0).r;
  s.update(Kind::Soak, soak, 0, 2300);
  const int late = s.colour(0).r;
  s.update(Kind::Soak, soak, 0, 2800);
  if (!(0 < early && early < top && 0 < late && late < top)) return false;
  if (!(s.colour(0) == kNight)) return false;
  Lights p;                                       // the new colour stays
  const Look& paint = kLooks[int(Kind::Paint)];
  p.update(Kind::Paint, paint, 0, 1000);
  const Rgb before = p.colour(0), other = p.colour(1);
  p.update(Kind::Paint, paint, kMaskM, 1100);
  p.update(Kind::Paint, paint, 0, 60000);
  if (p.colour(0) == before || !(p.colour(1) == other)) return false;
  Lights f;                                       // over even while held
  const Look& flash = kLooks[int(Kind::Flash)];
  f.update(Kind::Flash, flash, kMaskM, 1000);
  if (f.colour(0) == kNight) return false;
  f.update(Kind::Flash, flash, kMaskM, 1300);
  return f.colour(0) == kNight;
}
static_assert(press_effects(), "all, soak, paint, flash");

constexpr uint32_t type_momoko(Lights& a, uint32_t t) {
  const uint8_t word[] = {1, 4, 1, 4, 2, 4};
  for (uint8_t k : word) {
    a.update(Kind::Off, kLooks[int(Kind::Off)], k, t += 50);
    if (k != 4 && !(a.colour(0) == kNight)) return 0;   // nothing before
    a.update(Kind::Off, kLooks[int(Kind::Off)], 0, t += 50);
  }
  return t - 50;                                  // the last press
}
constexpr bool lit(const Lights& a, int key) { return !(a.colour(key) == kNight); }

constexpr bool momoko_blooms() {
  Lights a;
  const Look& off = kLooks[int(Kind::Off)];
  const uint32_t t = type_momoko(a, 1000);
  if (!t) return false;
  a.update(Kind::Off, off, 0, t + 600);           // opening softly
  const int half = a.colour(0).r;
  a.update(Kind::Off, off, 0, t + 2000);          // full bloom, all pink
  const Rgb full = a.colour(0);
  if (!(0 < half && half < full.r) || !(a.colour(1) == full) ||
      !(a.colour(2) == full) || full.r <= full.b || full.b <= full.g)
    return false;
  a.update(Kind::Off, off, 0, t + 4300);          // O has fallen
  if (lit(a, 2) || !lit(a, 1) || !lit(a, 0)) return false;
  a.update(Kind::Off, off, 0, t + 5400);          // then K
  if (lit(a, 1) || !lit(a, 0)) return false;
  a.update(Kind::Off, off, 0, t + party_length(Party::Bloom));
  return !lit(a, 0);
}
static_assert(momoko_blooms(), "momoko blooms and falls");

constexpr bool other_words_do_not_bloom() {
  Lights a;
  const Look& off = kLooks[int(Kind::Off)];
  const uint8_t word[] = {1, 4, 1, 4, 2, 2, 4, 1, 4, 2, 4};  // momokkomoko
  uint32_t t = 1000;
  for (uint8_t k : word) {
    a.update(Kind::Off, off, k, t += 50);
    a.update(Kind::Off, off, 0, t += 50);
  }
  a.update(Kind::Off, off, 0, t + 1000);
  return !lit(a, 0) && !lit(a, 1) && !lit(a, 2);
}
static_assert(other_words_do_not_bloom(), "only momoko");

constexpr bool party_can_be_changed() {
  const Look& off = kLooks[int(Kind::Off)];
  Lights none, rain;
  none.party_kind(Party::None);
  rain.party_kind(Party::Rainbow);
  uint32_t t = type_momoko(none, 1000);
  none.update(Kind::Off, off, 0, t + 1500);
  t = type_momoko(rain, 1000);
  rain.update(Kind::Off, off, 0, t + 1500);
  return !lit(none, 0) && lit(rain, 0) && !(rain.colour(0) == rain.colour(1));
}
static_assert(party_can_be_changed(), "momoko: none and rainbow");

constexpr bool never_too_bright() {
  for (int n = 0; n < kKindCount; n++) {
    Look l = kLooks[n];
    l.brightness = 100;
    Lights a;
    a.max_brightness(100);
    for (uint32_t t = 0; t < 6000; t += 230) {
      a.update(Kind(n), l, t / 230 % 8, t);
      for (int i = 0; i < kKeyCount; i++) {
        const Rgb c = a.colour(i);
        if (c.r > kLevelLimit || c.g > kLevelLimit || c.b > kLevelLimit)
          return false;
      }
    }
  }
  return true;
}
static_assert(never_too_bright(), "current limit");

constexpr bool brightness_is_relative() {
  Look l = kLooks[int(Kind::Solid)];
  l.colours[0] = kWhite;
  l.brightness = 50;
  Lights a;
  a.max_brightness(100);
  a.update(Kind::Solid, l, 0, 5000);
  if (a.colour(0).r != 100) return false;
  a.max_brightness(20);
  a.update(Kind::Solid, l, 0, 5001);
  return a.colour(0).r == 20;
}
static_assert(brightness_is_relative(), "percent of the maximum");

#include "golden_test.inc"

}  // namespace
}  // namespace mko
