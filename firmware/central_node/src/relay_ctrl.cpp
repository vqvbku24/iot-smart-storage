#include "relay_ctrl.h"

#include <Arduino.h>

#include "config.h"

static bool s_fan_on = false;
static bool s_pump_on = false;
static bool s_pins_ready = false;
static uint32_t s_pump_started_ms = 0;

static void write_pin(uint8_t pin, bool on) {
  digitalWrite(pin, on ? RELAY_ACTIVE_LEVEL : !RELAY_ACTIVE_LEVEL);
}

void relay_init() {
  // Both pins must be verified and set in config.h. -1 means "not configured"
  // (see the safety note in config.example.h).
  if (PIN_RELAY_FAN < 0 || PIN_RELAY_PUMP < 0) {
    s_pins_ready = false;
    s_fan_on = false;
    s_pump_on = false;
    Serial.println("[relay] ERROR: relay pins are not configured (-1).");
    Serial.println("[relay] TODO(A): set PIN_RELAY_FAN/PUMP from the YoloUNO pinout, then reboot.");
    Serial.println("[relay] Relays are DISABLED until then.");
    return;
  }

  pinMode(PIN_RELAY_FAN, OUTPUT);
  pinMode(PIN_RELAY_PUMP, OUTPUT);
  write_pin(PIN_RELAY_FAN, false);
  write_pin(PIN_RELAY_PUMP, false);
  s_fan_on = false;
  s_pump_on = false;
  s_pump_started_ms = 0;
  s_pins_ready = true;
  Serial.println("[relay] initialized (fan=OFF, pump=OFF)");
}

bool relay_set(Device dev, bool on) {
  if (!s_pins_ready) {
    Serial.printf("[relay] refused %s=%s: pins not configured\n",
                  dev == DEV_FAN ? "fan" : "pump", on ? "ON" : "OFF");
    return false;
  }

  switch (dev) {
    case DEV_FAN:
      // TODO(A): minimum on/off time to protect the relay against chatter.
      s_fan_on = on;
      write_pin(PIN_RELAY_FAN, on);
      break;

    case DEV_PUMP:
      // Start the safety timer only on a real OFF -> ON transition, so a
      // repeated "on" command cannot extend the maximum run time.
      if (on && !s_pump_on) {
        s_pump_started_ms = millis();
      }
      s_pump_on = on;
      write_pin(PIN_RELAY_PUMP, on);
      break;

    default:
      return false;
  }

  Serial.printf("[relay] %s -> %s\n", dev == DEV_FAN ? "fan" : "pump",
                on ? "ON" : "OFF");
  return true;
}

bool relay_get(Device dev) {
  if (!s_pins_ready) {
    return false;
  }
  switch (dev) {
    case DEV_FAN:
      return s_fan_on;
    case DEV_PUMP:
      return s_pump_on;
    default:
      return false;
  }
}

void relay_tick() {
  // Safety mechanism required by the protocol: the pump never runs longer
  // than PUMP_MAX_RUN_MS, even if the OFF command is lost.
  if (s_pump_on && (millis() - s_pump_started_ms >= PUMP_MAX_RUN_MS)) {
    Serial.printf("[relay] pump safety timeout (%lu ms), forcing OFF\n",
                  static_cast<unsigned long>(PUMP_MAX_RUN_MS));
    relay_set(DEV_PUMP, false);
  }
}
