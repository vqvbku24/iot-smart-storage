#include "ota_sha256.h"

#include <stdio.h>
#include <string.h>

namespace {

static inline uint32_t ror(uint32_t val, uint32_t shift) {
  return (val >> shift) | (val << (32 - shift));
}

static inline uint32_t ch(uint32_t x, uint32_t y, uint32_t z) {
  return (x & y) ^ (~x & z);
}

static inline uint32_t maj(uint32_t x, uint32_t y, uint32_t z) {
  return (x & y) ^ (x & z) ^ (y & z);
}

static inline uint32_t ep0(uint32_t x) {
  return ror(x, 2) ^ ror(x, 13) ^ ror(x, 22);
}

static inline uint32_t ep1(uint32_t x) {
  return ror(x, 6) ^ ror(x, 11) ^ ror(x, 25);
}

static inline uint32_t sig0(uint32_t x) {
  return ror(x, 7) ^ ror(x, 18) ^ (x >> 3);
}

static inline uint32_t sig1(uint32_t x) {
  return ror(x, 17) ^ ror(x, 19) ^ (x >> 10);
}

static const uint32_t kK[64] = {
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1,
    0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
    0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
    0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
    0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
    0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
    0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
    0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
    0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};

}  // namespace

OtaSha256::OtaSha256() {
  reset();
}

void OtaSha256::reset() {
  state_[0] = 0x6a09e667;
  state_[1] = 0xbb67ae85;
  state_[2] = 0x3c6ef372;
  state_[3] = 0xa54ff53a;
  state_[4] = 0x510e527f;
  state_[5] = 0x9b05688c;
  state_[6] = 0x1f83d9ab;
  state_[7] = 0x5be0cd19;
  count_ = 0;
  memset(buffer_, 0, sizeof(buffer_));
}

void OtaSha256::transform(const uint8_t block[64]) {
  uint32_t w[64];
  for (size_t i = 0; i < 16; ++i) {
    w[i] = ((uint32_t)block[i * 4] << 24) |
           ((uint32_t)block[i * 4 + 1] << 16) |
           ((uint32_t)block[i * 4 + 2] << 8) |
           ((uint32_t)block[i * 4 + 3]);
  }
  for (size_t i = 16; i < 64; ++i) {
    w[i] = sig1(w[i - 2]) + w[i - 7] + sig0(w[i - 15]) + w[i - 16];
  }

  uint32_t a = state_[0];
  uint32_t b = state_[1];
  uint32_t c = state_[2];
  uint32_t d = state_[3];
  uint32_t e = state_[4];
  uint32_t f = state_[5];
  uint32_t g = state_[6];
  uint32_t h = state_[7];

  for (size_t i = 0; i < 64; ++i) {
    uint32_t t1 = h + ep1(e) + ch(e, f, g) + kK[i] + w[i];
    uint32_t t2 = ep0(a) + maj(a, b, c);
    h = g;
    g = f;
    f = e;
    e = d + t1;
    d = c;
    c = b;
    b = a;
    a = t1 + t2;
  }

  state_[0] += a;
  state_[1] += b;
  state_[2] += c;
  state_[3] += d;
  state_[4] += e;
  state_[5] += f;
  state_[6] += g;
  state_[7] += h;
}

void OtaSha256::update(const uint8_t* data, size_t len) {
  if (!data || !len) return;
  size_t buffer_idx = (size_t)(count_ & 0x3f);
  count_ += len;

  size_t part_len = 64 - buffer_idx;
  size_t i = 0;

  if (len >= part_len) {
    memcpy(&buffer_[buffer_idx], data, part_len);
    transform(buffer_);
    for (i = part_len; i + 63 < len; i += 64) {
      transform(&data[i]);
    }
    buffer_idx = 0;
  }
  if (i < len) {
    memcpy(&buffer_[buffer_idx], &data[i], len - i);
  }
}

void OtaSha256::finalize(uint8_t hash[32]) {
  uint64_t total_bits = count_ * 8;
  size_t buffer_idx = (size_t)(count_ & 0x3f);
  buffer_[buffer_idx++] = 0x80;

  if (buffer_idx > 56) {
    memset(&buffer_[buffer_idx], 0, 64 - buffer_idx);
    transform(buffer_);
    buffer_idx = 0;
  }
  memset(&buffer_[buffer_idx], 0, 56 - buffer_idx);

  for (int i = 7; i >= 0; --i) {
    buffer_[56 + (7 - i)] = (uint8_t)((total_bits >> (i * 8)) & 0xff);
  }
  transform(buffer_);

  for (size_t i = 0; i < 8; ++i) {
    hash[i * 4] = (uint8_t)((state_[i] >> 24) & 0xff);
    hash[i * 4 + 1] = (uint8_t)((state_[i] >> 16) & 0xff);
    hash[i * 4 + 2] = (uint8_t)((state_[i] >> 8) & 0xff);
    hash[i * 4 + 3] = (uint8_t)(state_[i] & 0xff);
  }
}

void OtaSha256::get_hex(char hex_output[65]) {
  uint8_t hash[32];
  finalize(hash);
  for (size_t i = 0; i < 32; ++i) {
    snprintf(&hex_output[i * 2], 3, "%02x", hash[i]);
  }
  hex_output[64] = '\0';
}
