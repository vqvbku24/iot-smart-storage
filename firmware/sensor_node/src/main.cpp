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

static_assert(
    ESPNOW_CHANNEL >= 1 && ESPNOW_CHANNEL <= 13,
    "ESPNOW_CHANNEL must be a valid 2.4 GHz channel from 1 to 13");
static_assert(SOIL_RAW_DRY >= 0 && SOIL_RAW_DRY <= 4095 &&
                  SOIL_RAW_WET >= 0 && SOIL_RAW_WET <= 4095 &&
                  SOIL_RAW_DRY != SOIL_RAW_WET,
              "Soil calibration endpoints must be distinct 12-bit ADC values");
// Sensor Node: read DHT20 + soil moisture, pack a GhSensorPacket and send it
// over ESP-NOW every SEND_INTERVAL_MS.

static uint32_t s_seq = 0;
static uint32_t s_last_send_ms = 0;
static uint32_t s_sent = 0;
static uint32_t s_failed = 0;
static uint32_t s_next_init_ms = 0;
static uint32_t s_retry_delay_ms = 1000;

static void print_boot_identity()
{
  const uint8_t central_mac[6] = CENTRAL_MAC;
  const bool psram_found = psramFound();
  uint8_t sta_mac[6];
  WiFi.macAddress(sta_mac);

  Serial.println("[sensor_node] role=Sensor Node");
  Serial.printf("[sensor_node] chip_model=%s chip_revision=%u flash_size=%lu bytes\n",
                ESP.getChipModel(), static_cast<unsigned>(ESP.getChipRevision()),
                static_cast<unsigned long>(ESP.getFlashChipSize()));
  Serial.printf("[sensor_node] psram_found=%s psram_size=%lu bytes\n",
                psram_found ? "yes" : "no",
                static_cast<unsigned long>(psram_found ? ESP.getPsramSize() : 0));
  Serial.printf("[sensor_node] STA MAC=%02X:%02X:%02X:%02X:%02X:%02X\n",
                sta_mac[0], sta_mac[1], sta_mac[2], sta_mac[3], sta_mac[4], sta_mac[5]);
  Serial.printf("[sensor_node] USB_CDC_ON_BOOT=%d ESP-NOW_channel=%u central_MAC=%02X:%02X:%02X:%02X:%02X:%02X\n",
                ARDUINO_USB_CDC_ON_BOOT, static_cast<unsigned>(ESPNOW_CHANNEL),
                central_mac[0], central_mac[1], central_mac[2], central_mac[3],
                central_mac[4], central_mac[5]);
  Serial.printf("[sensor_node] I2C SDA=GPIO%u SCL=GPIO%u DHT20_address=0x%02X\n",
                static_cast<unsigned>(DHT20_I2C_SDA_GPIO),
                static_cast<unsigned>(DHT20_I2C_SCL_GPIO),
                static_cast<unsigned>(DHT20_EXPECTED_ADDRESS));
  Serial.printf("[sensor_node] soil alias=A0 GPIO=%u hardware_confirmed=%s calibration_confirmed=%s\n",
                static_cast<unsigned>(SOIL_A0_GPIO),
                A0_GPIO_CONFIRMED ? "true" : "false",
                SOIL_CALIBRATION_CONFIRMED ? "true" : "false");
  Serial.println("[sensor_node] relay=disabled OTA=disabled");
  Serial.println("[sensor_node] ESP-NOW send_submit/delivery counters enabled");
}

void setup()
{
  Serial.begin(115200);
  const uint32_t serial_wait_started = millis();
  while (!Serial && millis() - serial_wait_started < 3000)
    delay(10);
  delay(200);
  Serial.println();
  Serial.println("[sensor_node] booting");
  WiFi.mode(WIFI_STA);
  print_boot_identity();

  if (!sensors_init())
  {
    Serial.println("[sensor_node] WARN: sensors_init failed");
  }
  s_next_init_ms = millis();

  // TODO(A): enter deep sleep between readings if battery powered.
  s_last_send_ms = millis();
}

