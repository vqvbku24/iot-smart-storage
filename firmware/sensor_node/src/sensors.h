#pragma once

#include <stdint.h>

// Official OhStem YoloUNO variant (v3.1.3): A4/SDA=GPIO11, A5/SCL=GPIO12,
// and A0=GPIO1. All four red I2C ports expose the same SDA/SCL bus.
inline constexpr uint8_t DHT20_I2C_SDA_GPIO = 11;
inline constexpr uint8_t DHT20_I2C_SCL_GPIO = 12;
inline constexpr uint8_t SOIL_A0_GPIO = 1;
inline constexpr bool A0_GPIO_CONFIRMED = true;
inline constexpr uint8_t DHT20_EXPECTED_ADDRESS = 0x38;

// Sentinel returned by soil_read_raw() when the ADC read is not usable.
#define SOIL_RAW_INVALID 0xFFFFu

// Initialize I2C (DHT20) and the soil moisture ADC pin.
bool sensors_init();

// Read temperature (deg C) and relative humidity (%RH).
// Returns false when the sensor read failed (values may be NAN).
bool sensors_read(float& t, float& h);

// Read the YoloUNO A0/GPIO1 ADC value (0..4095) or SOIL_RAW_INVALID.
uint16_t soil_read_raw();

// Map a raw ADC value to a 0..100 moisture percentage.
// Linear interpolation between SOIL_RAW_DRY and SOIL_RAW_WET, clamped to 0..100.
uint8_t soil_to_pct(uint16_t raw);

// False until calibration is explicitly confirmed with two usable endpoints.
bool soil_calibrated();
