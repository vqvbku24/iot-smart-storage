"""Mock YoloUNO API for developing the gateway without hardware.

Full implementation. Contract: docs/PROTOCOL.md section 5.2.

Run:
    python tools/mock_yolo.py            # port 8080
    # optional: set YOLO_API_KEY / MOCK_PORT

Default API key is `dev-key`; set YOLO_API_KEY to match gateway/.env.
"""

from __future__ import annotations

import os
import random
import threading
import time

from flask import Flask, jsonify, request

API_KEY = os.getenv("YOLO_API_KEY") or "dev-key"
PORT = int(os.getenv("MOCK_PORT", "8080"))

app = Flask(__name__)
_lock = threading.Lock()

_state = {
    "temperature": 27.0,
    "humidity": 70.0,
    "soil_moisture": 50,
    "fan": False,
    "pump": False,
    "node_online": True,
    "node_age_s": 0,
    "seq": 0,
    "fw_version": "1.0.0-mock",
    "wifi_rssi": -52,
    "uptime_s": 0,
}
_started = time.monotonic()


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _simulate() -> None:
    """Random walk around 27 C / 70 %RH / 50 % soil moisture."""
    while True:
        time.sleep(1.0)
        with _lock:
            _state["temperature"] = _clamp(
                _state["temperature"] + random.uniform(-0.3, 0.3), 15.0, 45.0
            )
            _state["humidity"] = _clamp(
                _state["humidity"] + random.uniform(-1.0, 1.0), 20.0, 95.0
            )
            # Soil dries slowly, the pump (when on) wets it.
            drift = 1.2 if _state["pump"] else -0.15
            _state["soil_moisture"] = int(
                round(_clamp(_state["soil_moisture"] + drift + random.uniform(-1, 1), 0, 100))
            )
            _state["wifi_rssi"] = int(
                round(_clamp(_state["wifi_rssi"] + random.uniform(-2, 2), -85, -35))
            )
            _state["seq"] = (_state["seq"] + 1) % 4_000_000_000
            _state["uptime_s"] = int(time.monotonic() - _started)


def _snapshot() -> dict:
    with _lock:
        return dict(_state)


@app.get("/")
def index():
    return (
        "<h1>Mock YoloUNO</h1>"
        "<p>GET <a href='/api/state'>/api/state</a></p>"
        "<p>POST /api/cmd with X-API-Key and "
        '{"device":"fan"|"pump","on":true|false}</p>'
    )


@app.get("/api/state")
def get_state():
    return jsonify(_snapshot())


@app.post("/api/cmd")
def post_cmd():
    if request.headers.get("X-API-Key", "") != API_KEY:
        return jsonify({"ok": False, "error": "unauthorized"}), 401

    body = request.get_json(silent=True) or {}
    device = body.get("device")
    on = body.get("on")
    if device not in ("fan", "pump"):
        return jsonify({"ok": False, "error": "bad_device"}), 400
    if type(on) is not bool:
        return jsonify({"ok": False, "error": "bad_on"}), 400

    with _lock:
        _state[device] = on
        fan = _state["fan"]
        pump = _state["pump"]

    print(f"[mock] {device} -> {'ON' if on else 'OFF'}")
    return jsonify({"ok": True, "fan": fan, "pump": pump})


def main() -> None:
    threading.Thread(target=_simulate, daemon=True).start()
    print(f"[mock] listening on http://0.0.0.0:{PORT} (X-API-Key={API_KEY})")
    app.run(host="0.0.0.0", port=PORT, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