void loop()
{
  const uint32_t now = millis();
  if (static_cast<int32_t>(now - s_next_init_ms) >= 0)
  {
    if (espnow_tx_init())
      s_retry_delay_ms = 1000;
    else
    {
      Serial.printf("[sensor_node] TX init retry in %lu ms\n",
                    static_cast<unsigned long>(s_retry_delay_ms));
      s_retry_delay_ms = s_retry_delay_ms < 30000 ? s_retry_delay_ms * 2 : 30000;
    }
    s_next_init_ms = now + (s_retry_delay_ms == 1000 ? 30000 : s_retry_delay_ms);
  }
  if (millis() - s_last_send_ms < SEND_INTERVAL_MS)
  {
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
  if (dht_ok)
  {
    pkt.status |= GH_STATUS_DHT_OK;
  }
  if (soil_ok)
  {
    pkt.status |= GH_STATUS_SOIL_OK;
  }
  pkt.uptime_s = millis() / 1000UL;

  bool ok = espnow_tx_send(pkt);
  if (ok)
  {
    s_sent++;
  }
  else
  {
    s_failed++;
  }

  if (dht_ok && soil_ok)
  {
    Serial.printf(
        "[sensor_node] seq=%lu dht20=OK temperature=%.2f humidity=%.2f "
        "soil_raw=%u soil_valid=yes soil_pct=%u%% status=0x%02X "
        "send_submit=%s sent=%lu failed=%lu\n",
        static_cast<unsigned long>(pkt.seq), pkt.temperature, pkt.humidity,
        static_cast<unsigned>(soil_raw), static_cast<unsigned>(pkt.soil_pct),
        static_cast<unsigned>(pkt.status), ok ? "OK" : "FAIL",
        static_cast<unsigned long>(s_sent), static_cast<unsigned long>(s_failed));
  }
  else if (dht_ok)
  {
    Serial.printf(
        "[sensor_node] seq=%lu dht20=OK temperature=%.2f humidity=%.2f "
        "soil_raw=%u soil_valid=no status=0x%02X send_submit=%s sent=%lu failed=%lu\n",
        static_cast<unsigned long>(pkt.seq), pkt.temperature, pkt.humidity,
        static_cast<unsigned>(soil_raw), static_cast<unsigned>(pkt.status),
        ok ? "OK" : "FAIL", static_cast<unsigned long>(s_sent),
        static_cast<unsigned long>(s_failed));
  }
  else if (soil_ok)
  {
    Serial.printf(
        "[sensor_node] seq=%lu dht20=ERROR temperature=null humidity=null "
        "soil_raw=%u soil_valid=yes soil_pct=%u%% status=0x%02X "
        "send_submit=%s sent=%lu failed=%lu\n",
        static_cast<unsigned long>(pkt.seq), static_cast<unsigned>(soil_raw),
        static_cast<unsigned>(pkt.soil_pct), static_cast<unsigned>(pkt.status),
        ok ? "OK" : "FAIL", static_cast<unsigned long>(s_sent),
        static_cast<unsigned long>(s_failed));
  }
  else
  {
    Serial.printf(
        "[sensor_node] seq=%lu dht20=ERROR temperature=null humidity=null "
        "soil_raw=%u soil_valid=no status=0x%02X send_submit=%s sent=%lu failed=%lu\n",
        static_cast<unsigned long>(pkt.seq), static_cast<unsigned>(soil_raw),
        static_cast<unsigned>(pkt.status), ok ? "OK" : "FAIL",
        static_cast<unsigned long>(s_sent),
        static_cast<unsigned long>(s_failed));
  }

  const EspnowTxStats tx = espnow_tx_stats();
  Serial.printf("[sensor_node] tx submit_ok=%lu submit_error=%lu delivery_ok=%lu delivery_fail=%lu pending~=%lu\n",
                static_cast<unsigned long>(tx.submit_ok), static_cast<unsigned long>(tx.submit_error),
                static_cast<unsigned long>(tx.delivery_ok), static_cast<unsigned long>(tx.delivery_fail),
                static_cast<unsigned long>(tx.submit_ok - tx.delivery_ok - tx.delivery_fail));

  // RX reports accepted-window gaps; TX delivery callbacks are not app ACKs.
}
