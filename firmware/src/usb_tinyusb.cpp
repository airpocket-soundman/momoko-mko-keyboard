#if defined(ARDUINO_ARCH_RP2040) || defined(ARDUINO_ARCH_NRF52)
#include <Adafruit_TinyUSB.h>
#include <Arduino.h>

#include "drive.h"
#include "hal.h"

static const uint8_t kDescriptor[] = {TUD_HID_REPORT_DESC_KEYBOARD()};
static Adafruit_USBD_HID hid;
static Adafruit_USBD_MSC drive;

#if defined(ARDUINO_ARCH_NRF52)  // its older library has no setting for this
extern "C" bool tud_msc_is_writable_cb(uint8_t) { return false; }
#endif

void drive_begin() {
  drive.setID("momoko", "MKO", "1.0");
  drive.setCapacity(mko::kDriveSectors, mko::kSectorSize);
  drive.setReadWriteCallback(
      [](uint32_t lba, void* out, uint32_t size) -> int32_t {
        mko::drive_read(lba * mko::kSectorSize, out, size);
        return size;
      },
      [](uint32_t, uint8_t*, uint32_t) -> int32_t { return -1; }, [] {});
#if defined(ARDUINO_ARCH_RP2040)
  drive.setWritableCallback([] { return false; });
#endif
  drive.setUnitReady(false);
  drive.begin();
}
void drive_show(bool on) { drive.setUnitReady(on); }

Stream& usb_port() { return Serial; }

void usb_begin() {
  Serial.begin(115200);
#if defined(ARDUINO_ARCH_RP2040)  // the nRF core has already started it
  if (!TinyUSBDevice.isInitialized()) TinyUSBDevice.begin(0);
#endif
  TinyUSBDevice.setManufacturerDescriptor("momoko");
  TinyUSBDevice.setProductDescriptor(kDeviceName);
  hid.setBootProtocol(HID_ITF_PROTOCOL_KEYBOARD);
  hid.setPollInterval(1);
  hid.setReportDescriptor(kDescriptor, sizeof kDescriptor);
  hid.begin();
  // If the computer already saw the board without a keyboard, reconnect.
  if (TinyUSBDevice.mounted()) {
    TinyUSBDevice.detach();
    delay(10);
    TinyUSBDevice.attach();
  }
}

bool usb_ready() {
  return TinyUSBDevice.mounted() && !TinyUSBDevice.suspended();
}

void usb_wake_host() {
  if (TinyUSBDevice.suspended()) TinyUSBDevice.remoteWakeup();
}

bool usb_send(const mko::Report& r) {
  if (!hid.ready()) return false;
  uint8_t keys[6];
  memcpy(keys, r.keys, sizeof keys);
  return hid.keyboardReport(0, r.modifiers, keys);
}
#endif
