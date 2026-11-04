#include "wifi_manager.h"

#include <Arduino.h>
#include <WiFi.h>

#include "config.h"

static uint32_t s_last_attempt_ms = 0;
static const uint32_t RECONNECT_INTERVAL_MS = 5000;

bool wifi_connect(uint32_t timeout_ms) {
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  Serial.printf("[wifi] connecting to \"%s\"", WIFI_SSID);
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - start) < timeout_ms) {
    delay(250);
    Serial.print('.');
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[wifi] connected, IP=%s RSSI=%d dBm channel=%d\n",
                  WiFi.localIP().toString().c_str(), WiFi.RSSI(),
                  static_cast<int>(WiFi.channel()));
    return true;
  }

  Serial.println("[wifi] connect timeout (will retry in background)");
  return false;
}

void wifi_ensure_connected() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  if (millis() - s_last_attempt_ms < RECONNECT_INTERVAL_MS) {
    return;
  }
  s_last_attempt_ms = millis();

  // TODO(A): avoid blocking the web server while reconnecting; keep this
  // non-blocking or move it to a separate task if the UI stutters.
  Serial.println("[wifi] link lost, reconnecting...");
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

int wifi_rssi() {
  return (WiFi.status() == WL_CONNECTED) ? WiFi.RSSI() : 0;
}
