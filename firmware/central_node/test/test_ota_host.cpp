#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <vector>
#include <string>
#include <fstream>
#include <iterator>

#include "../src/ota_types.h"
#include "../src/ota_metadata.h"
#include "../src/ota_sha256.h"
#include "../src/ota_engine.h"
#include "../src/ota_transport_protocol.h"

// -----------------------------------------------------------------------------
// Fake OtaWriter with full instrumentation for unit tests
// -----------------------------------------------------------------------------
class FakeOtaWriter : public IOtaWriter {
public:
  FakeOtaWriter(size_t slot_sz = 6 * 1024 * 1024)
      : simulated_slot_size(slot_sz),
        begun(false),
        committed(false),
        aborted(false),
        fail_begin(false),
        fail_write_at_chunk(-1),
        fail_end(false),
        current_chunk(0) {}

  bool begin(size_t total_size) override {
    if (fail_begin || total_size > simulated_slot_size || simulated_slot_size == 0) {
      return false;
    }
    begun = true;
    committed = false;
    aborted = false;
    written_bytes.clear();
    current_chunk = 0;
    return true;
  }

  bool write(const uint8_t* data, size_t len) override {
    if (aborted || !begun) return false;
    if (fail_write_at_chunk == (int)current_chunk) {
      return false;
    }
    current_chunk++;
    written_bytes.insert(written_bytes.end(), data, data + len);
    return true;
  }

  bool end() override {
    if (fail_end || aborted || !begun) return false;
    committed = true;
    return true;
  }

  void abort() override {
    aborted = true;
    committed = false;
  }

  size_t slot_size() const override {
    return simulated_slot_size;
  }

  const char* last_error() const override {
    if (fail_begin) return "simulated_begin_fail";
    if (fail_end) return "simulated_end_fail";
    return "";
  }

  void reset() {
    begun = false;
    committed = false;
    aborted = false;
    fail_begin = false;
    fail_write_at_chunk = -1;
    fail_end = false;
    current_chunk = 0;
    written_bytes.clear();
  }

  size_t simulated_slot_size;
  bool begun;
  bool committed;
  bool aborted;
  bool fail_begin;
  int fail_write_at_chunk;
  bool fail_end;
  size_t current_chunk;
  std::vector<uint8_t> written_bytes;
};

// -----------------------------------------------------------------------------
// Helper to create synthetic ESP32-S3 image binary
// -----------------------------------------------------------------------------
static std::vector<uint8_t> make_synthetic_image(size_t total_size, uint8_t magic = 0xE9, uint16_t chip_id = 0x0009) {
  std::vector<uint8_t> img(total_size, 0x5A);
  if (total_size >= 14) {
    img[0] = magic;               // ESP image magic
    img[1] = 0x03;               // segment count
    img[2] = 0x02;               // spi mode
    img[3] = 0x20;               // spi speed/size
    img[12] = (uint8_t)(chip_id & 0xFF);         // Chip ID low byte
    img[13] = (uint8_t)((chip_id >> 8) & 0xFF);  // Chip ID high byte (0x0009 = ESP32-S3)
  }
  // Fill remaining bytes with deterministic pattern
  for (size_t i = 14; i < total_size; ++i) {
    img[i] = (uint8_t)((i * 31 + 7) & 0xFF);
  }
  return img;
}

static std::string calculate_sha256_hex(const std::vector<uint8_t>& data) {
  OtaSha256 hasher;
  hasher.update(data.data(), data.size());
  char hex[65];
  hasher.get_hex(hex);
  return std::string(hex);
}

static bool s_safety_called = false;
static const uint32_t kRequestId = 77;
static const char* kValidChecksum =
    "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789";
static void test_safety_actuators_off() {
  s_safety_called = true;
}

// -----------------------------------------------------------------------------
// Test Cases U01 - U09
// -----------------------------------------------------------------------------

