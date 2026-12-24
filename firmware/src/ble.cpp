// Bluetooth channels: who may connect, when to advertise.
#include "hal.h"

#if !defined(ARDUINO_ARCH_RP2040)
#include <Arduino.h>

namespace {

constexpr uint32_t kSecureTimeoutMs = 30000;
constexpr uint32_t kDisconnectRetryMs = 1000;

mko::ChannelBook book;
mko::Address candidate;      // our new address while pairing
uint8_t channel;             // the one on air; book.current when not pairing
bool pairing, just_paired;
bool dirty = true;           // address or name must be applied
bool verified;               // the connected host belongs to this channel
bool advertising;
uint32_t idle_since, last_kick;

void save() { store_save("book", &book, sizeof book); }

void kick(uint32_t now) {
  if (now - last_kick < kDisconnectRetryMs) return;
  last_kick = now;
  radio_disconnect();
}

void advertise(bool on) {
  if (on != advertising) radio_advertise(on);
  advertising = on;
}

void check_host(uint32_t now) {
  mko::Address host;
  if (!radio_peer(host)) {
    if (now - idle_since >= kSecureTimeoutMs) kick(now);
    return;
  }
  if (pairing) {
    mko::Address old;
    const bool drop = book.pair(channel, candidate, host, old);
    save();
    if (drop) radio_forget(old);
    pairing = false;
    just_paired = verified = true;
  } else if (book.paired[channel] && host == book.peer[channel]) {
    verified = true;
  } else if (now - last_kick >= kDisconnectRetryMs) {
    // A stranger paired outside pairing mode.
    kick(now);
    bool known = false;
    for (int i = 0; i < mko::kKeyCount; i++)
      known |= book.paired[i] && host == book.peer[i];
    if (!known) radio_forget(host);
  }
}

}  // namespace

void ble_begin() {
  radio_begin();
  mko::ChannelBook saved;
  if (store_load("book", &saved, sizeof saved) && saved.valid()) book = saved;
  channel = book.current;
  last_kick = millis() - kDisconnectRetryMs;
}

void ble_update(bool usb, uint32_t now) {
  if (dirty) {
    verified = false;
    advertise(false);
    if (radio_connected()) {
      kick(now);
      return;
    }
    if (pairing || book.paired[channel]) {
      char name[] = "MKO keyboard 0";  // keep the length, see board_nrf52840
      name[sizeof name - 2] = '1' + channel;
      radio_identity(pairing ? candidate : book.own[channel], name, pairing);
    }
    dirty = false;
  }
  if (radio_connected()) {
    advertising = false;  // the radio stops by itself
    if (!verified) check_host(now);
    return;
  }
  verified = false;
  idle_since = now;
  advertise(pairing || (!usb && book.paired[channel]));
}

uint8_t ble_channel() { return book.current; }

void ble_select(uint8_t ch) {
  if (ch == book.current && !pairing) return;
  pairing = false;
  channel = book.current = ch;
  save();
  dirty = true;
}

void ble_start_pairing(uint8_t ch) {
  radio_random(candidate.bytes, sizeof candidate.bytes);
  candidate.bytes[5] |= 0xC0;  // "static random" address
  candidate.type = 1;
  channel = ch;
  pairing = dirty = true;
  just_paired = false;
}

void ble_cancel_pairing() {
  if (!pairing) return;
  pairing = false;
  channel = book.current;
  dirty = true;
}

bool ble_take_paired() {
  const bool result = just_paired;
  just_paired = false;
  return result;
}

bool ble_paired(uint8_t ch) { return book.paired[ch]; }
bool ble_connected() { return verified && !dirty; }

void ble_forget(uint8_t ch) {
  if (!book.paired[ch]) return;
  book.paired[ch] = 0;
  save();
  radio_forget(book.peer[ch]);
  if (ch == channel) dirty = true;
}

bool ble_ready() { return verified && !dirty && radio_subscribed(); }
bool ble_send(const mko::Report& r) { return radio_send(r); }

#else  // XIAO RP2040: no Bluetooth

void ble_begin() {}
void ble_update(bool, uint32_t) {}
uint8_t ble_channel() { return 0; }
void ble_select(uint8_t) {}
void ble_start_pairing(uint8_t) {}
void ble_cancel_pairing() {}
bool ble_take_paired() { return false; }
bool ble_paired(uint8_t) { return false; }
bool ble_connected() { return false; }
void ble_forget(uint8_t) {}
bool ble_ready() { return false; }
bool ble_send(const mko::Report&) { return false; }
#endif
