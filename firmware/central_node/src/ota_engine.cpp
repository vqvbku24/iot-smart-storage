#include "ota_engine.h"
#include <string.h>
#include <stdio.h>

OtaEngine::OtaEngine(IOtaWriter* writer,
                     const char* expected_title,
                     const char* running_version,
                     const char* expected_chip)
    : writer_(writer),
      expected_title_(expected_title),
      running_version_(running_version),
      expected_chip_(expected_chip),
      safety_cb_(nullptr),
      state_(OtaState::IDLE),
      last_error_(OtaError::NONE),
      expected_chunk_index_(0),
      received_bytes_(0),
      last_chunk_ms_(0),
      request_id_(0),
      timeout_armed_(false),
      reboot_required_(false),
      safety_locked_(false),
      header_len_(0) {
  memset(&metadata_, 0, sizeof(metadata_));
  title_buf_[0] = '\0';
  target_version_buf_[0] = '\0';
  chip_buf_[0] = '\0';
  algo_buf_[0] = '\0';
  checksum_buf_[0] = '\0';
}

void OtaEngine::reset_to_idle() {
  state_ = OtaState::IDLE;
  last_error_ = OtaError::NONE;
  expected_chunk_index_ = 0;
  received_bytes_ = 0;
  last_chunk_ms_ = 0;
  request_id_ = 0;
  timeout_armed_ = false;
  reboot_required_ = false;
  safety_locked_ = false;
  header_len_ = 0;
  memset(&metadata_, 0, sizeof(metadata_));
}

bool OtaEngine::is_updating() const {
  return state_ == OtaState::DOWNLOADING ||
         state_ == OtaState::VERIFYING ||
         state_ == OtaState::UPDATING;
}

bool OtaEngine::handle_metadata(const OtaMetadata& meta) {
  if (state_ == OtaState::CHECK_METADATA || state_ == OtaState::DOWNLOADING ||
      state_ == OtaState::VERIFYING || state_ == OtaState::UPDATING ||
      state_ == OtaState::SUCCESS) {
    last_error_ = OtaError::SESSION_BUSY;
    return false;
  }
  uint32_t slot_sz = writer_ ? (uint32_t)writer_->slot_size() : 0;
  OtaPreflight pf = ota_preflight(meta, expected_title_, running_version_,
                                  expected_chip_, slot_sz, nullptr);

  if (pf == OTA_SAME_VERSION) {
    state_ = OtaState::IDLE;
    last_error_ = OtaError::SAME_VERSION;
    return false;
  }
  if (pf == OTA_OVERSIZE) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::OVERSIZE;
    return false;
  }
  if (pf == OTA_UNSUPPORTED_CHECKSUM) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::UNSUPPORTED_CHECKSUM;
    return false;
  }
  if (pf == OTA_WRONG_CHIP) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::WRONG_CHIP;
    return false;
  }
  if (pf != OTA_METADATA_OK) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::INVALID_METADATA;
    return false;
  }

  // Copy strings to internal buffers
  strncpy(title_buf_, meta.title, sizeof(title_buf_) - 1);
  title_buf_[sizeof(title_buf_) - 1] = '\0';

  strncpy(target_version_buf_, meta.version, sizeof(target_version_buf_) - 1);
  target_version_buf_[sizeof(target_version_buf_) - 1] = '\0';

  strncpy(chip_buf_, meta.chip, sizeof(chip_buf_) - 1);
  chip_buf_[sizeof(chip_buf_) - 1] = '\0';

  strncpy(algo_buf_, meta.checksum_algorithm, sizeof(algo_buf_) - 1);
  algo_buf_[sizeof(algo_buf_) - 1] = '\0';

  strncpy(checksum_buf_, meta.checksum, sizeof(checksum_buf_) - 1);
  checksum_buf_[sizeof(checksum_buf_) - 1] = '\0';

  metadata_.title = title_buf_;
  metadata_.version = target_version_buf_;
  metadata_.chip = chip_buf_;
  metadata_.size = meta.size;
  metadata_.checksum_algorithm = algo_buf_;
  metadata_.checksum = checksum_buf_;

  state_ = OtaState::CHECK_METADATA;
  last_error_ = OtaError::NONE;
  expected_chunk_index_ = 0;
  received_bytes_ = 0;
  reboot_required_ = false;

  return true;
}

