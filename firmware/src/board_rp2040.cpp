#if defined(ARDUINO_ARCH_RP2040)
// XIAO RP2040: USB only, no battery charger.
#include <Arduino.h>
#include <EEPROM.h>

#include "hal.h"
#include "settings.h"

void board_begin() { EEPROM.begin(4096); }
const char* board_name() { return "XIAO RP2040"; }
void board_light(bool, uint8_t) {}
void deep_sleep() {}

// Without Bluetooth the settings are the only thing to keep.
static_assert(sizeof(mko::Settings) <= 4096, "EEPROM size");
bool store_load(const char*, void* data, size_t size) {
  memcpy(data, EEPROM.getConstDataPtr(), size);
  return true;  // the caller checks the magic number
}
void store_save(const char*, const void* data, size_t size) {
  memcpy(EEPROM.getDataPtr(), data, size);
  EEPROM.commit();
}
#endif
