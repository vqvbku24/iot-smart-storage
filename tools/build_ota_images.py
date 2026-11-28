#!/usr/bin/env python3
"""Build and package reproducible Central Node OTA Images A and B.

Usage:
    python tools/build_ota_images.py
"""

import os
import shutil
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CENTRAL_DIR = os.path.join(REPO_ROOT, "firmware", "central_node")
ARTIFACTS_DIR = os.path.join(REPO_ROOT, "build_artifacts")


def find_pio_binary() -> str:
    # Check PATH first
    pio = shutil.which("pio")
    if pio:
        return pio
    # PlatformIO standard user location on Windows
    home = os.path.expanduser("~")
    candidate = os.path.join(home, ".platformio", "penv", "Scripts", "pio.exe")
    if os.path.exists(candidate):
        return candidate
    raise RuntimeError("Could not find pio binary in PATH or ~/.platformio/penv/Scripts/pio.exe")


def build_env(pio: str, env_name: str) -> None:
    print(f"--> Building PlatformIO environment: {env_name}...")
    cmd = [pio, "run", "-d", CENTRAL_DIR, "-e", env_name]
    res = subprocess.run(cmd)
    if res.returncode != 0:
        raise RuntimeError(f"Build failed for environment: {env_name}")


def main() -> None:
    os.makedirs(ARTIFACTS_DIR, exist_ok=True)
    pio = find_pio_binary()
    print(f"Using PlatformIO: {pio}")

    # 1. Build Image A
    build_env(pio, "central_image_a")
    build_dir_a = os.path.join(CENTRAL_DIR, ".pio", "build", "central_image_a")
    shutil.copy2(os.path.join(build_dir_a, "firmware.bin"), os.path.join(ARTIFACTS_DIR, "central_node_v1.0.0_A.bin"))
    shutil.copy2(os.path.join(build_dir_a, "firmware.elf"), os.path.join(ARTIFACTS_DIR, "central_node_v1.0.0_A.elf"))
    shutil.copy2(os.path.join(build_dir_a, "bootloader.bin"), os.path.join(ARTIFACTS_DIR, "bootloader.bin"))
    shutil.copy2(os.path.join(build_dir_a, "partitions.bin"), os.path.join(ARTIFACTS_DIR, "partitions_dual_ota_16mb.bin"))
    print("--> Image A artifacts preserved in build_artifacts/")

    # 2. Build Image B
    build_env(pio, "central_image_b")
    build_dir_b = os.path.join(CENTRAL_DIR, ".pio", "build", "central_image_b")
    shutil.copy2(os.path.join(build_dir_b, "firmware.bin"), os.path.join(ARTIFACTS_DIR, "central_node_v1.0.1_B.bin"))
    shutil.copy2(os.path.join(build_dir_b, "firmware.elf"), os.path.join(ARTIFACTS_DIR, "central_node_v1.0.1_B.elf"))
    print("--> Image B artifacts preserved in build_artifacts/")

    # 3. Run verification
    print("\n--> Running verification on generated artifacts...")
    verify_script = os.path.join(os.path.dirname(__file__), "verify_ota_artifacts.py")
    subprocess.check_call([sys.executable, verify_script])
    print("\n[SUCCESS] Both OTA images built, verified, and packaged successfully!")


if __name__ == "__main__":
    main()