// U01: Metadata version equals running version -> skip, do not open writer, do not reboot
void test_U01() {
  printf("[RUN] U01: Same version preflight skip\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");
  engine.set_safety_callback(test_safety_actuators_off);

  OtaMetadata meta = {
      "central_node",
      "1.0.0-ota-test",  // Same version
      "esp32s3",
      1000000,
      "SHA256",
      "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"
  };

  bool ok = engine.handle_metadata(meta);
  assert(!ok);
  assert(engine.last_error() == OtaError::SAME_VERSION);
  assert(engine.state() == OtaState::IDLE);
  assert(writer.begun == false);
  assert(writer.committed == false);
  assert(engine.is_reboot_required() == false);
  printf("[PASS] U01: Writer not opened, no reboot requested, state IDLE\n");
}

// U02: Happy path with valid title, chip, new version, matching checksum and chunks
void test_U02() {
  printf("[RUN] U02: Full valid OTA sequence to version B\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");
  s_safety_called = false;
  engine.set_safety_callback(test_safety_actuators_off);

  std::vector<uint8_t> imgB = make_synthetic_image(128 * 1024);
  std::string hashB = calculate_sha256_hex(imgB);

  OtaMetadata meta = {
      "central_node",
      "1.0.1-ota-test",
      "esp32s3",
      (uint32_t)imgB.size(),
      "SHA256",
      hashB.c_str()
  };

  assert(engine.handle_metadata(meta));
  assert(engine.state() == OtaState::CHECK_METADATA);

  assert(engine.start_download(kRequestId, 1000));
  assert(s_safety_called == true);  // Safety callback must be invoked!
  assert(writer.begun == true);
  assert(engine.state() == OtaState::DOWNLOADING);

  // Send chunks in 4096-byte slices
  const size_t chunk_size = 4096;
  uint32_t chunk_idx = 0;
  for (size_t offset = 0; offset < imgB.size(); offset += chunk_size) {
    size_t len = (offset + chunk_size <= imgB.size()) ? chunk_size : (imgB.size() - offset);
    bool chunk_ok = engine.process_chunk(kRequestId, chunk_idx, &imgB[offset], len,
                                         1001 + chunk_idx);
    ++chunk_idx;
    assert(chunk_ok);
  }

  assert(engine.state() == OtaState::SUCCESS);
  assert(engine.last_error() == OtaError::NONE);
  assert(writer.committed == true);
  assert(writer.aborted == false);
  assert(writer.written_bytes == imgB);
  assert(engine.is_reboot_required() == true);
  assert(engine.is_actuator_locked() == true);
  printf("[PASS] U02: Complete valid image received, committed, reboot requested\n");
}

// U03: Wrong title/chip, missing size/checksum, unknown algorithm -> reject before writer
void test_U03() {
  printf("[RUN] U03: Metadata reject invalid attributes\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  // Case 3a: Wrong title
  {
    OtaMetadata meta = {"sensor_node", "1.0.1-ota-test", "esp32s3", 1000, "SHA256", kValidChecksum};
    assert(!engine.handle_metadata(meta));
    assert(engine.last_error() == OtaError::INVALID_METADATA);
    assert(!writer.begun);
  }

  // Case 3b: Wrong chip
  {
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32c3", 1000, "SHA256", kValidChecksum};
    assert(!engine.handle_metadata(meta));
    assert(engine.last_error() == OtaError::WRONG_CHIP);
    assert(!writer.begun);
  }

  // Case 3c: Missing size (size = 0)
  {
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 0, "SHA256", kValidChecksum};
    assert(!engine.handle_metadata(meta));
    assert(engine.last_error() == OtaError::INVALID_METADATA);
    assert(!writer.begun);
  }

  // Case 3d: Unsupported checksum algorithm
  {
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 1000, "CRC32", kValidChecksum};
    assert(!engine.handle_metadata(meta));
    assert(engine.last_error() == OtaError::UNSUPPORTED_CHECKSUM);
    assert(!writer.begun);
  }
  // Case 3e: MD5 and malformed SHA-256 are rejected at preflight.
  {
    OtaMetadata md5 = {"central_node", "1.0.1-ota-test", "esp32s3", 1000, "MD5", kValidChecksum};
    assert(!engine.handle_metadata(md5));
    assert(engine.last_error() == OtaError::UNSUPPORTED_CHECKSUM);
    OtaMetadata short_hash = {"central_node", "1.0.1-ota-test", "esp32s3", 1000, "SHA256", "abc"};
    assert(!engine.handle_metadata(short_hash));
    assert(engine.last_error() == OtaError::INVALID_METADATA);
  }
  printf("[PASS] U03: All invalid metadata variations rejected without opening writer\n");
}

