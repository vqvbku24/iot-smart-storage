#include "espnow_rx.h"

#include <Arduino.h>
#include <esp_idf_version.h>
#include <esp_now.h>
#include <string.h>

#include "config.h"
#include "gh_validation.h"

#if NODE_OFFLINE_MS < 1 || NODE_OFFLINE_MS >= 0x80000000UL
#error "NODE_OFFLINE_MS must be positive and below 2^31"
#endif

namespace {
struct Received {
  GhSensorPacket packet;
  uint8_t mac[6];
  uint32_t received_ms;
  int len;
};
constexpr uint8_t QUEUE_SIZE = 8;
Received queue[QUEUE_SIZE];
uint8_t head = 0, tail = 0, count = 0;
GhSensorPacket last{};
uint32_t last_ms = 0;
bool have = false;
uint32_t epoch = 0, first_seq = 0, unique = 0, gap = 0;
uint32_t drop_queue = 0, drop_envelope = 0, drop_duplicate = 0, drop_late = 0;
uint32_t sanitized = 0, suspected_restart = 0;
bool restart_candidate = false;
GhSensorPacket candidate{};
uint32_t candidate_ms = 0;
portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;

bool allowed_mac(const uint8_t* mac) {
#ifdef SENSOR_MAC_CONFIRMED
#if SENSOR_MAC_CONFIRMED
  const uint8_t expected[6] = SENSOR_MAC;
  return memcmp(mac, expected, 6) == 0;
#endif
#endif
  (void)mac;
  return true;
}

#if ESP_IDF_VERSION_MAJOR >= 5
void on_recv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  const uint8_t* mac = info ? info->src_addr : nullptr;
#else
void on_recv(const uint8_t* mac, const uint8_t* data, int len) {
#endif
  if (!data || !mac) return;
  portENTER_CRITICAL(&mux);
  if (count == QUEUE_SIZE) {
    ++drop_queue;
  } else {
    Received& slot = queue[tail];
    slot.len = len;
    if (len == static_cast<int>(sizeof(GhSensorPacket)))
      memcpy(&slot.packet, data, sizeof(slot.packet));
    memcpy(slot.mac, mac, 6);
    slot.received_ms = millis();
    tail = (tail + 1) % QUEUE_SIZE;
    ++count;
  }
  portEXIT_CRITICAL(&mux);
}

bool take(Received& out) {
  portENTER_CRITICAL(&mux);
  if (!count) {
    portEXIT_CRITICAL(&mux);
    return false;
  }
  out = queue[head];
  head = (head + 1) % QUEUE_SIZE;
  --count;
  portEXIT_CRITICAL(&mux);
  return true;
}

void accept(const GhSensorPacket& pkt, uint32_t received_ms, bool new_epoch) {
  portENTER_CRITICAL(&mux);
  if (new_epoch) {
    ++epoch;
    first_seq = pkt.seq;
    unique = 0;
    gap = 0;
  } else if (have) {
    gap += pkt.seq - last.seq - 1;
  }
  ++unique;
  last = pkt;
  last_ms = received_ms;
  have = true;
  portEXIT_CRITICAL(&mux);
}
}  // namespace

bool espnow_rx_init() {
#ifdef SENSOR_MAC_CONFIRMED
#if SENSOR_MAC_CONFIRMED
  const uint8_t expected[6] = SENSOR_MAC;
  bool any = false;
  for (uint8_t b : expected) any |= b != 0;
  if (!any || (expected[0] & 1)) {
    Serial.println("[espnow_rx] invalid SENSOR_MAC allowlist; configure real unicast STA MAC");
    return false;
  }
#endif
#endif
  if (esp_now_init() != ESP_OK) return false;
  if (esp_now_register_recv_cb(on_recv) != ESP_OK) {
    esp_now_deinit();
    return false;
  }
  Serial.println("[espnow_rx] listening; MAC allowlist requires SENSOR_MAC_CONFIRMED");
  return true;
}

void espnow_rx_poll() {
  Received item;
  for (uint8_t processed = 0; processed < QUEUE_SIZE && take(item); ++processed) {
    GhSensorPacket pkt = item.packet;
    if (item.len != sizeof(GhSensorPacket) || !allowed_mac(item.mac) ||
        pkt.version != GH_PROTOCOL_VERSION || pkt.node_id != GH_NODE_ID_TRAY1) {
      ++drop_envelope;
      continue;
    }
    const uint8_t valid = gh_sanitized_status(pkt);
    if (valid != (pkt.status & (GH_STATUS_DHT_OK | GH_STATUS_SOIL_OK))) ++sanitized;
    pkt.status = valid;
    if (!have) {
      accept(pkt, item.received_ms, true);
      continue;
    }
    const uint32_t delta = pkt.seq - last.seq;
    if (gh_seq_forward(pkt.seq, last.seq)) {
      restart_candidate = false;
      accept(pkt, item.received_ms, false);
    } else if (delta == 0) {
      ++drop_duplicate;
    } else {
      if (item.received_ms - last_ms >= NODE_OFFLINE_MS && pkt.seq < last.seq &&
          pkt.uptime_s < last.uptime_s) {
        if (restart_candidate && gh_seq_forward(pkt.seq, candidate.seq) &&
            pkt.uptime_s >= candidate.uptime_s &&
            item.received_ms - candidate_ms < NODE_OFFLINE_MS) {
          ++suspected_restart;
          accept(pkt, item.received_ms, true);
          restart_candidate = false;
        } else {
          candidate = pkt;
          candidate_ms = item.received_ms;
          restart_candidate = true;
        }
      } else {
        ++drop_late;
      }
    }
  }
}

bool espnow_rx_get(GhSensorPacket& out, uint32_t& age_ms) {
  portENTER_CRITICAL(&mux);
  bool found = have;
  out = last;
  uint32_t received_ms = last_ms;
  portEXIT_CRITICAL(&mux);
  age_ms = found ? millis() - received_ms : 0;
  return found;
}

bool node_online() {
  GhSensorPacket pkt;
  uint32_t age;
  return espnow_rx_get(pkt, age) && age < NODE_OFFLINE_MS;
}

EspnowRxStats espnow_rx_stats() {
  portENTER_CRITICAL(&mux);
  EspnowRxStats result{epoch, first_seq, last.seq, unique, gap, drop_queue,
                       drop_envelope, drop_duplicate, drop_late, sanitized,
                       suspected_restart};
  portEXIT_CRITICAL(&mux);
  return result;
}
