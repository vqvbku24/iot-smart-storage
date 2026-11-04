#pragma once

// T14 - OTA over CoreIOT.
// Stub only: intentionally depends on no external library yet. See the
// implementation comments for the flow to implement after verifying the
// CoreIOT OTA sample (docs/DECISIONS.md).
void ota_begin();

void ota_loop();

// Current firmware version reported by GET /api/state and to CoreIOT.
const char* ota_fw_version();
