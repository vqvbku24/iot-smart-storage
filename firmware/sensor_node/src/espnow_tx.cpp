#include "espnow_tx.h"

#include <Arduino.h>
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <string.h>

#include "config.h"

static bool s_ready = false;
static const uint8_t s_central_mac[6] = CENTRAL_MAC;

bool espnow_tx_init() {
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

  esp_now_peer_info_t peer{};
  memcpy(peer.peer_addr, s_central_mac, sizeof(peer.peer_addr));
  peer.channel = ESPNOW_CHANNEL;
  peer.encrypt = false;

  if (!esp_now_is_peer_exist(s_central_mac)) {
    if (esp_now_add_peer(&peer) != ESP_OK) {
      Serial.println("[espnow_tx] failed to add central peer");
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
    return false;
  }
  // TODO(A): register a send callback and count failures/delivery reports.
  esp_err_t rc = esp_now_send(s_central_mac,
                              reinterpret_cast<const uint8_t*>(&pkt),
                              sizeof(pkt));
  if (rc != ESP_OK) {
    Serial.printf("[espnow_tx] send failed: %d\n", static_cast<int>(rc));
    return false;
  }
  return true;
}
