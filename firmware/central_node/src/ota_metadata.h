#pragma once

#include <stdint.h>
#include <string.h>

// Transport-independent preflight. A transport adapter must also verify the
// exact package bytes, checksum algorithm, image target and inactive slot.
struct OtaMetadata {
  const char* title;
  const char* version;
  const char* chip;
  uint32_t size;
  const char* checksum_algorithm;
  const char* checksum;
};

enum OtaPreflight {
  OTA_METADATA_OK,
  OTA_METADATA_INVALID,
  OTA_SAME_VERSION,
  OTA_OVERSIZE,
  OTA_UNSUPPORTED_CHECKSUM
};

inline OtaPreflight ota_preflight(const OtaMetadata& m, const char* expected_title,
                                  const char* running_version, const char* expected_chip,
                                  uint32_t inactive_slot_size,
                                  const char* required_checksum_algorithm) {
  if (!m.title || !m.version || !m.chip || !m.checksum_algorithm ||
      !m.checksum || !*m.title || !*m.version || !*m.chip || !*m.checksum ||
      !expected_title || !running_version || !expected_chip ||
      !required_checksum_algorithm || !m.size ||
      strcmp(m.title, expected_title) || strcmp(m.chip, expected_chip))
    return OTA_METADATA_INVALID;
  if (strcmp(m.version, running_version) == 0) return OTA_SAME_VERSION;
  if (m.size > inactive_slot_size || !inactive_slot_size) return OTA_OVERSIZE;
  if (strcmp(m.checksum_algorithm, required_checksum_algorithm))
    return OTA_UNSUPPORTED_CHECKSUM;
  return OTA_METADATA_OK;
}
