#include "ota_transport.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <WiFi.h>

#include "config.h"
#include "ota_engine.h"
#include "ota_types.h"
#include "ota_transport_protocol.h"
#include "ota_version.h"

#ifndef OTA_FW_TITLE
#define OTA_FW_TITLE "central_node"
#endif
#ifndef OTA_MQTT_CHUNK_SIZE
#define OTA_MQTT_CHUNK_SIZE 4096U
#endif
#ifndef OTA_CHUNK_TIMEOUT_MS
#define OTA_CHUNK_TIMEOUT_MS 15000UL
#endif
#ifndef OTA_CHUNK_MAX_RETRIES
#define OTA_CHUNK_MAX_RETRIES 3U
#endif

namespace {

constexpr char kAttributesTopic[] = "v1/devices/me/attributes";
constexpr char kAttributeResponseTopic[] = "v1/devices/me/attributes/response/+";
constexpr char kFirmwareResponseTopic[] = "v2/fw/response/+/chunk/+";
constexpr uint32_t kReconnectMs = 5000;
constexpr size_t kMqttBufferSize = OTA_MQTT_CHUNK_SIZE + 256U;

WiFiClient s_net;
PubSubClient s_mqtt(s_net);
OtaEngine* s_engine = nullptr;
uint32_t s_request_id = 0;
uint32_t s_expected_chunk = 0;
uint32_t s_request_sent_ms = 0;
uint32_t s_last_connect_attempt_ms = 0;
uint32_t s_last_status_attempt_ms = 0;
uint8_t s_chunk_retries = 0;
bool s_request_outstanding = false;
bool s_ready_to_reboot = false;
bool s_report_boot_updated = false;
bool s_boot_report_published = false;
bool s_was_connected = false;
char s_pending_error[48] = {};

struct MetadataCache {
  char title[64];
  char version[64];
  char checksum[65];
  char algorithm[16];
  uint32_t size;
  bool have_title;
  bool have_version;
  bool have_checksum;
  bool have_algorithm;
  bool have_size;
};
MetadataCache s_meta = {};

bool configured() {
  return COREIOT_HOST[0] && COREIOT_TOKEN_YOLO[0] &&
         strcmp(COREIOT_HOST, "coreiot.example.com") != 0 &&
         strcmp(COREIOT_TOKEN_YOLO, "replace-with-device-token") != 0;
}

bool publish_json(const char* topic, JsonDocument& doc) {
  char payload[320];
  const size_t n = serializeJson(doc, payload, sizeof(payload));
  return n > 0 && n < sizeof(payload) &&
         s_mqtt.publish(topic, reinterpret_cast<const uint8_t*>(payload),
                        static_cast<unsigned int>(n));
}

bool publish_state(const char* state, const char* error = nullptr) {
  JsonDocument doc;
  doc["fw_state"] = state;
  doc["current_fw_title"] = OTA_FW_TITLE;
  doc["current_fw_version"] = FW_VERSION;
  if (error && *error) doc["fw_error"] = error;
  const bool ok = publish_json(kAttributesTopic, doc);
  if (ok) Serial.printf("[ota-mqtt] state=%s\n", state);
  return ok;
}

void publish_or_queue_failure(const char* error) {
  const char* message = (error && *error) ? error : "COMMUNICATION_ERROR";
  strncpy(s_pending_error, message, sizeof(s_pending_error) - 1);
  s_pending_error[sizeof(s_pending_error) - 1] = '\0';
  if (s_mqtt.connected() && publish_state("FAILED", s_pending_error)) {
    s_pending_error[0] = '\0';
  }
}

void fail_session(OtaError error) {
  if (s_engine && s_engine->state() != OtaState::FAILED) {
    s_engine->abort_update(error);
  }
  const char* message = s_engine ? ota_error_str(s_engine->last_error()) : "COMMUNICATION_ERROR";
  publish_or_queue_failure(message);
  if (s_engine) s_engine->release_safety_lock_after_failure();
  s_request_outstanding = false;
}

void request_chunk(bool retry) {
  if (!s_engine || !s_mqtt.connected() || s_engine->state() != OtaState::DOWNLOADING) return;
  char topic[80];
  snprintf(topic, sizeof(topic), "v2/fw/request/%lu/chunk/%lu",
           (unsigned long)s_request_id, (unsigned long)s_expected_chunk);
  char size_text[16];
  snprintf(size_text, sizeof(size_text), "%u", (unsigned)OTA_MQTT_CHUNK_SIZE);
  if (s_mqtt.publish(topic, size_text)) {
    s_request_sent_ms = millis();
    s_request_outstanding = true;
    if (!retry) s_chunk_retries = 0;
  }
}

void try_publish_pre_reboot_states() {
  if (!s_engine || s_engine->state() != OtaState::SUCCESS ||
      s_ready_to_reboot || !s_mqtt.connected()) return;
  const uint32_t now = millis();
  if ((uint32_t)(now - s_last_status_attempt_ms) < 1000U) return;
  s_last_status_attempt_ms = now;
  const bool downloaded = publish_state("DOWNLOADED");
  const bool verified = downloaded && publish_state("VERIFIED");
  const bool updating = verified && publish_state("UPDATING");
  if (updating) s_ready_to_reboot = true;
}

void maybe_start_download() {
  if (!s_engine || !(s_meta.have_title && s_meta.have_version && s_meta.have_checksum &&
                     s_meta.have_algorithm && s_meta.have_size)) return;
  OtaMetadata meta = {s_meta.title, s_meta.version, "esp32s3", s_meta.size,
                      s_meta.algorithm, s_meta.checksum};
  if (!s_engine->handle_metadata(meta)) {
    if (s_engine->last_error() != OtaError::SAME_VERSION &&
        s_engine->last_error() != OtaError::SESSION_BUSY) {
      publish_or_queue_failure(ota_error_str(s_engine->last_error()));
    }
    return;
  }
  ++s_request_id;
  if (s_request_id == 0) ++s_request_id;
  if (!s_engine->start_download(s_request_id, millis())) {
    publish_or_queue_failure(ota_error_str(s_engine->last_error()));
    s_engine->release_safety_lock_after_failure();
    return;
  }
  s_expected_chunk = 0;
  s_ready_to_reboot = false;
  publish_state("DOWNLOADING");
  request_chunk(false);
}

void copy_json_string(JsonVariantConst root, const char* key, char* dst, size_t cap, bool& flag) {
  if (!root[key].is<const char*>()) return;
  const char* value = root[key].as<const char*>();
  if (!value || !*value || strlen(value) >= cap) {
    flag = false;
    return;
  }
  memcpy(dst, value, strlen(value) + 1);
  flag = true;
}

void handle_attributes(const uint8_t* payload, size_t length) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) {
    Serial.println("[ota-mqtt] rejected invalid attribute JSON");
    return;
  }
  JsonVariantConst root = doc.as<JsonVariantConst>();
  if (doc["shared"].is<JsonObjectConst>()) root = doc["shared"].as<JsonVariantConst>();
  copy_json_string(root, "fw_title", s_meta.title, sizeof(s_meta.title), s_meta.have_title);
  copy_json_string(root, "fw_version", s_meta.version, sizeof(s_meta.version), s_meta.have_version);
  copy_json_string(root, "fw_checksum", s_meta.checksum, sizeof(s_meta.checksum), s_meta.have_checksum);
  copy_json_string(root, "fw_checksum_algorithm", s_meta.algorithm,
                   sizeof(s_meta.algorithm), s_meta.have_algorithm);
  if (root["fw_size"].is<uint32_t>()) {
    s_meta.size = root["fw_size"].as<uint32_t>();
    s_meta.have_size = s_meta.size > 0;
  }
  maybe_start_download();
}

