#pragma once

// T14 preflight only. Transport/update remains disabled pending the exact
// CoreIOT sample and verified board flash/partition layout.
void ota_begin();

void ota_loop();

// Current firmware version reported by GET /api/state and to CoreIOT.
const char* ota_fw_version();
