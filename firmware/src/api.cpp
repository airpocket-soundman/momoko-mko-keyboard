#include "api.h"

#include <Arduino.h>
#include <ArduinoJson.h>

#include "hal.h"

namespace {

constexpr char kFirmware[] = "1.0.0";
constexpr int kApiVersion = 1;
constexpr size_t kLineMax = 1500;

mko::Settings live = mko::default_settings();
mko::ModeControl* modes;
String line;
bool overflow;
mko::Rgb light[mko::kKeyCount];
uint32_t light_since, light_ms;

void reply(const JsonDocument& doc) {
  String text;
  serializeJson(doc, text);
  text += '\n';
  usb_port().write(reinterpret_cast<const uint8_t*>(text.c_str()), text.length());
  usb_port().flush();
}

String to_hex(mko::Rgb c) {
  char text[8];
  snprintf(text, sizeof text, "#%02x%02x%02x", c.r, c.g, c.b);
  return text;
}

bool from_hex(const char* text, mko::Rgb& out) {
  if (!text || strlen(text) != 7 || text[0] != '#') return false;
  char* end;
  const uint32_t v = strtoul(text + 1, &end, 16);
  if (*end) return false;
  out = {uint8_t(v >> 16), uint8_t(v >> 8), uint8_t(v)};
  return true;
}

// JSON numbers are clamped here so that they cannot wrap around.
void take(JsonVariantConst v, uint32_t lo, uint32_t hi, uint16_t& out) {
  if (v.is<long>()) out = constrain(v.as<long>(), long(lo), long(hi));
}
void take(JsonVariantConst v, uint32_t lo, uint32_t hi, uint8_t& out) {
  uint16_t wide = out;
  take(v, lo, hi, wide);
  out = wide;
}

void copy_name(const char* from, char* to) {
  size_t n = strnlen(from, mko::kNameBytes);
  if (n >= size_t(mko::kNameBytes)) {
    n = mko::kNameBytes - 1;
    while (n && (from[n] & 0xC0) == 0x80) n--;  // no half characters
  }
  memcpy(to, from, n);
  memset(to + n, 0, mko::kNameBytes - n);
}

void write_look(const mko::Look& l, JsonObject out) {
  for (mko::Rgb c : l.colours) out["colours"].add(to_hex(c));
  out["cycle"] = l.cycle;
  out["brightness"] = l.brightness;
  out["fade"] = l.fade_ms;
  out["period"] = l.period_ms;
}

bool read_look(JsonObjectConst in, mko::Look& l) {
  JsonArrayConst colours = in["colours"];
  if (colours) {
    if (colours.size() != mko::kKeyCount) return false;
    for (int i = 0; i < mko::kKeyCount; i++)
      if (!from_hex(colours[i], l.colours[i])) return false;
  }
  if (in["cycle"].is<bool>()) l.cycle = in["cycle"];
  take(in["brightness"], 0, 100, l.brightness);
  take(in["fade"], 100, 5000, l.fade_ms);
  take(in["period"], 2000, 20000, l.period_ms);
  return true;
}

void write_settings(JsonObject out) {
  out["kind"] = int(live.kind);
  out["maxBrightness"] = live.max_brightness;
  out["party"] = int(live.party);
  for (int i = 0; i < mko::kKeyCount; i++) {
    JsonObject key = out["keys"].add<JsonObject>();
    key["usage"] = live.usage[i];
    key["mod"] = live.modifiers[i];
    out["names"].add(live.channel_names[i]);
  }
  out["selectHold"] = live.select_hold_ms;
  out["pairHold"] = live.pair_hold_ms;
  out["sleepMin"] = live.sleep_min;
  for (const mko::Look& l : live.looks)
    write_look(l, out["looks"].add<JsonObject>());
}

// Changes nothing unless everything is acceptable.
bool read_settings(JsonObjectConst in) {
  mko::Settings s = live;
  uint8_t kind = uint8_t(s.kind);
  take(in["kind"], 0, mko::kKindCount - 1, kind);
  s.kind = mko::Kind(kind);
  take(in["maxBrightness"], 5, 100, s.max_brightness);
  uint8_t party = uint8_t(s.party);
  take(in["party"], 0, int(mko::Party::Count) - 1, party);
  s.party = mko::Party(party);
  for (int i = 0; i < mko::kKeyCount; i++) {
    take(in["keys"][i]["usage"], 0, 255, s.usage[i]);
    take(in["keys"][i]["mod"], 0, 255, s.modifiers[i]);
    if (in["names"][i].is<const char*>())
      copy_name(in["names"][i], s.channel_names[i]);
  }
  take(in["selectHold"], 1000, 10000, s.select_hold_ms);
  take(in["pairHold"], 1000, 10000, s.pair_hold_ms);
  take(in["sleepMin"], 1, 120, s.sleep_min);
  for (int i = 0; i < mko::kKindCount; i++)
    if (in["looks"][i].is<JsonObjectConst>() &&
        !read_look(in["looks"][i], s.looks[i]))
      return false;
  mko::sanitize(s);
  live = s;
  return true;
}

void load() {
  mko::Settings saved;
  live = mko::default_settings();
  if (store_load("settings", &saved, sizeof saved) &&
      saved.magic == mko::Settings::kMagic) {
    mko::sanitize(saved);
    live = saved;
  }
}

void write_status(JsonObject out) {
  out["ble"] = kHasBle;
  if (!kHasBle) return;
  out["channel"] = ble_channel();
  out["connected"] = ble_connected();
  out["pairing"] =
      modes->mode() == mko::Mode::Pair ? int(modes->channel()) : -1;
  for (int i = 0; i < mko::kKeyCount; i++) out["paired"].add(ble_paired(i));
}

const char* run(JsonObjectConst in, JsonObject out, uint32_t now) {
  const String cmd = in["cmd"] | "";
  if (cmd == "hello") {
    out["device"] = "mko";
    out["board"] = board_name();
    out["firmware"] = kFirmware;
    out["api"] = kApiVersion;
    out["ble"] = kHasBle;
  } else if (cmd == "get") {
    write_settings(out["settings"].to<JsonObject>());
  } else if (cmd == "set") {
    if (!in["settings"].is<JsonObjectConst>()) return "settings missing";
    if (!read_settings(in["settings"])) return "bad colour";
  } else if (cmd == "resetLook") {
    const int kind = in["kind"] | -1;
    if (kind < 0 || kind >= mko::kKindCount) return "bad kind";
    live.looks[kind] = mko::kLooks[kind];
    write_look(live.looks[kind], out["look"].to<JsonObject>());
  } else if (cmd == "save") {
    store_save("settings", &live, sizeof live);
  } else if (cmd == "revert") {
    load();
  } else if (cmd == "defaults") {
    live = mko::default_settings();
  } else if (cmd == "light") {
    JsonArrayConst colours = in["colours"];
    mko::Rgb c[mko::kKeyCount] = {};
    if (colours.size() != mko::kKeyCount) return "three colours needed";
    for (int i = 0; i < mko::kKeyCount; i++) {
      if (!from_hex(colours[i], c[i])) return "bad colour";
      light[i] = mko::scale(c[i], mko::kLevelLimit * live.max_brightness / 100);
    }
    light_ms = constrain(in["ms"] | 2000L, 0L, 60000L);
    light_since = now;
  } else if (cmd == "status") {
    write_status(out["status"].to<JsonObject>());
  } else if (cmd == "select" || cmd == "pair" || cmd == "forget") {
    const int ch = in["channel"] | -1;
    if (!kHasBle) return "no Bluetooth";
    if (ch < 0 || ch >= mko::kKeyCount) return "bad channel";
    if (cmd == "pair") {
      modes->begin_pair(ch, now);
      ble_start_pairing(ch);
    } else {
      if (modes->mode() == mko::Mode::Pair) ble_cancel_pairing();
      modes->cancel(now);
      if (cmd == "select") ble_select(ch);
      else ble_forget(ch);
    }
  } else if (cmd == "cancelPair") {
    if (modes->mode() == mko::Mode::Pair) {
      modes->cancel(now);
      ble_cancel_pairing();
    }
  } else {
    return "unknown command";
  }
  return nullptr;
}

void handle(const String& text, uint32_t now) {
  JsonDocument in, out;
  const char* error = "bad JSON";
  if (!deserializeJson(in, text) && in.is<JsonObject>()) {
    error = run(in.as<JsonObjectConst>(), out.to<JsonObject>(), now);
    if (!in["id"].isNull()) out["id"] = in["id"];
  }
  out["ok"] = !error;
  if (error) out["error"] = error;
  reply(out);
}

}  // namespace

void api_begin(mko::ModeControl& m) {
  modes = &m;
  load();
}

void api_update(uint32_t now) {
  while (usb_port().available()) {
    const int c = usb_port().read();
    if (c < 0) break;
    if (c == '\n') {
      if (overflow) {
        JsonDocument out;
        out["ok"] = false;
        out["error"] = "line too long";
        reply(out);
      } else if (line.length()) {
        handle(line, now);
      }
      line = "";
      overflow = false;
    } else if (c != '\r') {
      if (line.length() < kLineMax) line += char(c);
      else overflow = true;
    }
  }
}

const mko::Settings& api_settings() { return live; }

void api_paired(uint8_t channel) {
  if (!usb_ready()) return;
  JsonDocument out;
  out["event"] = "paired";
  out["channel"] = channel;
  reply(out);
}

bool api_light(int key, uint32_t now, mko::Rgb& out) {
  if (now - light_since >= light_ms) return false;
  out = light[key];
  return true;
}
