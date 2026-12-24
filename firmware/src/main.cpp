// momoko MKO keyboard.  M = D0, K = D1, O = D2, switches to GND.
// Key LEDs (optional): D3 -> M -> K -> O.  They only light while the board
// is a USB keyboard: the 5V pin that feeds them is dead on battery.
//
// Keys go to USB when a computer is there, otherwise to the selected
// Bluetooth channel.  Hold K to change it, hold M + O to pair, hold M + K
// for the settings page (logic.h).
#include <Adafruit_NeoPixel.h>
#include <Arduino.h>

#include "api.h"
#include "hal.h"

namespace {

constexpr uint8_t kPins[mko::kKeyCount] = {D0, D1, D2};
constexpr uint32_t kDriveMs = 10UL * 60 * 1000;  // then it goes away again
constexpr mko::Rgb kMenu{40, 40, 40};

mko::Debouncer debouncer;
mko::ModeControl modes(kHasBle);
mko::Router router;
mko::Lights lights;
Adafruit_NeoPixel pixels(mko::kKeyCount, D3, NEO_GRB + NEO_KHZ800);

uint32_t last_activity, drive_since;
bool drive_on;
uint8_t last_pressed;

uint8_t read_keys() {
  uint8_t raw = 0;
  for (int i = 0; i < mko::kKeyCount; i++)
    if (digitalRead(kPins[i]) == LOW) raw |= 1 << i;
  return raw;
}

bool send(mko::Link link, uint8_t keys) {
  const mko::Report r = mko::make_report(api_settings(), keys);
  return link == mko::Link::Usb ? usb_send(r) : ble_send(r);
}

mko::ModeControl::Step run_modes(uint8_t pressed, uint32_t now) {
  const mko::Settings& s = api_settings();
  modes.hold_times(s.select_hold_ms, s.pair_hold_ms);
  if (ble_take_paired()) {
    modes.paired(now);
    api_paired(ble_channel());
  }
  const auto step = modes.update(pressed, ble_channel(), now);
  switch (step.event) {
    case mko::Event::SelectChannel: ble_select(step.channel); break;
    case mko::Event::PairChannel: ble_start_pairing(step.channel); break;
    case mko::Event::CancelPair: ble_cancel_pairing(); break;
    case mko::Event::ShowDrive:
      if (usb_ready()) {
        drive_show(drive_on = true);
        drive_since = now;
      }
      break;
    case mko::Event::None: break;
  }
  return step;
}

void show_leds(uint8_t typing, bool usb, uint32_t now) {
  static mko::Rgb shown[mko::kKeyCount] = {};
  static bool was_usb = false, board_was_lit = false;

  const bool board_lit = kHasBle && modes.board_light(now);
  if (board_lit || board_was_lit) board_light(board_lit, modes.channel());
  board_was_lit = board_lit;

  const mko::Settings& s = api_settings();
  lights.party_kind(s.party);
  lights.max_brightness(s.max_brightness);
  lights.update(s.kind, s.looks[int(s.kind)], typing, now);
  // Do not drive the data line into unpowered LEDs; one dark frame when
  // the power goes away is fine.
  if (!usb && !was_usb) return;
  bool changed = usb != was_usb;
  was_usb = usb;
  const bool menu = kHasBle && modes.mode() != mko::Mode::Normal;
  for (int i = 0; i < mko::kKeyCount; i++) {
    mko::Rgb c = mko::kNight;
    if (usb && menu) {
      if (i == modes.channel() && modes.key_light(now)) c = kMenu;
    } else if (usb) {
      if (!api_light(i, now, c)) c = lights.colour(i);
    }
    if (!(c == shown[i])) changed = true;
    shown[i] = c;
    pixels.setPixelColor(i, c.r, c.g, c.b);
  }
  if (changed) pixels.show();
}

}  // namespace

void setup() {
  for (uint8_t pin : kPins) pinMode(pin, INPUT_PULLUP);
  board_begin();
  api_begin(modes);
  drive_begin();
  usb_begin();
  ble_begin();
  pixels.begin();
  last_activity = millis();
}

void loop() {
  const uint32_t now = millis();
  const uint8_t pressed = debouncer.update(read_keys(), now);
  const bool usb = usb_ready();

  ble_update(usb, now);
  if (usb) api_update(now);
  if (drive_on && (!usb || now - drive_since >= kDriveMs))
    drive_show(drive_on = false);
  const uint8_t typing = run_modes(pressed, now).typing;
  const mko::Router::Step step = router.update(typing, usb, ble_ready());
  if (step.release != mko::Link::None) send(step.release, 0);
  if (step.link != mko::Link::None && send(step.link, step.keys))
    router.sent(step.keys);
  if ((pressed & ~last_pressed) && !usb) usb_wake_host();
  last_pressed = pressed;
  show_leds(typing, usb, now);

  if (pressed || usb || modes.mode() != mko::Mode::Normal) last_activity = now;
  if (now - last_activity >= api_settings().sleep_min * 60000UL) {
    last_activity = now;
    deep_sleep();
  }
  delay(usb ? 1 : 4);
}
