#pragma once
#include <stdint.h>

// Shared ESP-NOW contract between sensor node and central node.
// Source of truth: docs/PROTOCOL.md (section 5.1). Do not rename fields.

#define GH_PROTOCOL_VERSION 1
#define GH_NODE_ID_TRAY1    1
#define GH_STATUS_DHT_OK    (1u << 0)
#define GH_STATUS_SOIL_OK   (1u << 1)

typedef struct __attribute__((packed)) {
  uint8_t  version;       // GH_PROTOCOL_VERSION
  uint8_t  node_id;       // GH_NODE_ID_TRAY1
  uint32_t seq;           // increments per packet
  float    temperature;   // deg C, NAN if read failed
  float    humidity;      // %RH
  uint16_t soil_raw;      // ADC1 raw 0..4095
  uint8_t  soil_pct;      // 0..100 calibrated
  uint8_t  status;        // GH_STATUS_* bits
  uint32_t uptime_s;
} GhSensorPacket;

static_assert(sizeof(GhSensorPacket) == 22, "GhSensorPacket layout changed: update docs/PROTOCOL.md");