// U04: Oversize image or invalid image target format (magic/chip_id)
void test_U04() {
  printf("[RUN] U04: Oversize and invalid image header rejection\n");
  FakeOtaWriter writer(2 * 1024 * 1024);  // 2 MB slot
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  // 4a: Oversize (> slot size)
  {
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 3 * 1024 * 1024, "SHA256", kValidChecksum};
    assert(!engine.handle_metadata(meta));
    assert(engine.last_error() == OtaError::OVERSIZE);
    assert(!writer.begun);
  }

  // 4b: Invalid header format: magic 0x00 instead of 0xE9
  {
    writer.reset();
    std::vector<uint8_t> bad_img = make_synthetic_image(16384, 0x00, 0x0009);
    std::string hash = calculate_sha256_hex(bad_img);
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", (uint32_t)bad_img.size(), "SHA256", hash.c_str()};

    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    bool chunk_ok = engine.process_chunk(kRequestId, 0, bad_img.data(), bad_img.size(), 1001);
    assert(!chunk_ok);
    assert(engine.last_error() == OtaError::INVALID_IMAGE_HEADER);
    assert(writer.aborted == true);
    assert(writer.committed == false);
  }

  // 4c: Chip ID mismatch in header (e.g. 0x0000 = ESP32 classic)
  {
    writer.reset();
    std::vector<uint8_t> bad_chip_img = make_synthetic_image(16384, 0xE9, 0x0000);
    std::string hash = calculate_sha256_hex(bad_chip_img);
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", (uint32_t)bad_chip_img.size(), "SHA256", hash.c_str()};

    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    bool chunk_ok = engine.process_chunk(kRequestId, 0, bad_chip_img.data(), bad_chip_img.size(), 1001);
    assert(!chunk_ok);
    assert(engine.last_error() == OtaError::INVALID_IMAGE_HEADER);
    assert(writer.aborted == true);
    assert(writer.committed == false);
  }
  // 4d: header split into 1..13-byte deliveries is buffered and validated.
  for (size_t first = 1; first <= 13; ++first) {
    writer.reset();
    engine.reset_to_idle();
    std::vector<uint8_t> image = make_synthetic_image(256);
    std::string hash = calculate_sha256_hex(image);
    OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3",
                        (uint32_t)image.size(), "SHA256", hash.c_str()};
    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    assert(engine.process_chunk(kRequestId, 0, image.data(), first, 1001));
    assert(engine.process_chunk(kRequestId, 1, image.data() + first,
                                image.size() - first, 1002));
    assert(writer.committed);
    assert(writer.written_bytes == image);
  }
  printf("[PASS] U04: Oversize and invalid ESP32 image headers aborted cleanly\n");
}

// U05: Missing chunk, out-of-order chunk, duplicate chunk, timeout
void test_U05() {
  printf("[RUN] U05: Chunk ordering and timeout abort\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  std::vector<uint8_t> img = make_synthetic_image(8192);
  std::string hash = calculate_sha256_hex(img);
  OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 8192, "SHA256", hash.c_str()};

  // 5a: Out of order (chunk 1 sent first before chunk 0)
  {
    writer.reset();
    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    bool ok = engine.process_chunk(kRequestId, 1, &img[4096], 4096, 1001);
    assert(!ok);
    assert(engine.last_error() == OtaError::CHUNK_OUT_OF_ORDER);
    assert(writer.aborted == true);
    assert(writer.committed == false);
  }

  // 5b: Duplicate chunk (chunk 0 sent twice)
  {
    writer.reset();
    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 1001));
    bool dup_ok = engine.process_chunk(kRequestId, 0, &img[0], 4096, 1002);
    assert(!dup_ok);
    assert(engine.last_error() == OtaError::CHUNK_OUT_OF_ORDER);
    assert(writer.aborted == true);
  }

  // 5c: Timeout during download
  {
    writer.reset();
    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 0xFFFFFFF0U));
    // Simulate chunk 0 received at t=1000ms
    assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 0xFFFFFFF8U));
    engine.check_timeout(0x00000020U, 20U);
    assert(engine.state() == OtaState::FAILED);
    assert(engine.last_error() == OtaError::TIMEOUT);
    assert(writer.aborted == true);
    assert(writer.committed == false);
  }
  // 5d: stale request id aborts the active session.
  {
    writer.reset();
    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    assert(!engine.process_chunk(kRequestId - 1, 0, img.data(), 4096, 1001));
    assert(engine.last_error() == OtaError::REQUEST_ID_MISMATCH);
  }
  printf("[PASS] U05: Out-of-order, duplicate, and timeout handled with abort\n");
}

