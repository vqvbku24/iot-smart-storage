#pragma once

#include <stdint.h>

#include "gh_protocol.h"

// Initialize ESP-NOW in receive mode with the channel already set by WiFi.
bool espnow_rx_init();

// Copy the latest valid packet and its age in milliseconds.
// Returns false when no valid packet has been received yet.
bool espnow_rx_get(GhSensorPacket& out, uint32_t& age_ms);

// True when the last packet is younger than NODE_OFFLINE_MS.
bool node_online();
