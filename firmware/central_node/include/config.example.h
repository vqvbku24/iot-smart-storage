#pragma once

// Copy this file to config.h and fill in the real values.
// config.h is git-ignored; never commit real keys, tokens or passwords.

// ---------- WiFi ----------
#define WIFI_SSID "YOUR_WIFI_SSID"
#define WIFI_PASS "YOUR_WIFI_PASSWORD"

// ---------- Local HTTP API (T07) ----------
// Required header on POST /api/cmd: X-API-Key: <API_KEY>
#define API_KEY "change-me"  // TODO(A): use a long random value, keep it out of git

// ---------- Relays ----------
// TODO(A) VERIFY: chọn chân từ sơ đồ chân YoloUNO / sample của môn.
// KHÔNG dùng GPIO22-25 (ESP32-S3 không có các chân này) và tránh GPIO26-32
// (thường dành cho flash/PSRAM), GPIO19/20 (USB), các chân strapping.
// Đặt -1 cho tới khi xác nhận: relay_init() sẽ từ chối điều khiển relay,
// tránh trường hợp firmware chạy nhưng relay không bao giờ đóng.
#define PIN_RELAY_FAN (-1)
#define PIN_RELAY_PUMP (-1)
// Set true only after board pinout, polarity, boot/reset OFF and dummy load checks.
#define RELAY_PINS_CONFIRMED false
// HIGH nếu module relay active-high, LOW nếu active-low.
#define RELAY_ACTIVE_LEVEL HIGH

// Safety: the pump turns itself off after this long, even without a command.
#define PUMP_MAX_RUN_MS 30000UL

// Central node considers the sensor node offline after this long without a packet.
#define NODE_OFFLINE_MS 10000UL

// Optional RX sender allowlist after reading the Sensor Node STA MAC.
#define SENSOR_MAC_CONFIRMED false
#define SENSOR_MAC {0x00, 0x00, 0x00, 0x00, 0x00, 0x00}

// ---------- Firmware / OTA (T14) ----------
#define FW_VERSION "1.0.0"

// TODO(A) VERIFY: host/port and OTA flow must follow the CoreIOT sample.
#define COREIOT_HOST "coreiot.example.com"
#define COREIOT_PORT 1883
// Token of the `gh-yolo-central` device (used only for OTA + fw_version).
#define COREIOT_TOKEN_YOLO "replace-with-device-token"

// Must match the CoreIoT firmware package title. This identity is separate
// from the Python gateway device/token.
#define OTA_FW_TITLE "central_node"
#define OTA_MQTT_CHUNK_SIZE 4096U
#define OTA_CHUNK_TIMEOUT_MS 15000UL
#define OTA_CHUNK_MAX_RETRIES 3U
