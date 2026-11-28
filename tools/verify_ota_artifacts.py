#!/usr/bin/env python3
"""Verification and dry-run script for Central Node OTA artifacts A and B.

Implements verification requirements in OTA_CODE_TEST_PLAN.md Section 3:
- Artifacts A and B exist, size < 6 MB OTA slot
- SHA-256 differs between A and B
- ESP32-S3 image header (magic 0xE9, chip ID 0x0009)
- String markers verified in respective binaries
- Partition table decoded and verified (otadata, ota_0, ota_1)
- Simulated OTA dry-run delivering image B in chunks
"""

import hashlib
import os
import struct
import sys

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "..", "build_artifacts")
BIN_A = os.path.join(ARTIFACTS_DIR, "central_node_v1.0.0_A.bin")
BIN_B = os.path.join(ARTIFACTS_DIR, "central_node_v1.0.1_B.bin")
PART_BIN = os.path.join(ARTIFACTS_DIR, "partitions_dual_ota_16mb.bin")

SLOT_MAX_SIZE = 6 * 1024 * 1024  # 6 MB


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def inspect_esp_image(path: str) -> dict:
    with open(path, "rb") as f:
        header = f.read(24)
        data = header + f.read()

    magic = header[0]
    segments = header[1]
    chip_id = struct.unpack("<H", header[12:14])[0]
    size = len(data)

    return {
        "size": size,
        "magic": magic,
        "segments": segments,
        "chip_id": chip_id,
        "chip_name": "ESP32-S3" if chip_id == 0x0009 else f"Unknown (0x{chip_id:04x})",
        "data": data,
    }


def parse_partition_table(path: str) -> list[dict]:
    with open(path, "rb") as f:
        data = f.read()

    partitions = []
    for i in range(0, len(data), 32):
        chunk = data[i : i + 32]
        if len(chunk) < 32 or chunk[:2] != b"\xaa\x50":
            continue
        ptype, subtype = chunk[2], chunk[3]
        offset, size = struct.unpack("<II", chunk[4:12])
        name = chunk[12:28].split(b"\x00")[0].decode("ascii", errors="ignore")
        flags = struct.unpack("<I", chunk[28:32])[0]
        partitions.append({
            "name": name,
            "type": f"0x{ptype:02x}",
            "subtype": f"0x{subtype:02x}",
            "offset": f"0x{offset:08x}",
            "offset_int": offset,
            "size": f"0x{size:08x}",
            "size_kb": size / 1024.0,
            "flags": f"0x{flags:08x}",
        })
    return partitions


