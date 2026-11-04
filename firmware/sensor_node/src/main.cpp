#include <Arduino.h>
#include <cmath>
#include <string.h>

#include "config.h"
#include "gh_protocol.h"
#include "sensors.h"
#include "espnow_tx.h"

// Sensor Node: read DHT20 + soil moisture, pack a GhSensorPacket and send it
// over ESP-NOW every SEND_INTERVAL_MS.

static uint32_t s_seq = 0;
static uint32_t s_last_send_ms = 0;
static uint32_t s_sent = 0;
static uint32_t s_failed = 0;

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.println("[sensor_node] booting");

  if (!sensors_init()) {
    Serial.println("[sensor_node] WARN: sensors_init failed");
  }
  if (!espnow_tx_init()) {
    Serial.println("[sensor_node] ERROR: espnow_tx_init failed, will retry in loop");
  }

  // TODO(A): enter deep sleep between readings if battery powered.
  s_last_send_ms = millis();
}

void loop() {
  if (millis() - s_last_send_ms < SEND_INTERVAL_MS) {
    delay(10);
    return;
  }
  s_last_send_ms = millis();

  float temperature = NAN;
  float humidity = NAN;
  bool dht_ok = sensors_read(temperature, humidity);

  uint16_t soil_raw = soil_read_raw();
  bool soil_ok = (soil_raw != SOIL_RAW_INVALID);
  uint8_t soil_pct = soil_to_pct(soil_raw);

  GhSensorPacket pkt;
  memset(&pkt, 0, sizeof(pkt));
  pkt.version = GH_PROTOCOL_VERSION;
  pkt.node_id = GH_NODE_ID_TRAY1;
  pkt.seq = ++s_seq;
  pkt.temperature = dht_ok ? temperature : NAN;
  pkt.humidity = dht_ok ? humidity : NAN;
  pkt.soil_raw = soil_ok ? soil_raw : 0;
  pkt.soil_pct = soil_ok ? soil_pct : 0;
  pkt.status = 0;
  if (dht_ok) {
    pkt.status |= GH_STATUS_DHT_OK;
  }
  if (soil_ok) {
    pkt.status |= GH_STATUS_SOIL_OK;
  }
  pkt.uptime_s = millis() / 1000UL;

  bool ok = espnow_tx_send(pkt);
  if (ok) {
    s_sent++;
  } else {
    s_failed++;
  }

  Serial.printf(
      "[sensor_node] seq=%lu t=%.2f h=%.2f soil_raw=%u soil=%u%% status=0x%02X "
      "sent=%lu failed=%lu\n",
      static_cast<unsigned long>(pkt.seq), pkt.temperature, pkt.humidity,
      static_cast<unsigned>(pkt.soil_raw), static_cast<unsigned>(pkt.soil_pct),
      static_cast<unsigned>(pkt.status), static_cast<unsigned long>(s_sent),
      static_cast<unsigned long>(s_failed));

  // TODO(A): log packet loss using the seq counter on the central side.
  // TODO(A): if espnow_tx_init() failed earlier, retry it here before sending.
}
