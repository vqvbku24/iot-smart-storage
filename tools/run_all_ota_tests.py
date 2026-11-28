#!/usr/bin/env python3
"""Runner for all OTA Unit & Regression Tests (U01 - U10).

Usage:
    python tools/run_all_ota_tests.py
"""

import os
import shutil
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def find_gxx() -> str:
    gxx = shutil.which("g++")
    if gxx:
        return gxx
    candidate = r"C:\msys64\ucrt64\bin\g++.exe"
    if os.path.exists(candidate):
        return candidate
    raise RuntimeError("g++ compiler not found in PATH or C:\\msys64\\ucrt64\\bin\\g++.exe")


def run_host_cpp_tests() -> bool:
    print("\n" + "=" * 60)
    print("STEP 1: Compiling and Running C++ Host Unit Tests (U01 - U09)")
    print("=" * 60)
    gxx = find_gxx()
    test_src = os.path.join(REPO_ROOT, "firmware", "central_node", "test", "test_ota_host.cpp")
    engine_src = os.path.join(REPO_ROOT, "firmware", "central_node", "src", "ota_engine.cpp")
    sha_src = os.path.join(REPO_ROOT, "firmware", "central_node", "src", "ota_sha256.cpp")
    inc_dir = os.path.join(REPO_ROOT, "firmware", "central_node", "src")
    out_exe = os.path.join(REPO_ROOT, "build_test_ota_host.exe")

    compile_cmd = [gxx, "-std=c++17", "-Wall", "-Wextra", f"-I{inc_dir}", test_src, engine_src, sha_src, "-o", out_exe]
    print(f"Compiling: {' '.join(compile_cmd)}")
    res = subprocess.run(compile_cmd)
    if res.returncode != 0:
        print("[FAIL] Compilation failed!")
        return False

    print("\nExecuting test binary:")
    image_b = os.path.join(REPO_ROOT, "build_artifacts", "central_node_v1.0.1_B.bin")
    run_cmd = [out_exe]
    if os.path.exists(image_b):
        run_cmd.append(image_b)
    res_run = subprocess.run(run_cmd)
    if os.path.exists(out_exe):
        try:
            os.remove(out_exe)
        except Exception:
            pass
    return res_run.returncode == 0


def run_gateway_regression_tests() -> bool:
    print("\n" + "=" * 60)
    print("STEP 2: Running Gateway Regression Tests (U10)")
    print("=" * 60)
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.join(REPO_ROOT, "gateway")

    # Prefer python from gateway .venv if available
    venv_py = os.path.join(REPO_ROOT, "gateway", ".venv", "Scripts", "python.exe")
    py_bin = venv_py if os.path.exists(venv_py) else sys.executable

    test_dir = os.path.join(REPO_ROOT, "gateway", "tests")
    cmd = [py_bin, "-m", "pytest", test_dir]
    print(f"Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, env=env)
    return res.returncode == 0


def run_artifact_verification() -> bool:
    print("\n" + "=" * 60)
    print("STEP 3: Running Artifact Verification (A/B Integrity & Dual OTA)")
    print("=" * 60)
    script = os.path.join(REPO_ROOT, "tools", "verify_ota_artifacts.py")
    res = subprocess.run([sys.executable, script])
    return res.returncode == 0


def main() -> None:
    ok_cpp = run_host_cpp_tests()
    ok_gw = run_gateway_regression_tests()
    ok_art = run_artifact_verification()

    print("\n" + "=" * 60)
    print("SUMMARY OF OTA CODE TEST RESULTS (U01 - U10)")
    print("=" * 60)
    table = [
        ("U01", "Same version preflight skip (no writer/reboot)", "PASS" if ok_cpp else "FAIL"),
        ("U02", "Valid image B full chunk & verify sequence", "PASS" if ok_cpp else "FAIL"),
        ("U03", "Invalid metadata rejection (title/chip/algo)", "PASS" if ok_cpp else "FAIL"),
        ("U04", "Oversize & invalid ESP32 image headers abort", "PASS" if ok_cpp else "FAIL"),
        ("U05", "Chunk ordering, duplicate & timeout abort", "PASS" if ok_cpp else "FAIL"),
        ("U06", "Chunk bit corruption -> digest mismatch abort", "PASS" if ok_cpp else "FAIL"),
        ("U07", "Flash write/end failure -> reports FAILED", "PASS" if ok_cpp else "FAIL"),
        ("U08", "Interrupted host session never commits/reboots", "PASS" if ok_cpp else "FAIL"),
        ("U09", "Post-boot B version/report semantics", "PASS" if ok_cpp else "FAIL"),
        ("U10", "Gateway telemetry & auto-control regression", "PASS" if ok_gw else "FAIL"),
    ]

    for case_id, desc, status in table:
        print(f"  {case_id:<5} | {desc:<50} | {status}")

    print("=" * 60)
    if ok_cpp and ok_gw and ok_art:
        print("ALL TESTS (U01 - U10) AND ARTIFACT VERIFICATIONS PASSED!")
    else:
        print("ONE OR MORE TESTS FAILED!")
        sys.exit(1)


if __name__ == "__main__":
    main()
