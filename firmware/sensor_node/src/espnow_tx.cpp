#include "espnow_tx.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <esp_idf_version.h>
#include <string.h>

#include "config.h"

static bool s_ready = false;
static const uint8_t s_central_mac[6] = CENTRAL_MAC;
static portMUX_TYPE s_mux = portMUX_INITIALIZER_UNLOCKED;
static EspnowTxStats s_stats{};

#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(5, 5, 0)
static void on_sent(const esp_now_send_info_t*, esp_now_send_status_t status) {
#else
static void on_sent(const uint8_t*, esp_now_send_status_t status) {
#endif
  portENTER_CRITICAL(&s_mux);
  if (status == ESP_NOW_SEND_SUCCESS) ++s_stats.delivery_ok;
  else ++s_stats.delivery_fail;
  portEXIT_CRITICAL(&s_mux);
}

static bool valid_mac() {
  bool any = false;
  for (uint8_t b : s_central_mac) any |= b != 0;
  return any && !(s_central_mac[0] & 1);  // Unicast, not broadcast/multicast.
}

bool espnow_tx_init() {
  if (s_ready) return true;
  if (!valid_mac()) {
    Serial.println("[espnow_tx] invalid CENTRAL_MAC: configure real unicast STA MAC");
    return false;
  }
  if (ESPNOW_CHANNEL < 1 || ESPNOW_CHANNEL > 14) {
    Serial.println("[espnow_tx] invalid ESPNOW_CHANNEL");
    return false;
  }
  // ESP-NOW needs the radio in station mode; no router connection is required.
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  if (esp_wifi_set_channel(ESPNOW_CHANNEL, WIFI_SECOND_CHAN_NONE) != ESP_OK) {
    Serial.println("[espnow_tx] failed to set channel");
    return false;
  }

  if (esp_now_init() != ESP_OK) {
    Serial.println("[espnow_tx] esp_now_init failed");
    return false;
  }
  if (esp_now_register_send_cb(on_sent) != ESP_OK) {
    esp_now_deinit();
    Serial.println("[espnow_tx] send callback registration failed");
    return false;
  }

  esp_now_peer_info_t peer{};
  memcpy(peer.peer_addr, s_central_mac, sizeof(peer.peer_addr));
  peer.channel = ESPNOW_CHANNEL;
  peer.encrypt = false;

  if (!esp_now_is_peer_exist(s_central_mac)) {
    if (esp_now_add_peer(&peer) != ESP_OK) {
      Serial.println("[espnow_tx] failed to add central peer");
      esp_now_deinit();
      return false;
    }
  }

  s_ready = true;
  Serial.printf("[espnow_tx] ready on channel %d, peer %02X:%02X:%02X:%02X:%02X:%02X\n",
                ESPNOW_CHANNEL, s_central_mac[0], s_central_mac[1], s_central_mac[2],
                s_central_mac[3], s_central_mac[4], s_central_mac[5]);
  return true;
}

bool espnow_tx_send(const GhSensorPacket& pkt) {
  if (!s_ready) {
    portENTER_CRITICAL(&s_mux);
    ++s_stats.submit_error;
    portEXIT_CRITICAL(&s_mux);
    return false;
  }
  // TODO(A): register a send callback and count failures/delivery reports.
  esp_err_t rc = esp_now_send(s_central_mac,
                              reinterpret_cast<const uint8_t*>(&pkt),
                              sizeof(pkt));
  if (rc != ESP_OK) {
    portENTER_CRITICAL(&s_mux);
    ++s_stats.submit_error;
    portEXIT_CRITICAL(&s_mux);
    Serial.printf("[espnow_tx] send failed: %d\n", static_cast<int>(rc));
    return false;
  }
  portENTER_CRITICAL(&s_mux);
  ++s_stats.submit_ok;
  portEXIT_CRITICAL(&s_mux);
  return true;
}

EspnowTxStats espnow_tx_stats() {
  portENTER_CRITICAL(&s_mux);
  EspnowTxStats copy = s_stats;
  portEXIT_CRITICAL(&s_mux);
  return copy;
}
