#pragma once

#include "gh_protocol.h"

// Bring up WiFi in station mode (no connection), fix the ESP-NOW channel and
// register the central node as a peer.
bool espnow_tx_init();

// Send one sensor packet. Returns true when esp_now_send() accepted it.
bool espnow_tx_send(const GhSensorPacket& pkt);

struct EspnowTxStats {
  uint32_t submit_ok;
  uint32_t submit_error;
  uint32_t delivery_ok;
  uint32_t delivery_fail;
};

EspnowTxStats espnow_tx_stats();
