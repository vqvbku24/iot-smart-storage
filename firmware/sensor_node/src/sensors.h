#pragma once

#include <stdint.h>

// Yolo:Bit V5 / ESP32-S3 sensor bindings. GPIO4 is only a temporary P0
// candidate; keep this false until a wet test confirms the physical mapping.
inline constexpr uint8_t DHT20_I2C_SDA_GPIO = 22;
inline constexpr uint8_t DHT20_I2C_SCL_GPIO = 21;
inline constexpr uint8_t SOIL_PROVISIONAL_GPIO = 4;
inline constexpr bool P0_GPIO_CONFIRMED = false;
inline constexpr uint8_t DHT20_EXPECTED_ADDRESS = 0x38;

// Sentinel returned by soil_read_raw() when the ADC read is not usable.
#define SOIL_RAW_INVALID 0xFFFFu

// Initialize I2C (DHT20) and the soil moisture ADC pin.
bool sensors_init();

// Read temperature (deg C) and relative humidity (%RH).
// Returns false when the sensor read failed (values may be NAN).
bool sensors_read(float& t, float& h);

// Read the provisional GPIO4 ADC value (0..4095) or SOIL_RAW_INVALID.
uint16_t soil_read_raw();

// Map a raw ADC value to a 0..100 moisture percentage.
// Linear interpolation between SOIL_RAW_DRY and SOIL_RAW_WET, clamped to 0..100.
uint8_t soil_to_pct(uint16_t raw);

// False until calibration is explicitly confirmed with two usable endpoints.
bool soil_calibrated();
