#include "ota_service.h"

#include <Arduino.h>
#include <Update.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#include <esp_partition.h>

#include "ota_version.h"
#include "ota_engine.h"
#include "ota_types.h"
#include "ota_transport.h"
#include "relay_ctrl.h"

namespace {

#ifndef OTA_FW_TITLE
#define OTA_FW_TITLE "central_node"
#endif

class Esp32OtaWriter : public IOtaWriter {
public:
  Esp32OtaWriter() : err_msg_("") {}

  bool begin(size_t total_size) override {
    const esp_partition_t* p = esp_ota_get_next_update_partition(NULL);
    if (!p) {
      err_msg_ = "no_ota_partition";
      return false;
    }
    if (total_size > p->size) {
      err_msg_ = "size_exceeds_partition";
      return false;
    }
    if (!Update.begin(total_size, U_FLASH)) {
      err_msg_ = "update_begin_failed";
      return false;
    }
    return true;
  }

  bool write(const uint8_t* data, size_t len) override {
    if (Update.write(const_cast<uint8_t*>(data), len) != len) {
      err_msg_ = "update_write_failed";
      return false;
    }
    return true;
  }

  bool end() override {
    if (!Update.end(true)) {
      err_msg_ = "update_end_failed";
      return false;
    }
    return true;
  }

  void abort() override {
    Update.abort();
  }

  size_t slot_size() const override {
    const esp_partition_t* p = esp_ota_get_next_update_partition(NULL);
    return p ? p->size : 0;
  }

  const char* last_error() const override {
    return err_msg_;
  }

private:
  const char* err_msg_;
};

static Esp32OtaWriter s_writer;
static OtaEngine s_engine(&s_writer, OTA_FW_TITLE, FW_VERSION, "esp32s3");
static Preferences s_ota_prefs;
static bool s_boot_updated = false;
static bool s_pending_saved = false;

static void ota_safety_actuators_off() {
  relay_set(DEV_FAN, false);
  relay_set(DEV_PUMP, false);
  Serial.println("[ota] safety: fan and pump forced OFF for firmware update");
}

}  // namespace

void ota_begin() {
  s_engine.set_safety_callback(ota_safety_actuators_off);

  const esp_partition_t* running = esp_ota_get_running_partition();
  const esp_partition_t* next = esp_ota_get_next_update_partition(NULL);

  Serial.printf("[ota] initialized: running fw_version=%s marker=%s\n",
                FW_VERSION, FW_BUILD_MARKER);
  if (running) {
    Serial.printf("[ota] running partition: label=%s offset=0x%08lx size=0x%08lx\n",
                  running->label, (unsigned long)running->address, (unsigned long)running->size);
  }
  if (next) {
    Serial.printf("[ota] target inactive partition: label=%s offset=0x%08lx size=0x%08lx\n",
                  next->label, (unsigned long)next->address, (unsigned long)next->size);
  } else {
    Serial.println("[ota] NOTICE: No inactive OTA partition found (no_ota layout active).");
    Serial.println("[ota] Flash partition table with dual OTA via USB to enable OTA writes.");
  }

  if (s_ota_prefs.begin("ota", false)) {
    const String pending = s_ota_prefs.getString("pending_ver", "");
    s_boot_updated = pending.length() > 0 && pending == FW_VERSION;
    if (pending.length() > 0 && !s_boot_updated) {
      Serial.printf("[ota] pending version did not boot: expected=%s running=%s\n",
                    pending.c_str(), FW_VERSION);
    }
  }
  ota_transport_begin(&s_engine, s_boot_updated);
}

void ota_loop() {
  ota_transport_loop();
  if (s_boot_updated && ota_transport_boot_report_published()) {
    s_ota_prefs.remove("pending_ver");
    s_boot_updated = false;
  }
  if (s_engine.is_reboot_required() && ota_transport_ready_to_reboot()) {
    if (!s_pending_saved) {
      s_pending_saved = s_ota_prefs.putString("pending_ver", s_engine.target_version()) > 0;
      if (!s_pending_saved) {
        Serial.println("[ota] failed to persist pending version; reboot withheld");
        return;
      }
    }
    Serial.println("[ota] update complete! Rebooting into new firmware...");
    delay(500);
    ESP.restart();
  }
}

const char* ota_fw_version() {
  return FW_VERSION;
}

const char* ota_fw_marker() {
  return FW_BUILD_MARKER;
}

bool ota_is_updating() {
  return s_engine.is_actuator_locked();
}

const char* ota_status_str() {
  return ota_state_str(s_engine.state());
}

const char* ota_error_str_current() {
  return ota_error_str(s_engine.last_error());
}

OtaEngine* ota_get_engine() {
  return &s_engine;
}
