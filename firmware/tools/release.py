"""Collects ready-to-flash files in release/ after "pio run".

    python tools/release.py [build folder]      (default: .pio/build)
"""
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGES = os.path.join(os.path.expanduser("~"), ".platformio", "packages")
NRF_FAMILY = 0xADA52840


def read(*path):
    with open(os.path.join(*path), "rb") as f:
        return f.read()


def hex_to_image(text):
    """Intel HEX -> (first address, bytes)."""
    base, data = 0, {}
    for line in text.split():
        row = bytes.fromhex(line[1:])
        assert sum(row) & 0xFF == 0, "bad checksum"
        size, offset, kind, body = row[0], row[1] << 8 | row[2], row[3], row[4:-1]
        assert size == len(body)
        if kind == 0:
            data.update((base + offset + i, b) for i, b in enumerate(body))
        elif kind == 2:
            base = int.from_bytes(body, "big") << 4
        elif kind == 4:
            base = int.from_bytes(body, "big") << 16
    first = min(data)
    return first, bytes(data.get(a, 0xFF) for a in range(first, max(data) + 1))


def to_uf2(address, image):
    pages = [image[i:i + 256].ljust(256, b"\xff")
             for i in range(0, len(image), 256)]
    return b"".join(
        struct.pack("<8I", 0x0A324655, 0x9E5D5157, 0x2000, address + n * 256,
                    256, n, len(pages), NRF_FAMILY)
        + page.ljust(476, b"\0") + struct.pack("<I", 0x0AB16F30)
        for n, page in enumerate(pages))


def esp32s3(folder):
    """One image to be written at address 0."""
    parts = [(0x0000, read(folder, "bootloader.bin")),
             (0x8000, read(folder, "partitions.bin")),
             (0xE000, read(PACKAGES, "framework-arduinoespressif32", "tools",
                           "partitions", "boot_app0.bin")),
             (0x10000, read(folder, "firmware.bin"))]
    image = b""
    for address, part in parts:
        assert len(image) <= address
        image = image.ljust(address, b"\xff") + part
    return image


build = os.path.abspath(sys.argv[1] if len(sys.argv) > 1
                        else os.path.join(ROOT, ".pio", "build"))
files = {
    "mko-esp32s3.bin": lambda: esp32s3(os.path.join(build, "esp32s3")),
    "mko-nrf52840.uf2": lambda: to_uf2(*hex_to_image(
        read(build, "nrf52840", "firmware.hex").decode())),
    "mko-rp2040.uf2": lambda: read(build, "rp2040", "firmware.uf2"),
}
os.makedirs(os.path.join(ROOT, "release"), exist_ok=True)
for name, make in files.items():
    data = make()
    with open(os.path.join(ROOT, "release", name), "wb") as f:
        f.write(data)
    print(name, len(data))
