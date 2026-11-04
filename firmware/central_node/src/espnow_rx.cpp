#include "espnow_rx.h"

#include <Arduino.h>
#include <esp_idf_version.h>
#include <esp_now.h>
#include <string.h>

#include "config.h"

static GhSensorPacket s_last{};
static uint32_t s_last_ms = 0;
static bool s_have_packet = false;
static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;

// The receive callback signature changed in ESP-IDF 5 (Arduino core 3.x).
#if ESP_IDF_VERSION_MAJOR >= 5
static void on_recv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  (void)info;  // TODO(A): filter by sender MAC if more nodes are added.
#else
static void on_recv(const uint8_t* mac, const uint8_t* data, int len) {
  (void)mac;
#endif
  if (data == nullptr) {
    return;
  }
  // Contract check: exact packet size, protocol version and node id.
  if (len != static_cast<int>(sizeof(GhSensorPacket))) {
    Serial.printf("[espnow_rx] drop packet, bad length %d\n", len);
    return;
  }

  GhSensorPacket pkt;
  memcpy(&pkt, data, sizeof(pkt));
  if (pkt.version != GH_PROTOCOL_VERSION) {
    Serial.printf("[espnow_rx] drop packet, bad version %u\n",
                  static_cast<unsigned>(pkt.version));
    return;
  }
  if (pkt.node_id != GH_NODE_ID_TRAY1) {
    Serial.printf("[espnow_rx] drop packet, unknown node %u\n",
                  static_cast<unsigned>(pkt.node_id));
    return;
  }

  portENTER_CRITICAL(&s_mux);
  s_last = pkt;
  s_last_ms = millis();
  s_have_packet = true;
  portEXIT_CRITICAL(&s_mux);
}

bool espnow_rx_init() {
  // Do not change the channel here: ESP-NOW must follow the channel that
  // WiFi negotiated with the router (the sensor node is configured to match).
  if (esp_now_init() != ESP_OK) {
    Serial.println("[espnow_rx] esp_now_init failed");
    return false;
  }
  if (esp_now_register_recv_cb(on_recv) != ESP_OK) {
    Serial.println("[espnow_rx] failed to register receive callback");
    return false;
  }
  Serial.println("[espnow_rx] listening");
  return true;
}

bool espnow_rx_get(GhSensorPacket& out, uint32_t& age_ms) {
  bool have;
  portENTER_CRITICAL(&s_mux);
  have = s_have_packet;
  out = s_last;
  uint32_t last_ms = s_last_ms;
  portEXIT_CRITICAL(&s_mux);

  if (!have) {
    age_ms = 0;
    return false;
  }
  age_ms = millis() - last_ms;
  return true;
}

bool node_online() {
  GhSensorPacket pkt;
  uint32_t age_ms = 0;
  if (!espnow_rx_get(pkt, age_ms)) {
    return false;
  }
  return age_ms < NODE_OFFLINE_MS;
}
