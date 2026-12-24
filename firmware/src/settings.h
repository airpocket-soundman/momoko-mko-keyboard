// Everything the settings page can change.  Stored in flash as is.
#pragma once
#include "lights.h"

namespace mko {

constexpr int kNameBytes = 32;  // UTF-8, including the final 0

struct Settings {
  uint32_t magic;
  Kind kind;                     // selected light pattern
  uint8_t max_brightness;        // percent, what 100 % means for the looks
  Party party;                   // light show after "momoko"
  uint8_t usage[kKeyCount];      // HID usage ids
  uint8_t modifiers[kKeyCount];  // HID modifier bits
  uint16_t select_hold_ms, pair_hold_ms;
  uint8_t sleep_min;
  char channel_names[kKeyCount][kNameBytes];
  Look looks[kKindCount];

  static constexpr uint32_t kMagic = 0x4D4B5335;  // change with the layout
};

constexpr Settings default_settings() {
  Settings s{};
  s.magic = Settings::kMagic;
  s.max_brightness = kMaxBrightness;
  s.party = Party::Bloom;
  for (int i = 0; i < kKeyCount; i++) s.usage[i] = kUsage[i];
  s.select_hold_ms = kSelectHoldMs;
  s.pair_hold_ms = kPairHoldMs;
  s.sleep_min = 10;
  for (int i = 0; i < kKindCount; i++) s.looks[i] = kLooks[i];
  return s;
}

constexpr void sanitize(Settings& s) {
  if (s.kind >= Kind::Count) s.kind = Kind::Touch;
  for (int i = 0; i < kKeyCount; i++) {
    if (s.usage[i] < 0x04 || s.usage[i] > 0x65) s.usage[i] = kUsage[i];
    s.channel_names[i][kNameBytes - 1] = 0;
  }
  s.select_hold_ms = limit(s.select_hold_ms, 1000, 10000);
  s.pair_hold_ms = limit(s.pair_hold_ms, 1000, 10000);
  s.sleep_min = limit(s.sleep_min, 1, 120);
  if (s.party >= Party::Count) s.party = Party::Bloom;
  s.max_brightness = limit(s.max_brightness, 5, 100);
  for (Look& l : s.looks) sanitize(l);
}

constexpr Report make_report(const Settings& s, uint8_t pressed) {
  Report r;
  int slot = 0;
  for (int i = 0; i < kKeyCount; i++) {
    if (!(pressed & (1 << i))) continue;
    r.modifiers |= s.modifiers[i];
    r.keys[slot++] = s.usage[i];
  }
  return r;
}

}  // namespace mko
