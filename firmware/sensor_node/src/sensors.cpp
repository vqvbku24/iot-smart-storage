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

bool sensors_init() {
  Wire.begin(I2C_SDA, I2C_SCL);
  Wire.setTimeOut(50);
  s_dht_present = s_dht.begin() && s_dht.isConnected();
  if (!s_dht_present) Serial.println("[sensors] DHT20 not detected; reads will retry");

  analogReadResolution(12);  // 0..4095 on ESP32
  pinMode(SOIL_ADC_PIN, INPUT);

  Serial.printf("[sensors] init done (soil ADC pin %d)\n", SOIL_ADC_PIN);
  if (!gh_soil_calibration_valid(SOIL_CALIBRATION_CONFIRMED, SOIL_RAW_DRY, SOIL_RAW_WET))
    Serial.println("[sensors] soil calibration unconfirmed/invalid; SOIL_OK disabled");
  return s_dht_present;
}

bool sensors_read(float& t, float& h) {
  t = NAN;
  h = NAN;
  if (!s_dht_present) s_dht_present = s_dht.begin() && s_dht.isConnected();
  if (!s_dht_present) return false;
  const int rc = s_dht.read();
  if (rc != DHT20_OK) {
    Serial.printf("[sensors] DHT20 read error=%d\n", rc);
    return false;
  }
  const float next_t = s_dht.getTemperature();
  const float next_h = s_dht.getHumidity();
  if (!gh_dht_valid(next_t, next_h)) return false;
  t = next_t;
  h = next_h;
  return true;
}

uint16_t soil_read_raw() {
  // Average several samples to reduce ADC noise.
  uint32_t sum = 0;
  for (unsigned i = 0; i < SOIL_SAMPLES; i++) {
    int v = analogRead(SOIL_ADC_PIN);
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
  return gh_soil_calibration_valid(SOIL_CALIBRATION_CONFIRMED, SOIL_RAW_DRY, SOIL_RAW_WET);
}
