#pragma once

#include <stddef.h>
#include <stdint.h>

class OtaSha256 {
public:
  OtaSha256();
  void reset();
  void update(const uint8_t* data, size_t len);
  void finalize(uint8_t hash[32]);
  void get_hex(char hex_output[65]);

private:
  uint32_t state_[8];
  uint64_t count_;
  uint8_t buffer_[64];
  void transform(const uint8_t block[64]);
};
