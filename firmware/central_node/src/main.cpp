#include <Arduino.h>
#include <WiFi.h>

#include "config.h"
#include "espnow_rx.h"
#include "ota_service.h"
#include "relay_ctrl.h"
#include "web_server.h"
#include "wifi_manager.h"

// Central Node (YoloUNO, ESP32-S3): receive ESP-NOW packets, serve the local
// web UI/API, drive the relays and (later) handle OTA from CoreIOT.

static void print_identity() {
  uint8_t mac[6];
  const String chip_model = ESP.getChipModel();
  WiFi.macAddress(mac);
  Serial.printf("[central] STA MAC=%02X:%02X:%02X:%02X:%02X:%02X\n",
                mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  Serial.printf("[central] chip=%s flash=%lu bytes psram=%lu bytes psram_found=%s\n",
                chip_model.c_str(), static_cast<unsigned long>(ESP.getFlashChipSize()),
                static_cast<unsigned long>(ESP.getPsramSize()), psramFound() ? "yes" : "no");
  Serial.printf("[central] USB CDC on boot=%d; OTA service enabled when local identity is configured\n",
                ARDUINO_USB_CDC_ON_BOOT);
  // The sensor node must use this channel + MAC in its config.h.
  Serial.printf("[central] WiFi channel=%d\n", static_cast<int>(WiFi.channel()));
  Serial.println("[central] -> set ESPNOW_CHANNEL and CENTRAL_MAC in sensor_node/include/config.h");
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.println("[central] booting");

  relay_init();
  wifi_connect();
  print_identity();

  if (!espnow_rx_init()) {
    Serial.println("[central] ERROR: espnow_rx_init failed");
  }
  web_server_begin();
  ota_begin();

  Serial.printf("[central] ready, fw_version=%s\n", ota_fw_version());
  Serial.printf("[ota-demo] build=%s marker=%s\n", ota_fw_version(), ota_fw_marker());
}

void loop() {
  relay_tick();
  espnow_rx_poll();
  wifi_ensure_connected();
  web_server_handle();
  relay_tick();
  ota_loop();

  static uint32_t last_stats_ms = 0;
  if (millis() - last_stats_ms >= 30000) {
    last_stats_ms = millis();
    const EspnowRxStats st = espnow_rx_stats();
    Serial.printf("[espnow_rx] epoch=%lu seq_first=%lu seq_last=%lu accepted=%lu expected=%lu gap=%lu queue_drop=%lu envelope_drop=%lu duplicate=%lu late=%lu sanitized=%lu suspected_restart=%lu\n",
                  (unsigned long)st.epoch, (unsigned long)st.first_seq,
                  (unsigned long)st.last_seq, (unsigned long)st.accepted_unique,
                  (unsigned long)(st.accepted_unique + st.observed_gap),
                  (unsigned long)st.observed_gap, (unsigned long)st.queue_drop,
                  (unsigned long)st.envelope_drop, (unsigned long)st.duplicate_drop,
                  (unsigned long)st.late_drop, (unsigned long)st.sanitized,
                  (unsigned long)st.suspected_restart);
  }

  // TODO(A): log ESP-NOW packet loss (seq gaps) periodically.
  delay(2);
}
