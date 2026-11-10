"""Rule chain test runner for CoreIOT (R1 - R4 plus two "must NOT act" cases).

This script REPLACES the gateway and the mock board while it runs. It connects
to CoreIOT with the gateway's token and behaves like the gateway:

  * publishes deterministic telemetry (the same keys the gateway sends),
  * receives the RPCs the rule chain sends (setPump / setFan),
  * answers them and flips its own fan/pump state, like the real board would,
  * checks that the RPC that arrived is the one the rule should produce.

So: STOP `gateway.main` and `mock_yolo.py` before running it (same device token,
the data would be mixed and RPCs could go to the wrong process).

Run (from the repository root, venv active):
    python tools/test_rulechains.py                 # all cases once
    python tools/test_rulechains.py --only R1,R3    # selected cases
    python tools/test_rulechains.py --timeout 20    # wait longer per case

Settings come from gateway/.env: COREIOT_HOST, COREIOT_PORT, COREIOT_GATEWAY_TOKEN.
Exit code is 0 only if every case passed.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / "gateway" / ".env"
if load_dotenv is not None and ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)

TELEMETRY_TOPIC = "v1/devices/me/telemetry"
RPC_REQUEST_TOPIC = "v1/devices/me/rpc/request/+"
RPC_RESPONSE_PREFIX = "v1/devices/me/rpc/response/"


@dataclass(frozen=True)
class Case:
    code: str
    description: str
    online: bool
    soil: Optional[int]
    temp: Optional[float]
    pump: bool
    fan: bool
    expected: Optional[tuple]  # (method, params) the chain must send, or None = no RPC


CASES = [
    Case("R1", "soil dry, pump off -> pump ON",
         True, 30, 25.0, False, False, ("setPump", True)),
    Case("R2", "soil wet, pump on -> pump OFF",
         True, 60, 25.0, True, False, ("setPump", False)),
    Case("R3", "hot, fan off -> fan ON",
         True, 50, 35.0, False, False, ("setFan", True)),
    Case("R4", "cooled down, fan on -> fan OFF",
         True, 50, 28.0, False, True, ("setFan", False)),
    Case("OFFLINE", "node offline (only node_online=false) -> NO action",
         False, None, None, True, True, None),
    Case("BAND", "inside the hysteresis band (soil 45, 31 C, both on) -> NO action",
         True, 45, 31.0, True, True, None),
]


class RuleChainTester:
    def __init__(self, client, interval: float, timeout: float, settle: float) -> None:
        self.client = client
        self.interval = interval
        self.timeout = timeout
        self.settle = settle
        self.pump = False
        self.fan = False
        self._rpcs: list[tuple] = []
        self._lock = threading.Lock()

    # ----------------------------------------------------- RPC from CoreIOT
    def handle_rpc(self, topic: str, payload) -> None:
        """Act like the gateway: apply setFan / setPump, record, and reply."""
        req_id = topic.rsplit("/", 1)[-1]
        try:
            body = json.loads(payload)
        except (TypeError, ValueError):
            body = {}
        if not isinstance(body, dict):
            body = {}

        method = body.get("method")
        params = body.get("params")

        # Coerce dictionary wrappers or stringified booleans from ThingsBoard
        if isinstance(params, dict) and "value" in params:
            params = params["value"]
        if isinstance(params, str):
            params = params.lower() in ("true", "1")
        elif not isinstance(params, bool) and params is not None:
            params = bool(params)

        with self._lock:
            self._rpcs.append((method, params))
            if method in ("setPump", "setFan") and isinstance(params, bool):
                if method == "setPump":
                    self.pump = params
                else:
                    self.fan = params
                reply = {"ok": True, "fan": self.fan, "pump": self.pump}
            elif method == "getStatus":
                reply = {"ok": True, "fan": self.fan, "pump": self.pump}
            else:
                reply = {"ok": False, "error": f"unexpected_rpc:{method}:{params!r}"}

        self.client.publish(RPC_RESPONSE_PREFIX + req_id, json.dumps(reply), qos=1)

    # ------------------------------------------------------------ telemetry
    def _telemetry(self, case: Case) -> dict:
        if not case.online:
            return {"node_online": False}  # what the gateway sends when the node is offline
        with self._lock:
            pump, fan = self.pump, self.fan
        return {
            "temperature": case.temp,
            "humidity": 70.0,
            "soil_moisture": case.soil,
            "fan_state": fan,
            "pump_state": pump,
            "node_online": True,
            "anomaly": False,
        }

    def _snapshot(self) -> list[tuple]:
        with self._lock:
            return list(self._rpcs)

    # ------------------------------------------------------------ one case
    def run_case(self, case: Case) -> bool:
        with self._lock:
            self.pump, self.fan = case.pump, case.fan
            self._rpcs.clear()

        print(f"\n[{time.strftime('%H:%M:%S')}] {case.code}: {case.description}")
        print(f"    expected: {case.expected if case.expected else 'no RPC at all'}")

        start = time.monotonic()
        got_at: Optional[float] = None
        while True:
            self.client.publish(TELEMETRY_TOPIC, json.dumps(self._telemetry(case)), qos=1)
            time.sleep(self.interval)
            now = time.monotonic()
            if case.expected is not None and got_at is None and case.expected in self._snapshot():
                got_at = now
            if got_at is not None and now - got_at >= self.settle:
                break  # got it, and stayed quiet afterwards
            if now - start >= self.timeout:
                break

        rpcs = self._snapshot()
        if case.expected is not None:
            found = case.expected in rpcs
            extras = [r for r in rpcs if r != case.expected]
        else:
            found = True
            extras = rpcs

        passed = found and not extras
        if passed:
            print("    PASS")
        else:
            if not found:
                print("    FAIL: expected RPC never arrived (check the Switch debug events "
                      "and that the chain is saved and active)")
            if extras:
                counted = dict(collections.Counter(extras))
                print(f"    FAIL: unexpected RPC(s) (call: times): {counted}")
        print(f"    RPCs received: {len(rpcs)} total, "
              f"{dict(collections.Counter(rpcs)) if rpcs else 'none'}")
        return passed


def _make_client(host: str, port: int, token: str, ready: threading.Event, errors: list):
    import paho.mqtt.client as mqtt

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="gh-rule-test",
        clean_session=True,
    )
    client.username_pw_set(token, "")

    def on_connect(c, userdata, flags, reason_code, properties):
        if bool(getattr(reason_code, "is_failure", False)):
            errors.append(f"CoreIOT refused the connection: {reason_code} (check the token)")
            ready.set()
            return
        c.subscribe(RPC_REQUEST_TOPIC, qos=1)
        ready.set()

    client.on_connect = on_connect
    client.connect_async(host, port, 30)
    return client


def main() -> int:
    parser = argparse.ArgumentParser(description="CoreIOT rule chain test runner")
    parser.add_argument("--only", default="", help="comma-separated case codes, e.g. R1,R3")
    parser.add_argument("--interval", type=float, default=2.0, help="seconds between telemetry")
    parser.add_argument("--timeout", type=float, default=12.0, help="max seconds per case")
    parser.add_argument("--settle", type=float, default=4.0,
                        help="seconds to keep watching for extra RPCs after the expected one")
    args = parser.parse_args()

    host = os.getenv("COREIOT_HOST", "").strip()
    port = int(os.getenv("COREIOT_PORT", "1883") or 1883)
    token = os.getenv("COREIOT_GATEWAY_TOKEN", "").strip()
    if not host or not token:
        print("Set COREIOT_HOST and COREIOT_GATEWAY_TOKEN in gateway/.env first.")
        return 2

    wanted = {c.strip().upper() for c in args.only.split(",") if c.strip()}
    cases = [c for c in CASES if not wanted or c.code in wanted]
    if not cases:
        print(f"No matching cases. Available: {', '.join(c.code for c in CASES)}")
        return 2

    print("=" * 66)
    print("  CoreIOT rule chain test (acts as gateway + board)")
    print("  Make sure gateway.main and mock_yolo.py are STOPPED.")
    print("=" * 66)

    ready = threading.Event()
    errors: list[str] = []
    client = _make_client(host, port, token, ready, errors)
    tester = RuleChainTester(client, args.interval, args.timeout, args.settle)
    client.on_message = lambda c, u, msg: tester.handle_rpc(msg.topic, msg.payload)
    client.loop_start()
    try:
        if not ready.wait(15) or errors:
            print(errors[0] if errors else f"Could not connect to {host}:{port} in 15 s.")
            return 2
        print(f"Connected to {host}:{port}. Running {len(cases)} case(s)...")
        results = {c.code: tester.run_case(c) for c in cases}
    finally:
        client.loop_stop()
        client.disconnect()

    print("\n" + "=" * 66)
    for code, ok in results.items():
        print(f"  {code:8s} {'PASS' if ok else 'FAIL'}")
    all_ok = all(results.values())
    print("=" * 66)
    print("ALL PASSED" if all_ok else "SOME CASES FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())