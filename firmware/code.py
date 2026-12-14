# Momoko MKO keyboard firmware (CircuitPython, Seeed XIAO RP2040)
#
# Wiring (rev 3): each switch connects its pin to GND when pressed.
#   M -> D0, K -> D1, O -> D2   (internal pull-ups, pressed = LOW)
#
# Install: flash CircuitPython for XIAO RP2040, copy the adafruit_hid
# library into CIRCUITPY/lib/, and copy this file to CIRCUITPY/code.py.

import time

import board
import digitalio
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode

DEBOUNCE_S = 0.005  # a state must be stable this long to count


class Key:
    def __init__(self, pin, keycode):
        self.io = digitalio.DigitalInOut(pin)
        self.io.direction = digitalio.Direction.INPUT
        self.io.pull = digitalio.Pull.UP
        self.keycode = keycode
        self.pressed = False          # debounced state
        self._raw = self.io.value     # last raw reading (True = released)
        self._since = time.monotonic()

    def update(self, now):
        """Return True/False when the debounced state changes, else None."""
        raw = self.io.value
        if raw != self._raw:
            self._raw = raw
            self._since = now
            return None
        pressed = not raw
        if pressed != self.pressed and now - self._since >= DEBOUNCE_S:
            self.pressed = pressed
            return pressed
        return None


keyboard = Keyboard(usb_hid.devices)
keys = [
    Key(board.D0, Keycode.M),
    Key(board.D1, Keycode.K),
    Key(board.D2, Keycode.O),
]

while True:
    now = time.monotonic()
    for key in keys:
        changed = key.update(now)
        if changed is True:
            keyboard.press(key.keycode)
        elif changed is False:
            keyboard.release(key.keycode)
    time.sleep(0.001)
