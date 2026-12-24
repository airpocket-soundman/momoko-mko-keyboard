#if defined(ARDUINO_ARCH_NRF52)
#include <Adafruit_LittleFS.h>
#include <Arduino.h>
#include <InternalFileSystem.h>
#include <bluefruit.h>
#include <nrf_gpio.h>
#include <utility/bonding.h>

#include "hal.h"
#include "hid_descriptor.h"

using namespace Adafruit_LittleFS_Namespace;

static constexpr uint8_t kLights[] = {LED_RED, LED_GREEN, LED_BLUE};
static BLEDis info;
static BLEHidGeneric hid(1, 0, 0);  // one input report

void board_begin() {
  for (uint8_t pin : kLights) pinMode(pin, OUTPUT);
  board_light(false, 0);
}

// Channel 1 red, 2 green, 3 blue.  The LEDs light when the pin is low.
void board_light(bool on, uint8_t channel) {
  for (int i = 0; i < 3; i++) digitalWrite(kLights[i], !(on && i == channel));
}

void radio_begin() {
  Bluefruit.autoConnLed(false);
  Bluefruit.begin();
  Bluefruit.setName(kDeviceName);
  Bluefruit.Periph.setConnInterval(9, 24);  // 11.25 to 30 ms

  info.setManufacturer("momoko");
  info.setModel(kDeviceName);
  info.begin();

  static uint16_t input_len[] = {sizeof(mko::Report)};
  hid.setReportLen(input_len, nullptr, nullptr);
  hid.enableKeyboard(false);
  hid.setReportMap(kBleReportMap, sizeof kBleReportMap);
  hid.begin();

  Bluefruit.Advertising.restartOnDisconnect(false);
  Bluefruit.Advertising.setInterval(32, 244);  // 20 ms, later 152.5 ms
  Bluefruit.Advertising.setFastTimeout(30);
}

void radio_random(uint8_t* out, size_t n) {
  while (sd_rand_application_vector_get(out, n) != NRF_SUCCESS) delay(1);
}

void radio_identity(const mko::Address& self, const char* name,
                    bool discoverable) {
  ble_gap_addr_t addr = {};
  addr.addr_type = BLE_GAP_ADDR_TYPE_RANDOM_STATIC;
  memcpy(addr.addr, self.bytes, sizeof addr.addr);
  Bluefruit.setAddr(&addr);
  Bluefruit.setName(name);
  // The library remembers the length of the first advertisement for ever,
  // so it must not change: same fields, names of equal length.
  auto& adv = Bluefruit.Advertising;
  adv.clearData();
  adv.addFlags(discoverable ? BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE
                            : BLE_GAP_ADV_FLAG_BR_EDR_NOT_SUPPORTED);
  adv.addAppearance(BLE_APPEARANCE_HID_KEYBOARD);
  adv.addService(hid);
  adv.addName();
}

void radio_advertise(bool on) {
  if (on) Bluefruit.Advertising.start(0);
  else if (Bluefruit.Advertising.isRunning()) Bluefruit.Advertising.stop();
}

static BLEConnection* connection() {
  return Bluefruit.connected() ? Bluefruit.Connection(Bluefruit.connHandle())
                               : nullptr;
}

bool radio_connected() { return Bluefruit.connected() > 0; }

bool radio_peer(mko::Address& out) {
  BLEConnection* conn = connection();
  if (!conn || !conn->secured() || !conn->bonded()) return false;
  const ble_gap_addr_t id = conn->getPeerAddr();
  memcpy(out.bytes, id.addr, sizeof out.bytes);
  out.type = id.addr_type;
  return true;
}

bool radio_subscribed() { return true; }  // radio_send() reports it

void radio_disconnect() { Bluefruit.disconnect(Bluefruit.connHandle()); }

void radio_forget(const mko::Address& peer) {
  ble_gap_addr_t addr = {};
  addr.addr_type = peer.type;
  memcpy(addr.addr, peer.bytes, sizeof addr.addr);
  bond_remove_key(BLE_GAP_ROLE_PERIPH, &addr);
}

bool radio_send(const mko::Report& r) {
  return hid.inputReport(kBleReportId, &r, sizeof r);
}

const char* board_name() { return "XIAO nRF52840"; }

bool store_load(const char* name, void* data, size_t size) {
  const String path = String("/mko_") + name;
  File file(path.c_str(), FILE_O_READ, InternalFS);
  return file && file.size() == size && file.read(data, size) == int(size);
}

void store_save(const char* name, const void* data, size_t size) {
  const String path = String("/mko_") + name;
  InternalFS.remove(path.c_str());  // writing would append
  File file(path.c_str(), FILE_O_WRITE, InternalFS);
  if (file) file.write(static_cast<const uint8_t*>(data), size);
}

void deep_sleep() {
  board_light(false, 0);
  const uint8_t pins[] = {D0, D1, D2};
  for (uint8_t pin : pins)
    nrf_gpio_cfg_sense_input(g_ADigitalPinMap[pin], NRF_GPIO_PIN_PULLUP,
                             NRF_GPIO_PIN_SENSE_LOW);
  systemOff(D0, LOW);
}
#endif