def verify_artifacts() -> bool:
    print("=" * 60)
    print("AUDIT & VERIFICATION OF OTA ARTIFACTS A & B")
    print("=" * 60)

    # 1. Check existence
    for p in [BIN_A, BIN_B, PART_BIN]:
        if not os.path.exists(p):
            print(f"[FAIL] Missing artifact: {p}")
            return False

    hash_a = sha256_file(BIN_A)
    hash_b = sha256_file(BIN_B)
    info_a = inspect_esp_image(BIN_A)
    info_b = inspect_esp_image(BIN_B)

    print(f"Artifact A: {os.path.basename(BIN_A)}")
    print(f"  Size   : {info_a['size']} bytes ({info_a['size']/1024:.1f} KB)")
    print(f"  SHA-256: {hash_a}")
    print(f"  Chip   : {info_a['chip_name']} (Magic: 0x{info_a['magic']:02x})")

    print(f"\nArtifact B: {os.path.basename(BIN_B)}")
    print(f"  Size   : {info_b['size']} bytes ({info_b['size']/1024:.1f} KB)")
    print(f"  SHA-256: {hash_b}")
    print(f"  Chip   : {info_b['chip_name']} (Magic: 0x{info_b['magic']:02x})")

    # Check differences and constraints
    assert hash_a != hash_b, "Hash A and B must differ!"
    assert info_a["magic"] == 0xE9 and info_a["chip_id"] == 0x0009, "Image A not ESP32-S3!"
    assert info_b["magic"] == 0xE9 and info_b["chip_id"] == 0x0009, "Image B not ESP32-S3!"
    assert info_a["size"] < SLOT_MAX_SIZE, f"Image A exceeds {SLOT_MAX_SIZE} bytes!"
    assert info_b["size"] < SLOT_MAX_SIZE, f"Image B exceeds {SLOT_MAX_SIZE} bytes!"

    print("\n[PASS] Hash differentiation & ESP32-S3 format confirmed.")

    # 2. String marker verification
    marker_a = b"OTA_TEST_A_2026"
    marker_b = b"OTA_TEST_B_2026"
    version_a = b"1.0.0-ota-test"
    version_b = b"1.0.1-ota-test"

    has_marker_a_in_a = marker_a in info_a["data"]
    has_marker_b_in_a = marker_b in info_a["data"]
    has_marker_a_in_b = marker_a in info_b["data"]
    has_marker_b_in_b = marker_b in info_b["data"]

    print("\nMarker inspection:")
    print(f"  Image A contains marker A ({marker_a.decode()}): {has_marker_a_in_a}")
    print(f"  Image A contains marker B ({marker_b.decode()}): {has_marker_b_in_a}")
    print(f"  Image B contains marker A ({marker_a.decode()}): {has_marker_a_in_b}")
    print(f"  Image B contains marker B ({marker_b.decode()}): {has_marker_b_in_b}")

    assert has_marker_a_in_a and not has_marker_b_in_a, "Image A marker check failed!"
    assert has_marker_b_in_b and not has_marker_a_in_b, "Image B marker check failed!"
    assert version_a in info_a["data"], "Version A string missing in binary A!"
    assert version_b in info_b["data"], "Version B string missing in binary B!"

    print("[PASS] Build markers and unique versions confirmed.")

    # 3. Partition Table check
    print("\nPartition Table Decoding:")
    partitions = parse_partition_table(PART_BIN)
    names = [p["name"] for p in partitions]
    for p in partitions:
        print(f"  Partition: {p['name']:<10} offset={p['offset']} size={p['size_kb']} KB")

    assert "otadata" in names, "Missing otadata partition!"
    assert "ota_0" in names, "Missing ota_0 partition!"
    assert "ota_1" in names, "Missing ota_1 partition!"

    ota0 = next(p for p in partitions if p["name"] == "ota_0")
    ota1 = next(p for p in partitions if p["name"] == "ota_1")
    assert ota0["size_kb"] == ota1["size_kb"], "ota_0 and ota_1 must be equal in size!"
    assert ota0["size_kb"] * 1024 >= info_b["size"], "ota_0 smaller than binary!"

    print(f"[PASS] Dual OTA partition confirmed: ota_0={ota0['size_kb']} KB, ota_1={ota1['size_kb']} KB.")

    # 4. Dry-run chunk delivery simulation
    print("\nDry-run chunk simulation of package B:")
    chunk_size = 4096
    total_bytes = info_b["size"]
    h_stream = hashlib.sha256()
    chunks_sent = 0

    for i in range(0, total_bytes, chunk_size):
        chunk = info_b["data"][i : i + chunk_size]
        h_stream.update(chunk)
        chunks_sent += 1

    computed_digest = h_stream.hexdigest()
    assert computed_digest == hash_b, "Stream digest mismatch!"
    print(f"  Simulated {chunks_sent} chunks of {chunk_size} bytes.")
    print(f"  Final verified digest matches package B metadata: {computed_digest}")
    print("[PASS] Dry-run chunk simulation successful.")

    print("=" * 60)
    print("ALL ARTIFACT VERIFICATIONS AND AUDITS PASSED!")
    print("=" * 60)
    return True


if __name__ == "__main__":
    ok = verify_artifacts()
    sys.exit(0 if ok else 1)
