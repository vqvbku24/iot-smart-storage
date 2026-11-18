#pragma once

class OtaEngine;

// ThingsBoard/CoreIoT MQTT OTA adapter. Credentials remain in local config.h.
void ota_transport_begin(OtaEngine* engine, bool report_boot_updated);
void ota_transport_loop();
bool ota_transport_ready_to_reboot();
bool ota_transport_boot_report_published();

