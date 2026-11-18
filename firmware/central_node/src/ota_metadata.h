#pragma once

#include <stdint.h>
#include <string.h>
#include <ctype.h>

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
  OTA_UNSUPPORTED_CHECKSUM,
  OTA_WRONG_CHIP
};

static inline bool ota_strcase_equal(const char* s1, const char* s2) {
  if (!s1 || !s2) return false;
  while (*s1 && *s2) {
    if (tolower((unsigned char)*s1) != tolower((unsigned char)*s2)) return false;
    s1++;
    s2++;
  }
  return *s1 == *s2;
}

static inline bool ota_is_supported_checksum(const char* algo) {
  if (!algo || !*algo) return false;
  return ota_strcase_equal(algo, "sha256") ||
         ota_strcase_equal(algo, "sha-256");
}

static inline bool ota_is_sha256_hex(const char* checksum) {
  if (!checksum || strlen(checksum) != 64) return false;
  for (size_t i = 0; i < 64; ++i) {
    if (!isxdigit((unsigned char)checksum[i])) return false;
  }
  return true;
}

static inline bool ota_is_matching_chip(const char* chip, const char* expected_chip) {
  if (!chip || !expected_chip) return false;
  if (ota_strcase_equal(chip, expected_chip)) return true;
  // Normalize esp32-s3 and esp32s3
  if ((ota_strcase_equal(chip, "esp32s3") || ota_strcase_equal(chip, "esp32-s3")) &&
      (ota_strcase_equal(expected_chip, "esp32s3") || ota_strcase_equal(expected_chip, "esp32-s3"))) {
    return true;
  }
  return false;
}

inline OtaPreflight ota_preflight(const OtaMetadata& m, const char* expected_title,
                                  const char* running_version, const char* expected_chip,
                                  uint32_t inactive_slot_size,
                                  const char* required_checksum_algorithm) {
  if (!m.title || !m.version || !m.chip || !m.checksum_algorithm ||
      !m.checksum || !*m.title || !*m.version || !*m.chip || !*m.checksum ||
      !expected_title || !running_version || !expected_chip ||
      !m.size || !ota_is_sha256_hex(m.checksum)) {
    return OTA_METADATA_INVALID;
  }

  // Title must match expected
  if (!ota_strcase_equal(m.title, expected_title)) {
    return OTA_METADATA_INVALID;
  }

  // Chip must match target
  if (!ota_is_matching_chip(m.chip, expected_chip)) {
    return OTA_WRONG_CHIP;
  }

  // Version must differ from running version
  if (strcmp(m.version, running_version) == 0) {
    return OTA_SAME_VERSION;
  }

  // Checksum algorithm must be supported
  if (!ota_is_supported_checksum(m.checksum_algorithm)) {
    return OTA_UNSUPPORTED_CHECKSUM;
  }
  if (required_checksum_algorithm && *required_checksum_algorithm) {
    if (!ota_strcase_equal(m.checksum_algorithm, required_checksum_algorithm)) {
      return OTA_UNSUPPORTED_CHECKSUM;
    }
  }

  // Size must fit within inactive slot
  if (!inactive_slot_size || m.size > inactive_slot_size) {
    return OTA_OVERSIZE;
  }

  return OTA_METADATA_OK;
}
