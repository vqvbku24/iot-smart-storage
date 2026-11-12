#include <Arduino.h>
#include <WiFi.h>
#include <cmath>
#include <string.h>

#include "config.h"
#include "gh_protocol.h"
#include "sensors.h"
#include "espnow_tx.h"

#if SEND_INTERVAL_MS < 1 || SEND_INTERVAL_MS >= 0x80000000UL
#error "SEND_INTERVAL_MS must be positive and below 2^31"
#endif

// Sensor Node: read DHT20 + soil moisture, pack a GhSensorPacket and send it
// over ESP-NOW every SEND_INTERVAL_MS.

static uint32_t s_seq = 0;
static uint32_t s_last_send_ms = 0;
static uint32_t s_sent = 0;
static uint32_t s_failed = 0;
static uint32_t s_next_init_ms = 0;
static uint32_t s_retry_delay_ms = 1000;

void setup() {
  Serial.begin(115200);
  const uint32_t serial_wait_started = millis();
  while (!Serial && millis() - serial_wait_started < 3000) delay(10);
  delay(200);
  Serial.println();
  Serial.println("[sensor_node] booting");
  const bool psram_found = psramFound();
  Serial.printf("[sensor_node] chip_model=%s flash_size=%lu bytes\n",
                ESP.getChipModel(), static_cast<unsigned long>(ESP.getFlashChipSize()));
  Serial.printf("[sensor_node] psram_found=%s psram_size=%lu bytes\n",
                psram_found ? "yes" : "no",
                static_cast<unsigned long>(psram_found ? ESP.getPsramSize() : 0));
  WiFi.mode(WIFI_STA);
  uint8_t mac[6];
  WiFi.macAddress(mac);
  Serial.printf("[sensor_node] STA MAC=%02X:%02X:%02X:%02X:%02X:%02X\n",
                mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  Serial.printf("[sensor_node] ESP-NOW channel=%u; DHT20 SDA=GPIO%u SCL=GPIO%u\n",
                static_cast<unsigned>(ESPNOW_CHANNEL),
                static_cast<unsigned>(DHT20_I2C_SDA_GPIO),
                static_cast<unsigned>(DHT20_I2C_SCL_GPIO));
  Serial.printf("[sensor_node] soil provisional GPIO=%u; P0_GPIO_CONFIRMED=%s; calibration=%s\n",
                static_cast<unsigned>(SOIL_PROVISIONAL_GPIO),
                P0_GPIO_CONFIRMED ? "true" : "false",
                SOIL_CALIBRATION_CONFIRMED ? "confirmed" : "unconfirmed");
  Serial.println("[sensor_node] relay=disabled OTA=disabled");
  Serial.println("[sensor_node] ESP-NOW send_submit/delivery counters enabled");

  if (!sensors_init()) {
    Serial.println("[sensor_node] WARN: sensors_init failed");
  }
  s_next_init_ms = millis();

  // TODO(A): enter deep sleep between readings if battery powered.
  s_last_send_ms = millis();
}

void loop() {
  const uint32_t now = millis();
  if (static_cast<int32_t>(now - s_next_init_ms) >= 0) {
    if (espnow_tx_init()) s_retry_delay_ms = 1000;
    else {
      Serial.printf("[sensor_node] TX init retry in %lu ms\n",
                    static_cast<unsigned long>(s_retry_delay_ms));
      s_retry_delay_ms = s_retry_delay_ms < 30000 ? s_retry_delay_ms * 2 : 30000;
    }
    s_next_init_ms = now + (s_retry_delay_ms == 1000 ? 30000 : s_retry_delay_ms);
  }
  if (millis() - s_last_send_ms < SEND_INTERVAL_MS) {
    delay(10);
    return;
  }
  s_last_send_ms = millis();

  float temperature = NAN;
  float humidity = NAN;
  bool dht_ok = sensors_read(temperature, humidity);

  uint16_t soil_raw = soil_read_raw();
  bool soil_ok = (soil_raw != SOIL_RAW_INVALID) && soil_calibrated();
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
      "[sensor_node] seq=%lu dht20=%s t=%.2f h=%.2f soil_raw=%u soil_valid=%s "
      "soil=%u%% status=0x%02X send_submit=%s sent=%lu failed=%lu\n",
      static_cast<unsigned long>(pkt.seq), dht_ok ? "OK" : "ERROR",
      pkt.temperature, pkt.humidity, static_cast<unsigned>(soil_raw),
      soil_ok ? "yes" : "no", static_cast<unsigned>(pkt.soil_pct),
      static_cast<unsigned>(pkt.status), ok ? "OK" : "FAIL",
      static_cast<unsigned long>(s_sent),
      static_cast<unsigned long>(s_failed));

  const EspnowTxStats tx = espnow_tx_stats();
  Serial.printf("[sensor_node] tx submit_ok=%lu submit_error=%lu delivery_ok=%lu delivery_fail=%lu pending~=%lu\n",
                static_cast<unsigned long>(tx.submit_ok), static_cast<unsigned long>(tx.submit_error),
                static_cast<unsigned long>(tx.delivery_ok), static_cast<unsigned long>(tx.delivery_fail),
                static_cast<unsigned long>(tx.submit_ok - tx.delivery_ok - tx.delivery_fail));

  // RX reports accepted-window gaps; TX delivery callbacks are not app ACKs.
}
