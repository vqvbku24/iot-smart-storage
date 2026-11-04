#include "ota_service.h"

#include <Arduino.h>

#include "config.h"

// ---------------------------------------------------------------------------
// T14 - OTA flow to implement (see CoreIOT OTA sample):
//
// 1. Connect to CoreIOT using COREIOT_HOST/COREIOT_PORT and the token of the
//    `gh-yolo-central` device (COREIOT_TOKEN_YOLO). This is a SEPARATE path
//    from the gateway: the YoloUNO talks to CoreIOT directly only for OTA.
// 2. Subscribe to the shared-attributes topic and wait for:
//      fw_title, fw_version, fw_size, fw_checksum
//    (exact key names must match the CoreIOT sample - VERIFY).
// 3. When fw_version differs from FW_VERSION:
//      - allocate an OTA partition with Update.begin(fw_size) and
//        Update.setMD5(fw_checksum) (or the checksum API used by the sample;
//        VERIFY whether it is MD5/SHA-256);
//      - download the firmware package (HTTP/MQTT chunked, per sample) and
//        write it with Update.write();
//      - call Update.end(true), verify, then ESP.restart().
// 4. After boot, publish the new fw_version back as a client attribute so the
//    dashboard shows the update succeeded.
//
// TODO(A) VERIFY: follow the CoreIOT OTA sample for the exact library,
//   partition table (two app partitions) and attribute/topic names.
// TODO(C): prepare the firmware package + assignment on the CoreIOT side.
// ---------------------------------------------------------------------------

void ota_begin() {
  Serial.printf("[ota] stub ready, fw_version=%s\n", FW_VERSION);
  Serial.println("[ota] TODO(A): connect to CoreIOT and subscribe to OTA attributes");
}

void ota_loop() {
  // TODO(A): poll the OTA client / handle download progress here.
}

const char* ota_fw_version() {
  return FW_VERSION;
}
