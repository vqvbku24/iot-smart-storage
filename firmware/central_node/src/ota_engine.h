#pragma once

#include <stdint.h>
#include <stddef.h>
#include "ota_metadata.h"
#include "ota_types.h"
#include "ota_sha256.h"

class OtaEngine {
public:
  typedef void (*SafetyCallback)();

  OtaEngine(IOtaWriter* writer,
            const char* expected_title,
            const char* running_version,
            const char* expected_chip);

  void set_safety_callback(SafetyCallback cb) { safety_cb_ = cb; }

  // Metadata processing
  bool handle_metadata(const OtaMetadata& meta);

  // Chunk processing
  bool start_download(uint32_t request_id, uint32_t current_ms);
  bool process_chunk(uint32_t request_id, uint32_t chunk_index,
                     const uint8_t* data, size_t len, uint32_t current_ms);
  void check_timeout(uint32_t current_ms, uint32_t timeout_ms);
  void abort_update(OtaError reason);

  // Status accessors
  OtaState state() const { return state_; }
  OtaError last_error() const { return last_error_; }
  bool is_updating() const;
  bool is_actuator_locked() const { return safety_locked_; }
  void release_safety_lock_after_failure();
  bool is_reboot_required() const { return reboot_required_; }
  uint32_t received_bytes() const { return received_bytes_; }
  uint32_t total_bytes() const { return metadata_.size; }
  const char* target_version() const { return target_version_buf_; }
  const char* running_version() const { return running_version_; }

  void reset_to_idle();

private:
  bool verify_and_finalize();

  IOtaWriter* writer_;
  const char* expected_title_;
  const char* running_version_;
  const char* expected_chip_;
  SafetyCallback safety_cb_;

  OtaState state_;
  OtaError last_error_;
  OtaMetadata metadata_;
  char title_buf_[64];
  char target_version_buf_[64];
  char chip_buf_[32];
  char algo_buf_[32];
  char checksum_buf_[128];

  uint32_t expected_chunk_index_;
  uint32_t received_bytes_;
  uint32_t last_chunk_ms_;
  uint32_t request_id_;
  bool timeout_armed_;
  bool reboot_required_;
  bool safety_locked_;
  uint8_t header_buf_[14];
  size_t header_len_;

  OtaSha256 sha256_;
};
