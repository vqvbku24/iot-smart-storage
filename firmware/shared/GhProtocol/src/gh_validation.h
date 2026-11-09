#pragma once

#include <math.h>
#include <stdint.h>

#include "gh_protocol.h"

// DHT20 measurement limits; validity is independent of storage conditions.
inline bool gh_dht_valid(float t, float h) {
  return isfinite(t) && isfinite(h) && t >= -40.0f && t <= 80.0f &&
         h >= 0.0f && h <= 100.0f;
}

inline bool gh_soil_calibration_valid(bool confirmed, int dry, int wet) {
  return confirmed && dry >= 0 && dry <= 4095 && wet >= 0 && wet <= 4095 &&
         dry != wet;
}

inline bool gh_soil_valid(uint16_t raw, uint8_t pct) {
  return raw <= 4095 && pct <= 100;
}

inline uint8_t gh_soil_percent(uint16_t raw, int dry, int wet) {
  float pct = 100.0f * (dry - static_cast<float>(raw)) / (dry - wet);
  if (pct < 0.0f) pct = 0.0f;
  if (pct > 100.0f) pct = 100.0f;
  return static_cast<uint8_t>(pct + 0.5f);
}

// Invalid sensor groups are cleared; a heartbeat remains useful for online.
inline uint8_t gh_sanitized_status(const GhSensorPacket& pkt) {
  uint8_t status = pkt.status & (GH_STATUS_DHT_OK | GH_STATUS_SOIL_OK);
  if (!gh_dht_valid(pkt.temperature, pkt.humidity)) status &= ~GH_STATUS_DHT_OK;
  if (!gh_soil_valid(pkt.soil_raw, pkt.soil_pct)) status &= ~GH_STATUS_SOIL_OK;
  return status;
}

inline bool gh_seq_forward(uint32_t incoming, uint32_t previous) {
  const uint32_t delta = incoming - previous;
  return delta != 0 && delta < 0x80000000UL;
}