bool OtaEngine::start_download(uint32_t request_id, uint32_t current_ms) {
  if (state_ != OtaState::CHECK_METADATA) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::COMMUNICATION_ERROR;
    return false;
  }

  if (!writer_) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::WRITER_BEGIN_FAILED;
    return false;
  }

  safety_locked_ = true;
  // Actuator safety protection: turn off pump and fan before writing
  if (safety_cb_) {
    safety_cb_();
  }

  if (!writer_->begin(metadata_.size)) {
    state_ = OtaState::FAILED;
    last_error_ = OtaError::WRITER_BEGIN_FAILED;
    return false;
  }

  sha256_.reset();
  state_ = OtaState::DOWNLOADING;
  last_error_ = OtaError::NONE;
  expected_chunk_index_ = 0;
  received_bytes_ = 0;
  request_id_ = request_id;
  last_chunk_ms_ = current_ms;
  timeout_armed_ = true;
  header_len_ = 0;

  return true;
}

bool OtaEngine::process_chunk(uint32_t request_id, uint32_t chunk_index,
                              const uint8_t* data, size_t len, uint32_t current_ms) {
  if (state_ != OtaState::DOWNLOADING) {
    abort_update(OtaError::COMMUNICATION_ERROR);
    return false;
  }

  if (request_id != request_id_) {
    abort_update(OtaError::REQUEST_ID_MISMATCH);
    return false;
  }

  if (chunk_index != expected_chunk_index_) {
    abort_update(OtaError::CHUNK_OUT_OF_ORDER);
    return false;
  }

  if (!data || len == 0) {
    abort_update(OtaError::COMMUNICATION_ERROR);
    return false;
  }

  if (received_bytes_ + len > metadata_.size) {
    abort_update(OtaError::OVERSIZE);
    return false;
  }

  size_t pos = 0;
  if (header_len_ < sizeof(header_buf_)) {
    const size_t needed = sizeof(header_buf_) - header_len_;
    const size_t take = len < needed ? len : needed;
    memcpy(header_buf_ + header_len_, data, take);
    header_len_ += take;
    pos += take;
    if (header_len_ == sizeof(header_buf_)) {
      const uint16_t chip_id = (uint16_t)header_buf_[12] |
                               ((uint16_t)header_buf_[13] << 8);
      if (header_buf_[0] != 0xE9 || chip_id != 0x0009) {
        abort_update(OtaError::INVALID_IMAGE_HEADER);
        return false;
      }
      sha256_.update(header_buf_, sizeof(header_buf_));
      if (!writer_->write(header_buf_, sizeof(header_buf_))) {
        abort_update(OtaError::CHUNK_WRITE_FAILED);
        return false;
      }
    }
  }
  if (pos < len) {
    sha256_.update(data + pos, len - pos);
    if (!writer_->write(data + pos, len - pos)) {
      abort_update(OtaError::CHUNK_WRITE_FAILED);
      return false;
    }
  }

  received_bytes_ += (uint32_t)len;
  expected_chunk_index_++;
  last_chunk_ms_ = current_ms;

  // If all bytes received, verify and finalize
  if (received_bytes_ == metadata_.size) {
    state_ = OtaState::VERIFYING;
    return verify_and_finalize();
  }

  return true;
}

bool OtaEngine::verify_and_finalize() {
  char computed_hex[65];
  sha256_.get_hex(computed_hex);

  // Compare case-insensitively with metadata checksum
  if (!ota_strcase_equal(computed_hex, metadata_.checksum)) {
    abort_update(OtaError::CHECKSUM_MISMATCH);
    return false;
  }

  state_ = OtaState::UPDATING;
  if (!writer_->end()) {
    abort_update(OtaError::CHUNK_WRITE_FAILED);
    return false;
  }

  state_ = OtaState::SUCCESS;
  last_error_ = OtaError::NONE;
  reboot_required_ = true;
  return true;
}

void OtaEngine::check_timeout(uint32_t current_ms, uint32_t timeout_ms) {
  if (state_ == OtaState::DOWNLOADING) {
    if (timeout_armed_ && (uint32_t)(current_ms - last_chunk_ms_) > timeout_ms) {
      abort_update(OtaError::TIMEOUT);
    }
  }
}

void OtaEngine::abort_update(OtaError reason) {
  if (writer_) {
    writer_->abort();
  }
  state_ = OtaState::FAILED;
  last_error_ = reason;
  reboot_required_ = false;
}

void OtaEngine::release_safety_lock_after_failure() {
  if (state_ == OtaState::FAILED) safety_locked_ = false;
}
