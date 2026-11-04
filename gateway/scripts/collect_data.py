"""Collect normal-operation data from YoloUNO into CSV (T09, owner: B).

Full implementation.

Usage (from repository root):
    python gateway/scripts/collect_data.py --interval 2
Press Ctrl+C to stop; the CSV path is printed on exit.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

GATEWAY_ROOT = Path(__file__).resolve().parents[1]
if str(GATEWAY_ROOT) not in sys.path:
    sys.path.insert(0, str(GATEWAY_ROOT))

from gateway.config import Settings  # noqa: E402
from gateway.yolo_client import YoloClient  # noqa: E402

DATA_DIR = GATEWAY_ROOT / "data"

FIELDS = [
    "ts",
    "temperature",
    "humidity",
    "soil_moisture",
    "fan",
    "pump",
    "node_online",
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect readings into CSV")
    parser.add_argument("--interval", type=float, default=None,
                        help="seconds between samples (default: POLL_INTERVAL_S)")
    parser.add_argument("--count", type=int, default=0,
                        help="number of samples, 0 = run until Ctrl+C")
    parser.add_argument("--output", type=Path, default=None, help="output CSV path")
    args = parser.parse_args(argv)

    settings = Settings.load()
    interval = args.interval if args.interval is not None else settings.poll_interval_s

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    output = args.output or DATA_DIR / f"readings_{datetime.now():%Y%m%d_%H%M%S}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    client = YoloClient(settings.yolo_base_url, settings.yolo_api_key)
    count = 0

    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        fh.flush()
        print(f"Writing to {output} (Ctrl+C to stop)")

        try:
            while args.count <= 0 or count < args.count:
                state = client.get_state()
                if state is None:
                    print("! YoloUNO unreachable, retrying...")
                else:
                    row = {
                        "ts": int(time.time() * 1000),
                        "temperature": state.get("temperature"),
                        "humidity": state.get("humidity"),
                        "soil_moisture": state.get("soil_moisture"),
                        "fan": bool(state.get("fan")),
                        "pump": bool(state.get("pump")),
                        "node_online": bool(state.get("node_online")),
                    }
                    writer.writerow(row)
                    fh.flush()
                    count += 1
                    print(
                        f"[{count:05d}] t={row['temperature']} h={row['humidity']} "
                        f"soil={row['soil_moisture']} fan={row['fan']} pump={row['pump']}"
                    )
                time.sleep(max(0.2, interval))
        except KeyboardInterrupt:
            print("\nStopped.")

    print(f"Collected {count} samples -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
