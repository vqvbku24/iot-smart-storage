#pragma once

#include <stddef.h>
#include <stdint.h>

enum class OtaState {
  IDLE,
  CHECK_METADATA,
  DOWNLOADING,
  VERIFYING,
  UPDATING,
  SUCCESS,
  FAILED
};

enum class OtaError {
  NONE,
  SAME_VERSION,
  INVALID_METADATA,
  OVERSIZE,
  UNSUPPORTED_CHECKSUM,
  WRONG_CHIP,
  INVALID_IMAGE_HEADER,
  WRITER_BEGIN_FAILED,
  CHUNK_OUT_OF_ORDER,
  CHUNK_WRITE_FAILED,
  CHECKSUM_MISMATCH,
  TIMEOUT,
  REQUEST_ID_MISMATCH,
  SESSION_BUSY,
  COMMUNICATION_ERROR
};

inline const char* ota_state_str(OtaState s) {
  switch (s) {
    case OtaState::IDLE: return "IDLE";
    case OtaState::CHECK_METADATA: return "CHECK_METADATA";
    case OtaState::DOWNLOADING: return "DOWNLOADING";
    case OtaState::VERIFYING: return "VERIFYING";
    case OtaState::UPDATING: return "UPDATING";
    case OtaState::SUCCESS: return "SUCCESS";
    case OtaState::FAILED: return "FAILED";
    default: return "UNKNOWN";
  }
}

inline const char* ota_error_str(OtaError e) {
  switch (e) {
    case OtaError::NONE: return "NONE";
    case OtaError::SAME_VERSION: return "SAME_VERSION";
    case OtaError::INVALID_METADATA: return "INVALID_METADATA";
    case OtaError::OVERSIZE: return "OVERSIZE";
    case OtaError::UNSUPPORTED_CHECKSUM: return "UNSUPPORTED_CHECKSUM";
    case OtaError::WRONG_CHIP: return "WRONG_CHIP";
    case OtaError::INVALID_IMAGE_HEADER: return "INVALID_IMAGE_HEADER";
    case OtaError::WRITER_BEGIN_FAILED: return "WRITER_BEGIN_FAILED";
    case OtaError::CHUNK_OUT_OF_ORDER: return "CHUNK_OUT_OF_ORDER";
    case OtaError::CHUNK_WRITE_FAILED: return "CHUNK_WRITE_FAILED";
    case OtaError::CHECKSUM_MISMATCH: return "CHECKSUM_MISMATCH";
    case OtaError::TIMEOUT: return "TIMEOUT";
    case OtaError::REQUEST_ID_MISMATCH: return "REQUEST_ID_MISMATCH";
    case OtaError::SESSION_BUSY: return "SESSION_BUSY";
    case OtaError::COMMUNICATION_ERROR: return "COMMUNICATION_ERROR";
    default: return "UNKNOWN";
  }
}

class IOtaWriter {
public:
  virtual ~IOtaWriter() = default;
  virtual bool begin(size_t total_size) = 0;
  virtual bool write(const uint8_t* data, size_t len) = 0;
  virtual bool end() = 0;
  virtual void abort() = 0;
  virtual size_t slot_size() const = 0;
  virtual const char* last_error() const = 0;
};
