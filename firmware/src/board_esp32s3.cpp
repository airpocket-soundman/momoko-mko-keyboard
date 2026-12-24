#if defined(ARDUINO_ARCH_ESP32)
#include <Arduino.h>
#include <NimBLEDevice.h>
#include <NimBLEHIDDevice.h>
#include <Preferences.h>
#include <driver/rtc_io.h>
#include <esp_sleep.h>
#include <nimble/nimble/host/include/host/ble_hs.h>
#include <nimble/nimble/host/services/gap/include/services/gap/ble_svc_gap.h>

#include "hal.h"
#include "hid_descriptor.h"

static NimBLEServer* server;
static NimBLECharacteristic* input;
static NimBLEUUID hid_uuid;

void board_begin() {
  setCpuFrequencyMhz(80);  // lowest speed that still runs Bluetooth and USB
  pinMode(LED_BUILTIN, OUTPUT);
  board_light(false, 0);
}

void board_light(bool on, uint8_t) { digitalWrite(LED_BUILTIN, !on); }

void radio_begin() {
  NimBLEDevice::init(kDeviceName);
  NimBLEDevice::setOwnAddrType(BLE_OWN_ADDR_RANDOM);
  NimBLEDevice::setSecurityAuth(true, false, true);  // bond, no PIN
  // Do not hand out our identity key: it is the same for all channels.
  NimBLEDevice::setSecurityInitKey(BLE_SM_PAIR_KEY_DIST_ENC);
  NimBLEDevice::setSecurityRespKey(BLE_SM_PAIR_KEY_DIST_ENC |
                                   BLE_SM_PAIR_KEY_DIST_ID);
  server = NimBLEDevice::createServer();
  server->advertiseOnDisconnect(false);

  auto* hid = new NimBLEHIDDevice(server);
  input = hid->inputReport(kBleReportId);
  hid->manufacturer()->setValue("momoko");
  hid->pnp(0x02, 0x2886, 0x0056, 0x0100);
  hid->hidInfo(0x00, 0x02);
  hid->reportMap(const_cast<uint8_t*>(kBleReportMap), sizeof kBleReportMap);
  hid->startServices();
  hid_uuid = hid->hidService()->getUUID();
}

void radio_random(uint8_t* out, size_t n) { esp_fill_random(out, n); }

void radio_identity(const mko::Address& self, const char* name,
                    bool discoverable) {
  const int rc = ble_hs_id_set_rnd(self.bytes);
  if (rc) log_e("set address: %d", rc);
  ble_svc_gap_device_name_set(name);
  NimBLEAdvertisementData data;
  data.setFlags(BLE_HS_ADV_F_BREDR_UNSUP |
                (discoverable ? BLE_HS_ADV_F_DISC_GEN : 0));
  data.setAppearance(HID_KEYBOARD);
  data.setCompleteServices(hid_uuid);
  data.setName(name);
  NimBLEDevice::getAdvertising()->setAdvertisementData(data);
}

void radio_advertise(bool on) {
  auto* adv = NimBLEDevice::getAdvertising();
  if (on) adv->start();
  else adv->stop();
}

bool radio_connected() { return server->getConnectedCount() > 0; }

bool radio_peer(mko::Address& out) {
  if (!radio_connected()) return false;
  NimBLEConnInfo info = server->getPeerInfo(0);
  if (!info.isEncrypted() || !info.isBonded()) return false;
  const NimBLEAddress id = info.getIdAddress();
  memcpy(out.bytes, id.getNative(), sizeof out.bytes);
  out.type = id.getType();
  return true;
}

bool radio_subscribed() { return input->getSubscribedCount() > 0; }

void radio_disconnect() {
  for (uint16_t peer : server->getPeerDevices()) server->disconnect(peer);
}

void radio_forget(const mko::Address& peer) {
  ble_addr_t addr;
  addr.type = peer.type;
  memcpy(addr.val, peer.bytes, sizeof addr.val);
  NimBLEDevice::deleteBond(NimBLEAddress(addr));
}

bool radio_send(const mko::Report& r) {
  input->setValue(reinterpret_cast<const uint8_t*>(&r), sizeof r);
  input->notify();
  return true;
}

const char* board_name() { return "XIAO ESP32S3"; }

bool store_load(const char* name, void* data, size_t size) {
  Preferences prefs;
  if (!prefs.begin("mko", true)) return false;
  const bool ok = prefs.getBytesLength(name) == size &&
                  prefs.getBytes(name, data, size) == size;
  prefs.end();
  return ok;
}

void store_save(const char* name, const void* data, size_t size) {
  Preferences prefs;
  prefs.begin("mko", false);
  prefs.putBytes(name, data, size);
  prefs.end();
}

void deep_sleep() {
  uint64_t mask = 0;
  for (uint8_t pin : {D0, D1, D2}) {
    const gpio_num_t gpio = static_cast<gpio_num_t>(pin);
    rtc_gpio_init(gpio);
    rtc_gpio_set_direction(gpio, RTC_GPIO_MODE_INPUT_ONLY);
    rtc_gpio_pulldown_dis(gpio);
    rtc_gpio_pullup_en(gpio);
    mask |= 1ULL << pin;
  }
  esp_sleep_pd_config(ESP_PD_DOMAIN_RTC_PERIPH, ESP_PD_OPTION_ON);  // pull-ups
  esp_sleep_enable_ext1_wakeup(mask, ESP_EXT1_WAKEUP_ANY_LOW);
  esp_deep_sleep_start();
}
#endif