void handle_chunk(const char* topic, const uint8_t* payload, size_t length) {
  uint32_t request_id = 0;
  uint32_t chunk_index = 0;
  if (!ota_parse_fw_chunk_topic(topic, request_id, chunk_index)) return;
  if (!s_engine || !s_request_outstanding || request_id != s_request_id ||
      chunk_index != s_expected_chunk) {
    fail_session(request_id != s_request_id ? OtaError::REQUEST_ID_MISMATCH
                                            : OtaError::CHUNK_OUT_OF_ORDER);
    return;
  }
  s_request_outstanding = false;
  if (length == 0) {
    fail_session(OtaError::COMMUNICATION_ERROR);
    return;
  }
  if (!s_engine->process_chunk(request_id, chunk_index, payload, length, millis())) {
    publish_or_queue_failure(ota_error_str(s_engine->last_error()));
    s_engine->release_safety_lock_after_failure();
    return;
  }
  ++s_expected_chunk;
  if (s_engine->state() == OtaState::SUCCESS) {
    try_publish_pre_reboot_states();
    return;
  }
  request_chunk(false);
}

void mqtt_callback(char* topic, uint8_t* payload, unsigned int length) {
  if (strncmp(topic, "v2/fw/response/", 15) == 0) {
    handle_chunk(topic, payload, length);
  } else {
    handle_attributes(payload, length);
  }
}