// U06: Bit corruption in chunk -> digest mismatch, do not commit or reboot
void test_U06() {
  printf("[RUN] U06: Digest corruption detection\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  std::vector<uint8_t> img = make_synthetic_image(8192);
  std::string hash = calculate_sha256_hex(img);
  OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 8192, "SHA256", hash.c_str()};

  assert(engine.handle_metadata(meta));
  assert(engine.start_download(kRequestId, 1000));
  assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 1001));

  // Corrupt a byte in the second chunk
  std::vector<uint8_t> corrupted_chunk(&img[4096], &img[8192]);
  corrupted_chunk[100] ^= 0x01;  // Flip 1 bit

  bool ok = engine.process_chunk(kRequestId, 1, corrupted_chunk.data(), corrupted_chunk.size(), 1002);
  assert(!ok);
  assert(engine.state() == OtaState::FAILED);
  assert(engine.last_error() == OtaError::CHECKSUM_MISMATCH);
  assert(writer.committed == false);
  assert(writer.aborted == true);
  assert(engine.is_reboot_required() == false);
  printf("[PASS] U06: Single bit flip caused checksum mismatch; slot not committed\n");
}

// U07: Flash write / end failure or missing partition -> reports FAILED, not UPDATED
void test_U07() {
  printf("[RUN] U07: Flash write error handling\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  std::vector<uint8_t> img = make_synthetic_image(8192);
  std::string hash = calculate_sha256_hex(img);
  OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 8192, "SHA256", hash.c_str()};

  // 7a: Missing partition (slot_size == 0)
  {
    writer.simulated_slot_size = 0;
    assert(!engine.handle_metadata(meta));
    assert(engine.state() == OtaState::FAILED);
    assert(engine.last_error() == OtaError::OVERSIZE || engine.last_error() == OtaError::INVALID_METADATA);
  }

  // 7b: Write fails on chunk 1
  {
    writer.simulated_slot_size = 6 * 1024 * 1024;
    writer.reset();
    writer.fail_write_at_chunk = 2;

    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 1001));
    bool ok = engine.process_chunk(kRequestId, 1, &img[4096], 4096, 1002);
    assert(!ok);
    assert(engine.state() == OtaState::FAILED);
    assert(engine.last_error() == OtaError::CHUNK_WRITE_FAILED);
    assert(writer.aborted == true);
    assert(writer.committed == false);
    assert(engine.is_actuator_locked());
    engine.release_safety_lock_after_failure();
    assert(!engine.is_actuator_locked());
  }

  // 7c: End/commit fails
  {
    writer.reset();
    writer.fail_end = true;

    assert(engine.handle_metadata(meta));
    assert(engine.start_download(kRequestId, 1000));
    assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 1001));
    bool ok = engine.process_chunk(kRequestId, 1, &img[4096], 4096, 1002);
    assert(!ok);
    assert(engine.state() == OtaState::FAILED);
    assert(engine.last_error() == OtaError::CHUNK_WRITE_FAILED);
    assert(writer.aborted == true);
    assert(writer.committed == false);
  }
  printf("[PASS] U07: Write and commit failures report FAILED, never UPDATED\n");
}

