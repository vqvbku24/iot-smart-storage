#include "sensors.h"

#include <Arduino.h>
#include <Wire.h>
#include <DHT20.h>
#include <cmath>

#include "config.h"

static DHT20 s_dht;

bool sensors_init() {
  Wire.begin(I2C_SDA, I2C_SCL);
  // TODO(A): check the DHT20 status byte and log a clear error if absent.
  s_dht.begin();

  analogReadResolution(12);  // 0..4095 on ESP32
  pinMode(SOIL_ADC_PIN, INPUT);

  Serial.printf("[sensors] init done (soil ADC pin %d)\n", SOIL_ADC_PIN);
  return true;
}

bool sensors_read(float& t, float& h) {
  // TODO(A): validate the DHT20 status/CRC. The library API for error codes
  // differs between versions, so the skeleton relies on NAN values instead.
  s_dht.read();

  t = s_dht.getTemperature();
  h = s_dht.getHumidity();

  if (std::isnan(t) || std::isnan(h)) {
    Serial.println("[sensors] DHT20 read failed");
    return false;
  }
  return true;
}

uint16_t soil_read_raw() {
  // Average several samples to reduce ADC noise.
  uint32_t sum = 0;
  for (uint8_t i = 0; i < SOIL_SAMPLES; i++) {
    int v = analogRead(SOIL_ADC_PIN);
    if (v < 0) {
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
  if (raw == SOIL_RAW_INVALID) {
    return 0;
  }
  // Guard against a misconfigured calibration.
  if (SOIL_RAW_DRY == SOIL_RAW_WET) {
    return 0;
  }

  // Higher ADC = drier for a typical resistive probe, so DRY maps to 0 %.
  // The formula also works if the two constants are swapped.
  float pct = 100.0f *
              (static_cast<float>(SOIL_RAW_DRY) - static_cast<float>(raw)) /
              (static_cast<float>(SOIL_RAW_DRY) - static_cast<float>(SOIL_RAW_WET));

  pct = constrain(pct, 0.0f, 100.0f);
  return static_cast<uint8_t>(pct + 0.5f);
}
