"""Reproduce the dependency-free 32px development-shell Windows icon."""

import struct
from pathlib import Path


def main() -> None:
    size = 32
    pixels = bytearray()
    for y in reversed(range(size)):
        for x in range(size):
            bar = any(
                left <= x < left + 5 and top <= y < 25 for left, top in ((6, 19), (14, 13), (22, 7))
            )
            red, green, blue = (93, 220, 183) if bar else (23, 40, 53)
            pixels.extend((blue, green, red, 255))
    # ICO stores a bottom-up 32-bit bitmap followed by a padded transparency mask.
    bitmap = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    bitmap += pixels + bytes(size * 4)
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(bitmap), 22)
    Path(__file__).with_name("icon.ico").write_bytes(header + entry + bitmap)


if __name__ == "__main__":
    main()
