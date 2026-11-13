#pragma once

// Copy this file to config.h and fill in the real values.
// config.h is git-ignored; never commit real keys or credentials.

// ---------- ESP-NOW ----------
// Both YoloUNO nodes must use the same WiFi channel. The verified Central Node
// hotspot currently uses channel 1.
#define ESPNOW_CHANNEL 1

// MAC address of the YoloUNO Central Node (printed by central_node on boot).
// TODO(A): fill in the 6 bytes, e.g. {0x24, 0x6F, 0x28, 0xAA, 0xBB, 0xCC}.
#define CENTRAL_MAC {0x00, 0x00, 0x00, 0x00, 0x00, 0x00}  // TODO(A): VERIFY with real MAC

// ---------- Timing ----------
#define SEND_INTERVAL_MS 2000

// ---------- Soil moisture sensor ----------
// Connect the sensor to the yellow YoloUNO A0 port. The official OhStem
// YoloUNO variant maps A0 to ESP32-S3 GPIO1. Do not exceed 3.3 V at A0.
// Raw ADC value in dry air (higher = drier for a typical resistive probe).
#define SOIL_RAW_DRY 3200  // TODO(A): VERIFY calibration
// Raw ADC value in water / fully wet soil.
#define SOIL_RAW_WET 1200  // TODO(A): VERIFY calibration
// Keep false until both endpoints have been measured on the actual probe.
#define SOIL_CALIBRATION_CONFIRMED false
// Number of ADC samples averaged per reading.
#define SOIL_SAMPLES 8

// ---------- DHT20 (I2C) ----------
// All red YoloUNO I2C ports share the board I2C bus. The official OhStem
// variant maps SDA/A4 to GPIO11 and SCL/A5 to GPIO12; DHT20 address is 0x38.
