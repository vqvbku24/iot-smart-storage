"""Mock YoloUNO for developing the gateway and CoreIOT without hardware.

Two halves, like the real central node:

1. Local HTTP API (docs/PROTOCOL.md section 5.2). The gateway polls this.
2. Optional CoreIOT link as the device `gh-yolo-central` (MQTT, its OWN token,
   separate from the gateway's). It reports the firmware version and simulates
   an OTA update. The real board will use this same path directly; the gateway
   never touches it.

Run (from the repository root):
    python tools/mock_yolo.py            # HTTP on port 8080

Settings are read from gateway/.env (already-set environment variables win):
    YOLO_API_KEY         X-API-Key for POST /api/cmd (default `dev-key`)
    MOCK_PORT            HTTP port (default 8080)
    COREIOT_HOST/PORT    same server as the gateway
    COREIOT_TOKEN_YOLO   token of the `gh-yolo-central` device.
                         Empty -> the CoreIOT half is skipped, mock runs offline.
    MOCK_FW_TITLE        initial firmware title   (default `central_node`)
    MOCK_FW_VERSION      initial firmware version (default `1.0.0-mock`)
    MOCK_OTA_STEP_S      seconds per simulated OTA stage (default 2)
    MOCK_OTA_FAIL        1 -> simulated OTA ends with fw_state FAILED

OTA flow (ThingsBoard-style, VERIFY against the course CoreIOT sample): assign
an OTA package to `gh-yolo-central` in CoreIOT; the server sets the shared
attributes fw_title / fw_version; this mock then reports fw_state
DOWNLOADING -> DOWNLOADED -> VERIFIED -> UPDATING -> UPDATED as telemetry.
No firmware file is actually downloaded.
"""

from __future__ import annotations

import json
import os
import random
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional for the HTTP half
    load_dotenv = None

try:
    import paho.mqtt.client as mqtt
except ImportError:  # paho-mqtt is optional for the HTTP half
    mqtt = None

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / "gateway" / ".env"
if load_dotenv is not None and ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    try:
        return int(raw) if raw else default
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    try:
        return float(raw) if raw else default
    except ValueError:
        return default


API_KEY = os.getenv("YOLO_API_KEY", "").strip() or "dev-key"
PORT = _env_int("MOCK_PORT", 8080)

COREIOT_HOST = os.getenv("COREIOT_HOST", "").strip()
COREIOT_PORT = _env_int("COREIOT_PORT", 1883)
COREIOT_TOKEN_YOLO = os.getenv("COREIOT_TOKEN_YOLO", "").strip()
FW_TITLE = os.getenv("MOCK_FW_TITLE", "").strip() or "central_node"
FW_VERSION = os.getenv("MOCK_FW_VERSION", "").strip() or "1.0.0-mock"
OTA_STEP_S = max(0.0, _env_float("MOCK_OTA_STEP_S", 2.0))
OTA_FAIL = os.getenv("MOCK_OTA_FAIL", "").strip().lower() in ("1", "true", "yes")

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
    "fw_version": FW_VERSION,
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


def _set_fw_version(version: str) -> None:
    with _lock:
        _state["fw_version"] = version


# --------------------------------------------------------------------------
# CoreIOT link as device `gh-yolo-central` (fw_version + simulated OTA)
# --------------------------------------------------------------------------
ATTRIBUTES_TOPIC = "v1/devices/me/attributes"
ATTRIBUTES_RESPONSE_TOPIC = "v1/devices/me/attributes/response/+"
ATTRIBUTES_REQUEST_TOPIC = "v1/devices/me/attributes/request/1"
TELEMETRY_TOPIC = "v1/devices/me/telemetry"
SHARED_FW_KEYS = ("fw_title", "fw_version", "fw_size", "fw_checksum", "fw_checksum_algorithm")


