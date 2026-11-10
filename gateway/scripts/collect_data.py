"""Collect normal-operation data from YoloUNO into CSV (T09, owner: B).

Full implementation.

Usage (from repository root):
    python gateway/scripts/collect_data.py --interval 2
Press Ctrl+C to stop; the CSV path is printed on exit.
"""

from __future__ import annotations

import argparse
import csv
import random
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
    "source",
]


def _generate_reference_sample(profile: dict, prev_state: dict | None) -> dict:
    t_min = float(profile.get("temp_min", 13.0))
    t_max = float(profile.get("temp_max", 15.0))
    h_min = float(profile.get("humidity_min", 85.0))
    h_max = float(profile.get("humidity_max", 90.0))
    s_min = float(profile.get("soil_moisture_min", 40.0))
    s_max = float(profile.get("soil_moisture_max", 55.0))

    t_center = (t_min + t_max) / 2.0
    h_center = (h_min + h_max) / 2.0
    s_center = (s_min + s_max) / 2.0

    if prev_state is None:
        t = t_center
        h = h_center
        s = s_center
    else:
        # Mean-reverting random walk
        t = prev_state["temperature"] + 0.3 * (t_center - prev_state["temperature"]) + random.gauss(0, 0.15)
        h = prev_state["humidity"] + 0.3 * (h_center - prev_state["humidity"]) + random.gauss(0, 0.3)
        s = prev_state["soil_moisture"] + 0.3 * (s_center - prev_state["soil_moisture"]) + random.gauss(0, 0.3)

    return {
        "temperature": round(max(t_min - 0.5, min(t_max + 0.5, t)), 1),
        "humidity": round(max(h_min - 1.0, min(h_max + 1.0, h)), 1),
        "soil_moisture": int(round(max(s_min - 2, min(s_max + 2, s)))),
        "fan": False,
        "pump": False,
        "node_online": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect readings into CSV")
    parser.add_argument("--source", choices=["realtime", "reference"], default=None,
                        help="Data source: realtime (poll YoloUNO) or reference (simulated fruit profile)")
    parser.add_argument("--profile", type=str, default=None,
                        help="Crop profile name for reference source (e.g. sau_rieng, chom_chom)")
    parser.add_argument("--interval", type=float, default=None,
                        help="seconds between samples (default: POLL_INTERVAL_S, 0 for instant generation)")
    parser.add_argument("--count", type=int, default=0,
                        help="number of samples, 0 = run until Ctrl+C")
    parser.add_argument("--output", type=Path, default=None, help="output CSV path")
    args = parser.parse_args(argv)

    settings = Settings.load()
    source = args.source or settings.data_source
    profile_key = args.profile or settings.crop_profile
    profile = settings.crop_profiles.get(profile_key, {})
    interval = args.interval if args.interval is not None else (0.0 if source == "reference" and args.count > 0 else settings.poll_interval_s)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    prefix = f"readings_{profile_key}_{source}" if source == "reference" else "readings_realtime"
    output = args.output or DATA_DIR / f"{prefix}_{datetime.now():%Y%m%d_%H%M%S}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    client = YoloClient(settings.yolo_base_url, settings.yolo_api_key) if source == "realtime" else None
    count = 0
    prev_state = None

    with output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        fh.flush()
        print(f"Collecting data [source={source}, profile={profile_key}] to {output} (Ctrl+C to stop)")

        try:
            while args.count <= 0 or count < args.count:
                if source == "realtime":
                    state = client.get_state() if client else None
                else:
                    state = _generate_reference_sample(profile, prev_state)
                    prev_state = state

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
                        "source": source,
                    }
                    writer.writerow(row)
                    fh.flush()
                    count += 1
                    if count % 10 == 0 or interval > 0:
                        print(
                            f"[{count:05d}] t={row['temperature']} h={row['humidity']} "
                            f"soil={row['soil_moisture']} source={source}"
                        )
                if interval > 0:
                    time.sleep(max(0.05, interval))
        except KeyboardInterrupt:
            print("\nStopped.")

    print(f"Collected {count} samples -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
