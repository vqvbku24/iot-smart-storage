#include "ota_service.h"

#include <Arduino.h>

#include "config.h"
#include "ota_metadata.h"

// No CoreIOT adapter is configured: exact sample, package metadata and
// partition layout have not been verified on the target YoloUNO revision.
// Keep the service visibly disabled; never report download/update success.
namespace {
enum class OtaState { Disabled, Idle, CheckMetadata, Failed };
OtaState state = OtaState::Disabled;
}

void ota_begin() {
  state = OtaState::Disabled;
  Serial.printf("[ota] disabled pending verified CoreIOT sample/board, running fw_version=%s\n",
                FW_VERSION);
}

void ota_loop() {
  // A future verified adapter may enqueue metadata and move Idle ->
  // CheckMetadata. No network or flash write occurs in this build.
  if (state == OtaState::CheckMetadata) state = OtaState::Failed;
}

const char* ota_fw_version() { return FW_VERSION; }
