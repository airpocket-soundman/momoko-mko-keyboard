# Momoko MKO keyboard firmware (CircuitPython)
# Seeed XIAO RP2040 (USB) / XIAO nRF52840, XIAO ESP32S3 (USB + BLE)
#
# Wiring (rev 4 and rev 5 boards): each switch connects its pin to GND.
#   M -> D0, K -> D1, O -> D2   (internal pull-ups, pressed = LOW)
# Optional NeoPixel chain (SK6812MINI-E x3, DNP ok):
#   D3 -> LED_M -> LED_K -> LED_O, powered from the XIAO 5V pin.
#   The 5V pin is dead on battery, so the LEDs only run on USB.
#
# Keys go to USB when a computer is connected there, otherwise to the
# paired Bluetooth host.  Hold M + O while powering on to forget all
# pairings (also remove the keyboard on the phone/PC).
#
# Install: flash CircuitPython for your XIAO, copy adafruit_hid,
# neopixel and (for Bluetooth) adafruit_ble into CIRCUITPY/lib/, and
# copy this file to CIRCUITPY/code.py.  Missing neopixel or
# adafruit_ble only disables that feature.

import time

import board
import digitalio
import supervisor
import usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode

try:
    import neopixel
except ImportError:
    neopixel = None

try:
    import _bleio
    from adafruit_ble import BLERadio
    from adafruit_ble.advertising.standard import ProvideServicesAdvertisement
    from adafruit_ble.services.standard.hid import HIDService
except ImportError:
    _bleio = None

BLE_NAME = "MKO keyboard"
BLE_APPEARANCE_KEYBOARD = 961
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


class UsbLink:
    """USB HID.  The Keyboard is made on first use: creating it without
    a USB host would block forever when running from the battery."""

    def __init__(self):
        self._keyboard = None

    def ready(self):
        return supervisor.runtime.usb_connected

    def keyboard(self):
        if self._keyboard is None:
            self._keyboard = Keyboard(usb_hid.devices)
        return self._keyboard


class BleLink:
    """Bluetooth LE HID.  Advertises whenever it is wanted and nobody is
    connected."""

    def __init__(self, forget_pairings=False):
        if forget_pairings:
            _bleio.adapter.erase_bonding()
        self.radio = BLERadio()
        self.radio.name = BLE_NAME
        self.hid = HIDService()
        self.advertisement = ProvideServicesAdvertisement(self.hid)
        self.advertisement.appearance = BLE_APPEARANCE_KEYBOARD
        self._keyboard = None

    def ready(self):
        return self.radio.connected

    def keyboard(self):
        if self._keyboard is None:
            self._keyboard = Keyboard(self.hid.devices)
        return self._keyboard

    def advertise(self, wanted):
        if wanted and not self.radio.connected:
            if not self.radio.advertising:
                self.radio.start_advertising(self.advertisement)
        elif self.radio.advertising:
            self.radio.stop_advertising()


def make_ble(forget_pairings):
    """BleLink, or None on boards without Bluetooth (XIAO RP2040)."""
    if _bleio is None or getattr(_bleio, "adapter", None) is None:
        return None
    try:
        return BleLink(forget_pairings)
    except Exception as error:  # keep the USB keyboard alive
        print("Bluetooth disabled:", error)
        return None


class Output:
    """Sends key events to USB if connected, else to Bluetooth."""

    def __init__(self, usb, ble):
        self.usb = usb
        self.ble = ble
        self.active = None

    def update(self):
        """Pick the link; release everything on the one being left."""
        if self.usb.ready():
            link = self.usb
        elif self.ble is not None and self.ble.ready():
            link = self.ble
        else:
            link = None
        if link is not self.active:
            if self.active is not None and self.active.ready():
                self._try(self.active, "release_all")
            self.active = link
        if self.ble is not None:
            try:
                self.ble.advertise(not self.usb.ready())
            except Exception as error:
                print("advertising failed:", error)

    def send(self, pressed, keycode):
        if self.active is not None:
            self._try(self.active, "press" if pressed else "release", keycode)

    @staticmethod
    def _try(link, method, *args):
        # The host can vanish between the ready() check and the report.
        try:
            getattr(link.keyboard(), method)(*args)
        except Exception as error:
            print("send failed:", error)


def main():
    keys = [
        Key(board.D0, Keycode.M),
        Key(board.D1, Keycode.K),
        Key(board.D2, Keycode.O),
    ]
    time.sleep(0.01)  # let the pull-ups settle
    forget = not keys[0].io.value and not keys[2].io.value
    output = Output(UsbLink(), make_ble(forget))
    pixels = make_pixels()
    animator = LedAnimator(LED_COUNT)

    while True:
        now = time.monotonic()
        output.update()
        for index, key in enumerate(keys):
            changed = key.update(now)
            if changed is not None:
                output.send(changed, key.keycode)
                animator.set_pressed(index, changed, now)
        # Never drive the data line into unpowered LEDs.
        if pixels is not None and output.usb.ready():
            colours = animator.update(now)
            if colours is not None:
                for index, colour in enumerate(colours):
                    pixels[index] = colour
                pixels.show()
        time.sleep(0.001 if output.usb.ready() else 0.005)


if __name__ == "__main__":
    main()
