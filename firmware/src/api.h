// Settings over the USB serial port, one JSON object per line.
// See API.md for the commands.
#pragma once
#include "settings.h"

void api_begin(mko::ModeControl& modes);
void api_update(uint32_t now);
const mko::Settings& api_settings();
void api_paired(uint8_t channel);       // tell the page
// A temporary colour set by the "light" command, if any.
bool api_light(int key, uint32_t now, mko::Rgb& out);
