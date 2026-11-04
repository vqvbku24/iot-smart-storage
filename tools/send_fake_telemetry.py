"""Send fake telemetry to CoreIOT so C can build the dashboard early.

Full implementation. Payload follows docs/PROTOCOL.md section 5.3.

Usage (from repository root):
    python tools/send_fake_telemetry.py --soil 25 --count 20 --interval 2
    python tools/send_fake_telemetry.py --soil 25 --anomaly   # trigger RuleChain R1

Reads COREIOT_HOST / COREIOT_PORT / COREIOT_GATEWAY_TOKEN from gateway/.env
(you can override with --host/--port/--token or environment variables).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / "gateway" / ".env"
TOPIC = "v1/devices/me/telemetry"


def build_values(args: argparse.Namespace, tick: int) -> dict:
    return {
        "temperature": round(args.temperature + random.uniform(-0.3, 0.3), 2),
        "humidity": round(args.humidity + random.uniform(-1.0, 1.0), 2),
        "soil_moisture": int(args.soil),
        "fan_state": False,
        "pump_state": False,
        "node_online": True,
        "anomaly": bool(args.anomaly),
        "anomaly_score": -0.18 if args.anomaly else 0.05,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Publish fake telemetry to CoreIOT")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--token", default=None)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--count", type=int, default=0, help="0 = run forever")
    parser.add_argument("--temperature", type=float, default=27.0)
    parser.add_argument("--humidity", type=float, default=70.0)
    parser.add_argument("--soil", type=int, default=50,
                        help="soil moisture %% (use < 40 to test pump RuleChain)")
    parser.add_argument("--anomaly", action="store_true", help="force anomaly=true")
    args = parser.parse_args(argv)

    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=False)
    else:
        print(f"! {ENV_FILE} not found, relying on environment variables")

    host = args.host or os.getenv("COREIOT_HOST", "").strip()
    port = args.port or int(os.getenv("COREIOT_PORT", "1883"))
    token = args.token or os.getenv("COREIOT_GATEWAY_TOKEN", "").strip()

    if not host or not token:
        print("! Missing COREIOT_HOST or COREIOT_GATEWAY_TOKEN.")
        print("  Copy gateway/.env.example -> gateway/.env and fill both values,")
        print("  or pass --host and --token on the command line.")
        return 2

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"fake-telemetry-{random.randint(1000, 9999)}",
    )
    client.username_pw_set(token, "")

    try:
        client.connect(host, port, keepalive=30)
    except OSError as exc:
        print(f"! Cannot connect to {host}:{port}: {exc}")
        return 1

    client.loop_start()
    time.sleep(1.0)  # let CONNACK arrive
    print(f"Publishing to {host}:{port} topic {TOPIC} (Ctrl+C to stop)")

    sent = 0
    try:
        while args.count <= 0 or sent < args.count:
            values = build_values(args, sent)
            payload = {"ts": int(time.time() * 1000), "values": values}
            info = client.publish(TOPIC, json.dumps(payload), qos=1)
            info.wait_for_publish(timeout=5)
            sent += 1
            print(f"[{sent:04d}] {json.dumps(values, ensure_ascii=False)}")
            time.sleep(max(0.2, args.interval))
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        client.loop_stop()
        client.disconnect()

    print(f"Sent {sent} messages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
