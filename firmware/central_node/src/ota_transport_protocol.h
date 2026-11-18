#pragma once

#include <stdint.h>
#include <string.h>

inline bool ota_parse_uint_segment(const char*& p, uint32_t& value) {
  if (!p || *p < '0' || *p > '9') return false;
  uint32_t out = 0;
  while (*p >= '0' && *p <= '9') {
    const uint32_t digit = (uint32_t)(*p - '0');
    if (out > (UINT32_MAX - digit) / 10U) return false;
    out = out * 10U + digit;
    ++p;
  }
  value = out;
  return true;
}

inline bool ota_parse_fw_chunk_topic(const char* topic, uint32_t& request_id,
                                     uint32_t& chunk_index) {
  constexpr char prefix[] = "v2/fw/response/";
  if (!topic || strncmp(topic, prefix, sizeof(prefix) - 1) != 0) return false;
  const char* p = topic + sizeof(prefix) - 1;
  if (!ota_parse_uint_segment(p, request_id) || strncmp(p, "/chunk/", 7) != 0) return false;
  p += 7;
  return ota_parse_uint_segment(p, chunk_index) && *p == '\0';
}

