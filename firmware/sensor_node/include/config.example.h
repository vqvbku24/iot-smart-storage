#pragma once

// Copy this file to config.h and fill in the real values.
// config.h is git-ignored; never commit real keys or credentials.

// ---------- ESP-NOW ----------
// Both nodes must use the same WiFi channel. YoloUNO prints its channel on boot.
#define ESPNOW_CHANNEL 6

// MAC address of the YoloUNO central node (printed by central_node on boot).
// TODO(A): fill in the 6 bytes, e.g. {0x24, 0x6F, 0x28, 0xAA, 0xBB, 0xCC}.
#define CENTRAL_MAC {0x00, 0x00, 0x00, 0x00, 0x00, 0x00}  // TODO(A): VERIFY with real MAC

// ---------- Timing ----------
#define SEND_INTERVAL_MS 2000

// ---------- Soil moisture sensor ----------
// Use an ADC1 pin only (GPIO32..39). ADC2 conflicts with WiFi/ESP-NOW.
#define SOIL_ADC_PIN 34
// Raw ADC value in dry air (higher = drier for a typical resistive probe).
#define SOIL_RAW_DRY 3200  // TODO(A): VERIFY calibration
// Raw ADC value in water / fully wet soil.
#define SOIL_RAW_WET 1200  // TODO(A): VERIFY calibration
// Keep false until both endpoints have been measured on the actual probe.
#define SOIL_CALIBRATION_CONFIRMED false
// Number of ADC samples averaged per reading.
#define SOIL_SAMPLES 8

// ---------- DHT20 (I2C) ----------
#define I2C_SDA 21
#define I2C_SCL 22
