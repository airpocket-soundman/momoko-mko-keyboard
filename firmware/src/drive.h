// Read-only FAT12 drive that holds settings.html.  tools/make_drive.py
// turns settings/settings.html into drive_image.h before every build.
#pragma once
#include <stdint.h>
#include <string.h>

#include "drive_image.h"

namespace mko {
constexpr uint32_t kSectorSize = 512;

// The image ends with the file; the rest of the drive reads as zeros.
inline void drive_read(uint32_t position, void* out, uint32_t size) {
  uint32_t have = 0;
  if (position < sizeof kDriveImage) {
    have = sizeof kDriveImage - position;
    if (have > size) have = size;
    memcpy(out, kDriveImage + position, have);
  }
  memset(static_cast<uint8_t*>(out) + have, 0, size - have);
}
}  // namespace mko
