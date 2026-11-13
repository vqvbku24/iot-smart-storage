#include "sensors.h"

#include <Arduino.h>
#include <Wire.h>
#include <DHT20.h>
#include <cmath>

#include "config.h"
#include "gh_validation.h"

#if SOIL_SAMPLES < 1 || SOIL_SAMPLES > 64
#error "SOIL_SAMPLES must be between 1 and 64"
#endif

#ifndef SOIL_CALIBRATION_CONFIRMED
#define SOIL_CALIBRATION_CONFIRMED false
#endif

static DHT20 s_dht;
static bool s_dht_present = false;

static_assert(SOIL_A0_GPIO == 1,
              "YoloUNO A0 must remain bound to the verified GPIO1 mapping");
static_assert(SOIL_A0_GPIO != 19 && SOIL_A0_GPIO != 20 && SOIL_A0_GPIO != 34,
              "Soil input must not use native USB or legacy ESP32 GPIO34");

bool sensors_init() {
  // Initialize the verified YoloUNO bus once; do not runtime-remap I2C.
  Wire.begin(DHT20_I2C_SDA_GPIO, DHT20_I2C_SCL_GPIO);
  Wire.setTimeOut(50);
  s_dht_present = s_dht.begin() && s_dht.isConnected();
  Serial.printf("[sensors] DHT20 init=%s expected_address=0x%02X SDA=GPIO%u SCL=GPIO%u\n",
                s_dht_present ? "OK" : "NOT_DETECTED",
                static_cast<unsigned>(DHT20_EXPECTED_ADDRESS),
                static_cast<unsigned>(DHT20_I2C_SDA_GPIO),
                static_cast<unsigned>(DHT20_I2C_SCL_GPIO));
  if (!s_dht_present) Serial.println("[sensors] DHT20 reads will retry");

  analogReadResolution(12);  // 0..4095 on ESP32-S3
  analogSetPinAttenuation(SOIL_A0_GPIO, ADC_11db);
  pinMode(SOIL_A0_GPIO, INPUT);

  Serial.printf("[sensors] soil alias=A0 GPIO=%u A0_GPIO_CONFIRMED=%s, 12-bit raw\n",
                static_cast<unsigned>(SOIL_A0_GPIO),
                A0_GPIO_CONFIRMED ? "true" : "false");
  if (!gh_soil_calibration_valid(SOIL_CALIBRATION_CONFIRMED, SOIL_RAW_DRY, SOIL_RAW_WET))
    Serial.println("[sensors] soil calibration unconfirmed/invalid; SOIL_OK disabled");
  return s_dht_present;
}

bool sensors_read(float& t, float& h) {
  t = NAN;
  h = NAN;
  if (!s_dht_present) s_dht_present = s_dht.begin() && s_dht.isConnected();
  if (!s_dht_present) {
    Serial.println("[sensors] DHT20 read=NOT_CONNECTED");
    return false;
  }
  const int rc = s_dht.read();
  if (rc != DHT20_OK) {
    Serial.printf("[sensors] DHT20 read error=%d\n", rc);
    return false;
  }
  const float next_t = s_dht.getTemperature();
  const float next_h = s_dht.getHumidity();
  if (!gh_dht_valid(next_t, next_h)) {
    Serial.println("[sensors] DHT20 read=INVALID_RANGE");
    return false;
  }
  t = next_t;
  h = next_h;
  Serial.printf("[sensors] DHT20 read=OK temperature=%.2f humidity=%.2f\n", t, h);
  return true;
}

uint16_t soil_read_raw() {
  // Average several samples to reduce ADC noise.
  uint32_t sum = 0;
  for (unsigned i = 0; i < SOIL_SAMPLES; i++) {
    int v = analogRead(SOIL_A0_GPIO);
    if (v < 0 || v > 4095) {
      return SOIL_RAW_INVALID;
    }
    sum += static_cast<uint32_t>(v);
    delay(2);
  }
  uint16_t raw = static_cast<uint16_t>(sum / SOIL_SAMPLES);
  if (raw > 4095) {
    return SOIL_RAW_INVALID;
  }
  return raw;
}

uint8_t soil_to_pct(uint16_t raw) {
  if (!soil_calibrated() || raw > 4095) return 0;
  return gh_soil_percent(raw, SOIL_RAW_DRY, SOIL_RAW_WET);
}

bool soil_calibrated() {
  return A0_GPIO_CONFIRMED &&
         gh_soil_calibration_valid(SOIL_CALIBRATION_CONFIRMED, SOIL_RAW_DRY, SOIL_RAW_WET);
}
