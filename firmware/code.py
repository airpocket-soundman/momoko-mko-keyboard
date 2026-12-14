# Momoko MKO keyboard firmware (CircuitPython, Seeed XIAO RP2040)
#
# Wiring (rev 4): each switch connects its pin to GND when pressed.
#   M -> D0, K -> D1, O -> D2   (internal pull-ups, pressed = LOW)
# Optional NeoPixel chain (SK6812MINI-E x3, DNP ok):
#   D3 -> LED_M -> LED_K -> LED_O, powered from the XIAO 5V pin.
#   On a key press that key's LED lights with a hue that cycles
#   on every press; after release it fades out.  If the LEDs are
#   not populated the NeoPixel writes are harmless, and if the
#   neopixel library is missing the keyboard still works.
#
# Install: flash CircuitPython for XIAO RP2040, copy the adafruit_hid
# and neopixel libraries into CIRCUITPY/lib/, and copy this file to
# CIRCUITPY/code.py.  (neopixel.mpy is in the Adafruit CircuitPython
# library bundle; adafruit_pixelbuf, which it depends on, is usually
# built into the firmware -- copy it too if your build lacks it.)

import time

import board
import digitalio
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode

try:
    import neopixel
except ImportError:
    neopixel = None

DEBOUNCE_S = 0.005  # a state must be stable this long to count
LED_COUNT = 3       # M, K, O in chain order
LED_BRIGHTNESS = 0.3
FADE_S = 0.6        # fade-out time after release
HUE_STEP = 0.13     # hue advance per press (fraction of colour wheel)


def hsv_to_rgb(h, s, v):
    """h, s, v in 0..1 -> (r, g, b) ints 0..255."""
    if s == 0:
        grey = int(v * 255)
        return (grey, grey, grey)
    sector = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p = v * (1 - s)
    q = v * (1 - s * f)
    t = v * (1 - s * (1 - f))
    r, g, b = ((v, t, p), (q, v, p), (p, v, t),
               (p, q, v), (t, p, v), (v, p, q))[sector]
    return (int(r * 255), int(g * 255), int(b * 255))


class LedAnimator:
    """Per-key LED colour/fade state (pure logic, stub-testable)."""

    def __init__(self, count=LED_COUNT):
        self.hues = [i / count for i in range(count)]
        self.levels = [0.0] * count      # 0..1 brightness envelope
        self.pressed = [False] * count
        self._released_at = [None] * count
        self._last_shown = None

    def set_pressed(self, index, pressed, now):
        if pressed and not self.pressed[index]:
            # Cycle the hue on every fresh press.
            self.hues[index] = (self.hues[index] + HUE_STEP) % 1.0
            self.levels[index] = 1.0
            self._released_at[index] = None
        elif not pressed and self.pressed[index]:
            self._released_at[index] = now
        self.pressed[index] = pressed

    def update(self, now):
        """Return the list of (r, g, b) to show, or None if unchanged."""
        colours = []
        for i in range(len(self.hues)):
            if self.pressed[i]:
                self.levels[i] = 1.0
            elif self._released_at[i] is not None:
                elapsed = now - self._released_at[i]
                self.levels[i] = max(0.0, 1.0 - elapsed / FADE_S)
                if self.levels[i] == 0.0:
                    self._released_at[i] = None
            colours.append(hsv_to_rgb(self.hues[i], 1.0, self.levels[i]))
        if colours == self._last_shown:
            return None
        self._last_shown = colours
        return colours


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


def make_pixels():
    """NeoPixel chain on D3, or None if the library is absent.

    Writing to unpopulated LED pads is harmless, so no presence
    detection is needed for DNP builds.
    """
    if neopixel is None:
        return None
    try:
        return neopixel.NeoPixel(board.D3, LED_COUNT,
                                 brightness=LED_BRIGHTNESS,
                                 auto_write=False)
    except Exception:
        return None


def main():
    keyboard = Keyboard(usb_hid.devices)
    keys = [
        Key(board.D0, Keycode.M),
        Key(board.D1, Keycode.K),
        Key(board.D2, Keycode.O),
    ]
    pixels = make_pixels()
    animator = LedAnimator(LED_COUNT)

    while True:
        now = time.monotonic()
        for index, key in enumerate(keys):
            changed = key.update(now)
            if changed is True:
                keyboard.press(key.keycode)
                animator.set_pressed(index, True, now)
            elif changed is False:
                keyboard.release(key.keycode)
                animator.set_pressed(index, False, now)
        if pixels is not None:
            colours = animator.update(now)
            if colours is not None:
                for index, colour in enumerate(colours):
                    pixels[index] = colour
                pixels.show()
        time.sleep(0.001)


if __name__ == "__main__":
    main()
