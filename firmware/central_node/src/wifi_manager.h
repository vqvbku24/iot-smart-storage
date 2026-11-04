#pragma once

#include <stdint.h>

// Connect to the configured WiFi network. Returns true when connected.
bool wifi_connect(uint32_t timeout_ms = 20000);

// Non-blocking watchdog: try to reconnect when the link drops.
void wifi_ensure_connected();

// RSSI in dBm, or 0 when not connected.
int wifi_rssi();
