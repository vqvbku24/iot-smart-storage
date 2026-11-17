"""Standalone alert & Discord webhook tester for CoreIOT.

Stop `gateway.main` and `mock_yolo.py` before running so MQTT sessions
do not collide on COREIOT_GATEWAY_TOKEN.

Usage (from repo root, venv active):
    python tools/test_alerts.py                 # interactive menu
    python tools/test_alerts.py --mode temp     # send temperature > 38 once
    python tools/test_alerts.py --mode anomaly  # send anomaly = true once
    python tools/test_alerts.py --mode normal   # send normal reading once
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / "gateway" / ".env"
if load_dotenv is not None and ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)

TELEMETRY_TOPIC = "v1/devices/me/telemetry"


def publish_telemetry(client: mqtt.Client, temp: float, anomaly: bool) -> None:
    payload = {
        "temperature": temp,
        "humidity": 70.0,
        "soil_moisture": 50,
        "fan_state": False,
        "pump_state": False,
        "node_online": True,
        "anomaly": anomaly,
    }
    info = client.publish(TELEMETRY_TOPIC, json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=5)
    print(f"Sent -> {json.dumps(payload)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="CoreIOT alert & Discord tester")
    parser.add_argument(
        "--mode",
        choices=["interactive", "temp", "anomaly", "both", "normal"],
        default="interactive",
        help="Which alert payload to send (default: interactive menu)",
    )
    args = parser.parse_args()

    host = os.getenv("COREIOT_HOST", "").strip()
    port = int(os.getenv("COREIOT_PORT", "1883") or 1883)
    token = os.getenv("COREIOT_GATEWAY_TOKEN", "").strip()
    if not host or not token:
        print("Set COREIOT_HOST and COREIOT_GATEWAY_TOKEN in gateway/.env first.")
        return 2

    ready = threading.Event()
    errors: list[str] = []

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="gh-alert-test",
        clean_session=True,
    )
    client.username_pw_set(token, "")

    def on_connect(c, userdata, flags, reason_code, properties):
        if bool(getattr(reason_code, "is_failure", False)):
            errors.append(f"Connection refused: {reason_code}")
        ready.set()

    client.on_connect = on_connect
    client.connect_async(host, port, 30)
    client.loop_start()

    try:
        if not ready.wait(15) or errors:
            print(errors[0] if errors else f"Could not connect to {host}:{port}")
            return 2

        print(f"Connected to CoreIOT ({host}:{port}).")

        if args.mode == "temp":
            publish_telemetry(client, temp=41.5, anomaly=False)
        elif args.mode == "anomaly":
            publish_telemetry(client, temp=28.0, anomaly=True)
        elif args.mode == "both":
            publish_telemetry(client, temp=42.0, anomaly=True)
        elif args.mode == "normal":
            publish_telemetry(client, temp=27.0, anomaly=False)
        else:
            print("\nChoose a test packet to send (clear the alarm in CoreIOT between tests):")
            print("  [1] High Temperature Alert  (temperature = 41.5, anomaly = false)")
            print("  [2] Anomaly Alert           (temperature = 28.0, anomaly = true)")
            print("  [3] Combined Alert          (temperature = 42.0, anomaly = true)")
            print("  [4] Normal Reading          (temperature = 27.0, anomaly = false)")
            print("  [q] Quit")
            while True:
                choice = input("\nSelect [1/2/3/4/q]: ").strip().lower()
                if choice == "1":
                    publish_telemetry(client, temp=41.5, anomaly=False)
                elif choice == "2":
                    publish_telemetry(client, temp=28.0, anomaly=True)
                elif choice == "3":
                    publish_telemetry(client, temp=42.0, anomaly=True)
                elif choice == "4":
                    publish_telemetry(client, temp=27.0, anomaly=False)
                elif choice == "q":
                    break
                else:
                    print("Invalid choice.")
    finally:
        client.loop_stop()
        client.disconnect()

    return 0


if __name__ == "__main__":
    sys.exit(main())