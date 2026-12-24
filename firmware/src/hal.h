// What each board must provide.
//   RP2040:   usb_tinyusb.cpp  board_rp2040.cpp
//   nRF52840: usb_tinyusb.cpp  board_nrf52840.cpp  (ble.cpp)
//   ESP32S3:  usb_esp32s3.cpp  board_esp32s3.cpp   (ble.cpp)
#pragma once
#include <Arduino.h>

#include <stddef.h>

#include "logic.h"

#if defined(ARDUINO_ARCH_RP2040)
constexpr bool kHasBle = false;
#else
constexpr bool kHasBle = true;
#endif

// ---- USB keyboard
constexpr char kDeviceName[] = "MKO keyboard";
void usb_begin();
bool usb_ready();                       // a computer is awake on the cable
void usb_wake_host();                   // no-op unless the computer sleeps
bool usb_send(const mko::Report& r);    // false = try again later

Stream& usb_port();                     // serial port for the settings (api.h)

// The settings page on a small read-only USB drive, see drive.h.
void drive_begin();                     // before usb_begin()
void drive_show(bool on);

// ---- board
void board_begin();
const char* board_name();
bool store_load(const char* name, void* data, size_t size);
void store_save(const char* name, const void* data, size_t size);
void board_light(bool on, uint8_t channel);
void deep_sleep();                      // until a key press, then restart

// ---- Bluetooth keyboard with three channels, see ble.cpp
void ble_begin();
void ble_update(bool usb, uint32_t now);  // call often
uint8_t ble_channel();
void ble_select(uint8_t channel);
void ble_start_pairing(uint8_t channel);
void ble_cancel_pairing();
bool ble_take_paired();                 // true once after a new pairing
bool ble_paired(uint8_t channel);
bool ble_connected();                   // the right host, encrypted
void ble_forget(uint8_t channel);
bool ble_ready();
bool ble_send(const mko::Report& r);

// ---- radio, only used by ble.cpp
void radio_begin();
void radio_random(uint8_t* out, size_t n);
// Only while neither connected nor advertising.
void radio_identity(const mko::Address& self, const char* name,
                    bool discoverable);
void radio_advertise(bool on);
bool radio_connected();
bool radio_peer(mko::Address& out);     // true once encrypted and bonded
bool radio_subscribed();
void radio_disconnect();
void radio_forget(const mko::Address& peer);
bool radio_send(const mko::Report& r);
