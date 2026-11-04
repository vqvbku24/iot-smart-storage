#pragma once

// Devices controlled by the central node.
enum Device { DEV_FAN, DEV_PUMP };

// Configure relay pins and start with both devices OFF.
void relay_init();

// Switch a device on/off. Returns false for an unknown device.
bool relay_set(Device dev, bool on);

// Current commanded state.
bool relay_get(Device dev);

// Safety tick: force the pump off after PUMP_MAX_RUN_MS. Call from loop().
void relay_tick();
