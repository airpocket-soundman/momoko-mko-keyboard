#if defined(ARDUINO_ARCH_ESP32)
#include <Arduino.h>
#include <USB.h>
#include <USBHIDKeyboard.h>
#include <USBMSC.h>
#include <tusb.h>

#include "drive.h"
#include "hal.h"

static USBHIDKeyboard keyboard;  // supplies the USB descriptor
static USBHID hid;
static USBMSC drive;
static USBCDC port;

void drive_begin() {
  drive.vendorID("momoko");
  drive.productID("MKO");
  drive.productRevision("1.0");
  drive.onRead([](uint32_t lba, uint32_t offset, void* out,
                  uint32_t size) -> int32_t {
    mko::drive_read(lba * mko::kSectorSize + offset, out, size);
    return size;
  });
  drive.onWrite([](uint32_t, uint32_t, uint8_t*, uint32_t) -> int32_t {
    return -1;
  });
  drive.mediaPresent(false);
  drive.begin(mko::kDriveSectors, mko::kSectorSize);
}
void drive_show(bool on) { drive.mediaPresent(on); }

Stream& usb_port() { return port; }

void usb_begin() {
  USB.productName(kDeviceName);
  USB.manufacturerName("momoko");
  // Long commands from the settings page must fit at once.
  port.setRxBufferSize(2048);
  port.begin();
  keyboard.begin();
  USB.begin();
}

// The XIAO cannot sense the cable itself: pulling it out looks like the
// computer going to sleep, so "suspended" has to count as "not there".
bool usb_ready() { return tud_mounted() && !tud_suspended(); }

void usb_wake_host() {
  if (tud_suspended()) tud_remote_wakeup();
}

bool usb_send(const mko::Report& r) {
  return hid.SendReport(HID_REPORT_ID_KEYBOARD, &r, sizeof r);
}
#endif
