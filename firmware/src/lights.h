// Light patterns.  The patterns are fixed; their colours and speed can be
// changed.  Pure integer maths, tested in logic_test.cpp and mirrored in
// settings/settings.html (golden_test.inc keeps both in step).
#pragma once
#include "logic.h"

namespace mko {

enum class Kind : uint8_t {
  Touch,     // dark, a pressed key lights and fades
  Solid,     // always on; pressed keys flash white
  Breathe,   // slowly up and down
  Rainbow,   // colours flow through the keys; own colours unused
  Drift,     // all keys share one slowly changing colour; same
  Soak,      // a pressed key brightens gently, then fades
  Flash,     // white flash that decays through the key's colour
  All,       // any press lights all keys
  Paint,     // always on, every press gives the key a new colour
  Ripple,    // a press spreads to the other keys
  Echo,      // like Ripple, and comes back from the edges
  Firefly,   // one key after another glows softly
  Festival,  // the colours move from key to key
  Off,
  Count
};
constexpr int kKindCount = int(Kind::Count);

// Brightness: the look's percentage of the user's maximum, which is itself
// a percentage of this safe limit (all white is about 85 mA through D4).
constexpr uint32_t kLevelLimit = 200;
constexpr uint8_t kMaxBrightness = 60;  // default maximum, percent

// What happens after typing "momoko", whatever the pattern is.
enum class Party : uint8_t { None, Bloom, Rainbow, Count };
// Bloom: pink opens softly from M up to O, then the petals fall one by
// one, O first.
constexpr Rgb kPetal{255, 70, 130};
constexpr uint32_t kOpenMs = 1200, kOpenStepMs = 200, kFallAtMs = 2400,
                   kFallStepMs = 1100, kFallMs = 1800;
constexpr uint32_t party_length(Party p) {
  return p == Party::Bloom ? kFallAtMs + kFallStepMs * (kKeyCount - 1) + kFallMs
                           : 2500;
}
constexpr Rgb kNight{0, 0, 0}, kWhite{255, 255, 255};
constexpr Rgb kPink{255, 60, 120}, kSky{40, 150, 255}, kLemon{255, 190, 20};

struct Look {              // what can be changed, for every pattern
  Rgb colours[kKeyCount];  // M, K, O
  bool cycle;              // own_press() kinds: new hue on each press instead
  uint8_t brightness;      // percent of the maximum
  uint16_t fade_ms;        // how long a press glows
  uint16_t period_ms;      // Breathe, Rainbow, Firefly, Festival
};

constexpr Look kLooks[kKindCount] = {
    {{kPink, kSky, kLemon}, true, 60, 600, 4000},
    {{kPink, kSky, kLemon}, false, 40, 500, 4000},
    {{kPink, kSky, kLemon}, false, 50, 600, 4500},
    {{kPink, kSky, kLemon}, false, 50, 400, 5000},
    {{kPink, kSky, kLemon}, false, 50, 400, 12000},
    {{kPink, kSky, kLemon}, false, 70, 1200, 4000},
    {{kPink, kSky, kLemon}, false, 80, 300, 4000},
    {{kPink, kSky, kLemon}, true, 60, 800, 4000},
    {{kPink, kSky, kLemon}, true, 50, 400, 4000},
    {{kPink, kSky, kLemon}, true, 70, 700, 4000},
    {{kPink, kSky, kLemon}, true, 80, 1000, 4000},
    {{{90, 255, 40}, {150, 255, 40}, {90, 255, 40}}, false, 45, 900, 5000},
    {{{255, 20, 10}, {255, 140, 0}, {150, 40, 255}}, false, 60, 500, 2400},
    {{kNight, kNight, kNight}, false, 0, 600, 4000},
};

constexpr uint32_t limit(uint32_t v, uint32_t lo, uint32_t hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

constexpr void sanitize(Look& l) {
  l.brightness = limit(l.brightness, 0, 100);
  l.fade_ms = limit(l.fade_ms, 100, 5000);
  l.period_ms = limit(l.period_ms, 2000, 20000);  // slow enough: no strobe
}

constexpr Rgb scale(Rgb c, uint32_t level) {
  return {uint8_t(c.r * level / 255), uint8_t(c.g * level / 255),
          uint8_t(c.b * level / 255)};
}
constexpr Rgb mix(Rgb a, Rgb b, uint32_t level) {  // 0 = a, 255 = b
  return {uint8_t((a.r * (255 - level) + b.r * level) / 255),
          uint8_t((a.g * (255 - level) + b.g * level) / 255),
          uint8_t((a.b * (255 - level) + b.b * level) / 255)};
}
constexpr Rgb rainbow(int key, uint32_t t, uint32_t period) {
  return hue_to_rgb(uint8_t(t % period * 256 / period + key * 40), 255);
}
constexpr uint32_t wave(uint32_t t, uint32_t period) {  // 0..255..0, eased
  const uint32_t x = t % period * 510 / period;
  const uint32_t up = x <= 255 ? x : 510 - x;
  return up * up / 255;
}

// Kinds that show the key's own colour on a press; the others flash white.
constexpr bool own_press(Kind kind) {
  return kind == Kind::Touch || (kind >= Kind::Soak && kind <= Kind::Echo);
}

// What a key shows when nobody touches it.
constexpr Rgb idle_colour(Kind kind, const Look& l, int key, uint32_t t) {
  switch (kind) {
    case Kind::Solid: return l.colours[key];
    case Kind::Breathe: return scale(l.colours[key], wave(t, l.period_ms));
    case Kind::Rainbow: return rainbow(key, t, l.period_ms);
    case Kind::Drift: return rainbow(0, t, l.period_ms);
    case Kind::Firefly: {
      // M, O, K in turn, each glowing for half of the round.
      constexpr uint8_t turn[kKeyCount] = {0, 2, 1};
      const uint32_t pos = (t + l.period_ms * (3 - turn[key]) / 3) % l.period_ms;
      const uint32_t half = l.period_ms / 2;
      return pos < half ? scale(l.colours[key], wave(pos, half)) : kNight;
    }
    case Kind::Festival:
      return l.colours[(key + t % l.period_ms * 3 / l.period_ms) % kKeyCount];
    default: return kNight;
  }
}

constexpr Rgb bloom(int key, uint32_t t) {
  const uint32_t open_at = key * kOpenStepMs;
  const uint32_t fall_at = kFallAtMs + (kKeyCount - 1 - key) * kFallStepMs;
  uint32_t v = 255;
  if (t < open_at) v = 0;
  else if (t < open_at + kOpenMs) v = 255 * (t - open_at) / kOpenMs;
  else if (t >= fall_at + kFallMs) v = 0;
  else if (t >= fall_at) v = 255 * (fall_at + kFallMs - t) / kFallMs;
  return scale(kPetal, v * v / 255);
}

class Lights {
 public:
  constexpr void update(Kind kind, const Look& l, uint8_t pressed,
                        uint32_t now) {
    const bool own = own_press(kind);
    if (kind != Kind::Paint) painted_ = 0;
    for (int i = 0; i < kKeyCount; i++) {
      const uint8_t bit = 1 << i;
      if (pressed & bit & ~pressed_) {
        hue_[i] += kHueStep;
        colour_[i] = !own      ? kWhite
                     : l.cycle || kind == Kind::Paint ? hue_to_rgb(hue_[i], 255)
                                                      : l.colours[i];
        if (kind == Kind::Paint) painted_ |= bit;
        hit_[i] = now;
        active_[i] = true;
        note(i, now);
      }
      if (pressed & bit) released_[i] = now;
    }
    pressed_ = pressed;
    if (party_ && now - party_since_ >= party_length(kind_)) party_ = false;
    for (int i = 0; i < kKeyCount; i++) out_[i] = render(kind, l, i, now);
  }
  constexpr Rgb colour(int key) const { return out_[key]; }
  constexpr void party_kind(Party kind) { next_kind_ = kind; }
  constexpr void max_brightness(uint32_t percent) { max_ = percent; }

 private:
  // "momoko" = keys 0 2 0 2 1 2
  constexpr void note(int key, uint32_t now) {
    constexpr uint8_t word[6] = {0, 2, 0, 2, 1, 2};
    for (int i = 0; i < 5; i++) typed_[i] = typed_[i + 1];
    typed_[5] = key;
    for (int i = 0; i < 6; i++)
      if (typed_[i] != word[i]) return;
    kind_ = next_kind_;
    party_ = kind_ != Party::None;
    party_since_ = now;
  }

  constexpr Rgb render(Kind kind, const Look& l, int key, uint32_t now) const {
    uint32_t brightness = l.brightness;
    Rgb c = idle_colour(kind, l, key, now);
    const uint32_t since_hit = now - hit_[key];
    if (kind == Kind::Soak) {
      const uint32_t rise = l.fade_ms / 2;
      const uint32_t held = released_[key] - hit_[key];
      uint32_t v = !active_[key]     ? 0
                   : since_hit < rise ? 255 * since_hit / rise
                                      : level(l, key, since_hit - (held > rise ? held : rise));
      c = scale(colour_[key], v * v / 255);
    } else if (kind == Kind::Flash) {
      const uint32_t v = level(l, key, since_hit);
      c = scale(mix(colour_[key], kWhite, v), v);
    } else if (kind == Kind::All) {
      for (int from = 0; from < kKeyCount; from++)
        c = mix(c, colour_[from], level(l, from, now - released_[from]));
    } else if (kind == Kind::Paint) {
      c = painted_ >> key & 1 ? colour_[key] : l.colours[key];
    } else if (kind == Kind::Echo) {
      for (int from = 0; from < kKeyCount; from++) {
        // Straight, and mirrored at both ends of the row at 60 %.
        const int far = from < key ? key - from : from - key;
        const int paths[3] = {far, from + key + 1, 2 * kKeyCount - 1 - from - key};
        for (int i = 0; i < 3; i++) {
          const uint32_t delay = paths[i] * l.fade_ms / 4;
          const uint32_t since = now - hit_[from];
          if (since < delay) continue;
          const uint32_t v = level(l, from, 2 * (since - delay));
          c = mix(c, colour_[from], i ? v * 6 / 10 : v);
        }
      }
    } else if (kind == Kind::Ripple) {
      for (int from = 0; from < kKeyCount; from++) {
        const uint32_t distance = from < key ? key - from : from - key;
        const uint32_t since = now - (distance ? hit_[from] : released_[from]);
        const uint32_t delay = distance * l.fade_ms / 4;
        if (since >= delay) c = mix(c, colour_[from], level(l, from, since - delay));
      }
    } else if (kind != Kind::Off) {
      c = mix(c, colour_[key], level(l, key, now - released_[key]));
    }
    if (party_) {
      const uint32_t t = now - party_since_;
      c = kind_ == Party::Bloom ? bloom(key, t) : rainbow(key, t, 800);
      if (brightness < 40) brightness = 40;
    }
    return scale(c, kLevelLimit * max_ * brightness / 10000);
  }
  constexpr uint32_t level(const Look& l, int from, uint32_t t) const {
    return !active_[from] || t >= l.fade_ms ? 0
                                            : 255 * (l.fade_ms - t) / l.fade_ms;
  }

  uint8_t pressed_ = 0, painted_ = 0;
  uint8_t hue_[kKeyCount] = {0, 85, 170};
  Rgb colour_[kKeyCount] = {}, out_[kKeyCount] = {};
  uint32_t hit_[kKeyCount] = {}, released_[kKeyCount] = {};
  bool active_[kKeyCount] = {};
  uint8_t typed_[6] = {9, 9, 9, 9, 9, 9};
  bool party_ = false;
  Party kind_ = Party::Bloom, next_kind_ = Party::Bloom;
  uint32_t party_since_ = 0, max_ = kMaxBrightness;
};

}  // namespace mko