class MockCoreIotDevice:
    """MQTT client that behaves like the YoloUNO's CoreIOT side."""

    def __init__(self, host: str, port: int, token: str,
                 title: str, version: str, step_s: float, fail: bool) -> None:
        self.host = host
        self.port = port
        self._title = title
        self._version = version
        self._step_s = step_s
        self._fail = fail
        self._connected = False
        self._ota_running = False
        self._shared: dict = {}
        self._ota_lock = threading.Lock()

        # Own client id + own token: never shares a session with the gateway.
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="gh-yolo-mock",
            clean_session=True,
        )
        self._client.username_pw_set(token, "")
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    def start(self) -> None:
        try:
            self._client.connect_async(self.host, self.port, 30)
            self._client.loop_start()
        except Exception as exc:  # noqa: BLE001 - the HTTP mock must keep running
            print(f"[mock-ota] cannot start CoreIOT client: {exc}")
            return
        print(f"[mock-ota] connecting to CoreIOT {self.host}:{self.port} as gh-yolo-central")

    # ------------------------------------------------------------ callbacks
    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if bool(getattr(reason_code, "is_failure", False)):
            print(f"[mock-ota] CoreIOT connection refused: {reason_code} (check COREIOT_TOKEN_YOLO)")
            return
        self._connected = True
        print("[mock-ota] connected to CoreIOT")
        client.subscribe([(ATTRIBUTES_TOPIC, 1), (ATTRIBUTES_RESPONSE_TOPIC, 1)])
        self._report_version()
        # Pick up a package that was assigned while the mock was not running.
        self._publish(ATTRIBUTES_REQUEST_TOPIC, {"sharedKeys": ",".join(SHARED_FW_KEYS)})

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self._connected = False
        print(f"[mock-ota] CoreIOT disconnected ({reason_code}), will retry")

    def _on_message(self, client, userdata, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(payload, dict):
            return
        # Request reply: {"shared": {...}}; push on attribute change: flat dict.
        data = payload["shared"] if isinstance(payload.get("shared"), dict) else payload
        self._maybe_start_ota(data)

    # ------------------------------------------------------------- helpers
    def _publish(self, topic: str, payload: dict) -> bool:
        if not self._connected:
            return False
        try:
            info = self._client.publish(topic, json.dumps(payload), qos=1)
        except (TypeError, ValueError) as exc:
            print(f"[mock-ota] cannot publish to {topic}: {exc}")
            return False
        return info.rc == mqtt.MQTT_ERR_SUCCESS

    def _telemetry(self, values: dict) -> None:
        self._publish(TELEMETRY_TOPIC, values)

    def _report_version(self) -> None:
        # Client attribute `fw_version` (what the dashboard card in
        # coreiot/README.md expects) plus the telemetry keys CoreIOT's own OTA
        # tracking uses.
        self._publish(ATTRIBUTES_TOPIC, {"fw_version": self._version})
        self._telemetry({"current_fw_title": self._title,
                         "current_fw_version": self._version})
        print(f"[mock-ota] reported fw_version={self._version} title={self._title}")

    # ----------------------------------------------------------------- OTA
    def _maybe_start_ota(self, data: dict) -> None:
        for key in SHARED_FW_KEYS:
            if key in data:
                self._shared[key] = data[key]
        title = self._shared.get("fw_title")
        version = self._shared.get("fw_version")
        if not (isinstance(title, str) and title and isinstance(version, str) and version):
            return
        with self._ota_lock:
            if self._ota_running:
                return
            if title == self._title and version == self._version:
                return
            self._ota_running = True
        threading.Thread(target=self._run_ota, args=(title, version), daemon=True).start()

    def _run_ota(self, title: str, version: str) -> None:
        try:
            print(f"[mock-ota] OTA requested: {title} {version} (running {self._title} {self._version})")
            self._telemetry({"fw_state": "DOWNLOADING"})
            time.sleep(self._step_s)
            if self._fail:
                self._telemetry({"fw_state": "FAILED", "fw_error": "mock: simulated failure"})
                print("[mock-ota] OTA FAILED (MOCK_OTA_FAIL is set)")
                return
            for state in ("DOWNLOADED", "VERIFIED", "UPDATING"):
                self._telemetry({"fw_state": state})
                print(f"[mock-ota] fw_state={state}")
                time.sleep(self._step_s)
            self._title, self._version = title, version
            _set_fw_version(version)
            self._telemetry({"current_fw_title": title,
                             "current_fw_version": version,
                             "fw_state": "UPDATED"})
            self._publish(ATTRIBUTES_TOPIC, {"fw_version": version})
            print(f"[mock-ota] fw_state=UPDATED, now running {title} {version}")
        finally:
            with self._ota_lock:
                self._ota_running = False


def _start_coreiot() -> None:
    if mqtt is None:
        print("[mock] paho-mqtt not installed: CoreIOT part disabled (HTTP mock only)")
        return
    if not COREIOT_HOST or not COREIOT_TOKEN_YOLO:
        print("[mock] COREIOT_HOST / COREIOT_TOKEN_YOLO not set: CoreIOT part disabled "
              "(HTTP mock only)")
        return
    MockCoreIotDevice(
        COREIOT_HOST, COREIOT_PORT, COREIOT_TOKEN_YOLO,
        title=FW_TITLE, version=FW_VERSION, step_s=OTA_STEP_S, fail=OTA_FAIL,
    ).start()


# --------------------------------------------------------------------------
# HTTP API (PROTOCOL.md 5.2)
# --------------------------------------------------------------------------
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
    _start_coreiot()
    print(f"[mock] listening on http://0.0.0.0:{PORT} (X-API-Key={API_KEY})")
    app.run(host="0.0.0.0", port=PORT, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()