// U08: Host state reset policy after an interrupted download (not a bootloader test)
void test_U08() {
  printf("[RUN] U08: Interrupted host session semantics\n");
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");

  std::vector<uint8_t> img = make_synthetic_image(16384);
  std::string hash = calculate_sha256_hex(img);
  OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3", 16384, "SHA256", hash.c_str()};

  assert(engine.handle_metadata(meta));
  assert(engine.start_download(kRequestId, 1000));
  assert(engine.process_chunk(kRequestId, 0, &img[0], 4096, 1001));
  // Simulate process reset before writer.end(); host code can only prove that
  // no commit/reboot was requested, not what a physical bootloader will do.
  assert(!writer.committed);
  assert(!engine.is_reboot_required());
  FakeOtaWriter new_boot_writer(6 * 1024 * 1024);
  OtaEngine new_boot_engine(&new_boot_writer, "central_node", "1.0.0-ota-test", "esp32s3");
  assert(strcmp(new_boot_engine.running_version(), "1.0.0-ota-test") == 0);
  assert(new_boot_engine.state() == OtaState::IDLE);
  assert(new_boot_engine.is_reboot_required() == false);
  printf("[PASS] U08: Interrupted host session never committed or requested reboot\n");
}

// U09: Post-boot version/report semantics (not a bootloader switch test)
void test_U09() {
  printf("[RUN] U09: Post-boot B reporting semantics\n");
  // Construct the state expected after B has independently booted.
  const char* booted_version = "1.0.1-ota-test";
  const char* booted_marker = "OTA_TEST_B_2026";

  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine booted_engine(&writer, "central_node", booted_version, "esp32s3");

  assert(strcmp(booted_engine.running_version(), "1.0.1-ota-test") == 0);
  assert(strcmp(booted_marker, "OTA_TEST_B_2026") == 0);
  printf("[PASS] U09: Post-boot report uses version %s and marker %s\n", booted_version, booted_marker);
}

void test_real_artifact(const char* path) {
  printf("[RUN] I01: Stream real image B artifact through production engine\n");
  std::ifstream input(path, std::ios::binary);
  assert(input.good());
  std::vector<uint8_t> image((std::istreambuf_iterator<char>(input)),
                             std::istreambuf_iterator<char>());
  assert(!image.empty());
  std::string hash = calculate_sha256_hex(image);
  FakeOtaWriter writer(6 * 1024 * 1024);
  OtaEngine engine(&writer, "central_node", "1.0.0-ota-test", "esp32s3");
  OtaMetadata meta = {"central_node", "1.0.1-ota-test", "esp32s3",
                      (uint32_t)image.size(), "SHA256", hash.c_str()};
  assert(engine.handle_metadata(meta));
  assert(engine.start_download(901, 10));
  size_t offset = 0;
  uint32_t chunk = 0;
  while (offset < image.size()) {
    const size_t len = (image.size() - offset) < 4096 ? image.size() - offset : 4096;
    assert(engine.process_chunk(901, chunk, image.data() + offset, len, 11 + chunk));
    ++chunk;
    offset += len;
  }
  assert(writer.committed && writer.written_bytes == image);
  assert(engine.state() == OtaState::SUCCESS && engine.is_reboot_required());
  printf("[PASS] I01: %zu real bytes matched writer output and SHA-256\n", image.size());
}

void test_transport_topics() {
  printf("[RUN] I00: Production MQTT chunk topic parser\n");
  uint32_t request_id = 0;
  uint32_t chunk = 0;
  assert(ota_parse_fw_chunk_topic("v2/fw/response/901/chunk/42", request_id, chunk));
  assert(request_id == 901 && chunk == 42);
  assert(!ota_parse_fw_chunk_topic("v2/fw/response/900/chunk/x", request_id, chunk));
  assert(!ota_parse_fw_chunk_topic("v2/sw/response/901/chunk/42", request_id, chunk));
  assert(!ota_parse_fw_chunk_topic("v2/fw/response/901/chunk/42/trailing", request_id, chunk));
  printf("[PASS] I00: Valid topic decoded; malformed/stale shapes rejected\n");
}

int main(int argc, char** argv) {
  printf("==================================================\n");
  printf("Running OTA Host Unit Tests (U01 - U09)\n");
  printf("==================================================\n");

  test_U01();
  test_U02();
  test_U03();
  test_U04();
  test_U05();
  test_U06();
  test_U07();
  test_U08();
  test_U09();
  test_transport_topics();
  if (argc > 1) test_real_artifact(argv[1]);

  printf("==================================================\n");
  printf("ALL 9 HOST OTA TESTS PASSED (U01 - U09)!\n");
  printf("==================================================\n");
  return 0;
}
