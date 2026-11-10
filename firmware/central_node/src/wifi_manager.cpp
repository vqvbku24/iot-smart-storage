#include "wifi_manager.h"

#include <Arduino.h>
#include <WiFi.h>

#include "config.h"

static uint32_t s_last_attempt_ms = 0;
static const uint32_t RECONNECT_INTERVAL_MS = 15000;
static bool s_was_connected = false;
static int s_previous_channel = 0;

bool wifi_connect(uint32_t timeout_ms) {
  (void)timeout_ms;  // Connection progresses in wifi_ensure_connected().
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  s_last_attempt_ms = millis();
  Serial.println("[wifi] connecting asynchronously");
  return WiFi.status() == WL_CONNECTED;
}

void wifi_ensure_connected() {
  if (WiFi.status() == WL_CONNECTED) {
    if (!s_was_connected || s_previous_channel != WiFi.channel()) {
      s_was_connected = true;
      s_previous_channel = WiFi.channel();
      Serial.printf("[wifi] connected IP=%s RSSI=%d channel=%d; Sensor fixed channel must match\n",
                    WiFi.localIP().toString().c_str(), WiFi.RSSI(), s_previous_channel);
    }
    return;
  }
  if (s_was_connected) Serial.println("[wifi] link lost");
  s_was_connected = false;
  if (millis() - s_last_attempt_ms < RECONNECT_INTERVAL_MS) {
    return;
  }
  s_last_attempt_ms = millis();

  // TODO(A): avoid blocking the web server while reconnecting; keep this
  // non-blocking or move it to a separate task if the UI stutters.
  Serial.println("[wifi] link lost, reconnecting...");
  WiFi.begin(WIFI_SSID, WIFI_PASS);
}

int wifi_rssi() {
  return (WiFi.status() == WL_CONNECTED) ? WiFi.RSSI() : 0;
}