void request_metadata() {
  JsonDocument doc;
  doc["sharedKeys"] = "fw_title,fw_version,fw_size,fw_checksum,fw_checksum_algorithm";
  char topic[64];
  snprintf(topic, sizeof(topic), "v1/devices/me/attributes/request/%lu",
           (unsigned long)(++s_request_id));
  publish_json(topic, doc);
}

void on_connected() {
  s_mqtt.subscribe(kAttributesTopic);
  s_mqtt.subscribe(kAttributeResponseTopic);
  s_mqtt.subscribe(kFirmwareResponseTopic);
  JsonDocument current;
  current["current_fw_title"] = OTA_FW_TITLE;
  current["current_fw_version"] = FW_VERSION;
  publish_json(kAttributesTopic, current);
  if (s_pending_error[0] && publish_state("FAILED", s_pending_error)) {
    s_pending_error[0] = '\0';
  }
  if (s_report_boot_updated && publish_state("UPDATED")) {
    s_boot_report_published = true;
    s_report_boot_updated = false;
  }
  request_metadata();
  Serial.println("[ota-mqtt] connected and subscribed");
}

void connect_if_needed() {
  if (!configured() || WiFi.status() != WL_CONNECTED || s_mqtt.connected()) return;
  const uint32_t now = millis();
  if ((uint32_t)(now - s_last_connect_attempt_ms) < kReconnectMs) return;
  s_last_connect_attempt_ms = now;
  uint8_t mac[6];
  WiFi.macAddress(mac);
  char client_id[40];
  snprintf(client_id, sizeof(client_id), "central-ota-%02x%02x%02x", mac[3], mac[4], mac[5]);
  if (s_mqtt.connect(client_id, COREIOT_TOKEN_YOLO, nullptr)) on_connected();
  else Serial.printf("[ota-mqtt] connect failed rc=%d\n", s_mqtt.state());
}

}  // namespace

void ota_transport_begin(OtaEngine* engine, bool report_boot_updated) {
  s_engine = engine;
  s_report_boot_updated = report_boot_updated;
  if (!configured()) {
    Serial.println("[ota-mqtt] disabled: local CoreIoT OTA identity is not configured");
    return;
  }
  if (COREIOT_PORT == 8883) {
    Serial.println("[ota-mqtt] disabled: TLS port requires a configured CA certificate");
    return;
  }
  s_mqtt.setServer(COREIOT_HOST, COREIOT_PORT);
  s_mqtt.setCallback(mqtt_callback);
  s_mqtt.setBufferSize(kMqttBufferSize);
  s_mqtt.setKeepAlive(30);
  s_mqtt.setSocketTimeout(2);
}

void ota_transport_loop() {
  connect_if_needed();
  const bool connected = s_mqtt.connected();
  if (connected) s_mqtt.loop();
  try_publish_pre_reboot_states();
  if (s_was_connected && !connected && s_engine && s_engine->is_updating()) {
    fail_session(OtaError::COMMUNICATION_ERROR);
  }
  s_was_connected = connected;

  if (s_engine && s_engine->state() == OtaState::DOWNLOADING) {
    const uint32_t now = millis();
    if (s_request_outstanding &&
        (uint32_t)(now - s_request_sent_ms) > OTA_CHUNK_TIMEOUT_MS) {
      if (s_chunk_retries < OTA_CHUNK_MAX_RETRIES) {
        ++s_chunk_retries;
        request_chunk(true);
      } else {
        s_engine->check_timeout(now, OTA_CHUNK_TIMEOUT_MS);
        if (s_engine->state() != OtaState::FAILED) s_engine->abort_update(OtaError::TIMEOUT);
        publish_or_queue_failure(ota_error_str(s_engine->last_error()));
        s_engine->release_safety_lock_after_failure();
        s_request_outstanding = false;
      }
    }
  }
}

bool ota_transport_ready_to_reboot() { return s_ready_to_reboot; }
bool ota_transport_boot_report_published() { return s_boot_report_published; }

