#pragma once

#include <stdbool.h>

class OtaEngine;

void ota_begin();
void ota_loop();

// Current firmware version reported by GET /api/state and to CoreIOT.
const char* ota_fw_version();
const char* ota_fw_marker();

// Actuator safety lock: true during flash update to block pump/fan activations.
bool ota_is_updating();

// Returns status string: IDLE, DOWNLOADING, SUCCESS, FAILED, etc.
const char* ota_status_str();
const char* ota_error_str_current();

// Engine access for test harness / transport adapters
OtaEngine* ota_get_engine();
