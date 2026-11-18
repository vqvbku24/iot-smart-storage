"""Gateway process (T08/T09, owner: B).

Flow of one cycle (plan section 6.3):
    poll YoloUNO -> save SQLite -> score AI -> publish CoreIOT -> handle RPC

Run with: python -m gateway.main
"""

from __future__ import annotations

import argparse
import logging
import math
import time
import threading
from collections import deque
from typing import Any

from .anomaly import AnomalyDetector, build_features
from .config import Settings
from .coreiot_client import CoreIotClient
from .store import init_db, insert_command, insert_reading, last_successful_auto_pump_start_ms, now_ms
from .yolo_client import YoloClient

logger = logging.getLogger("gateway.main")

ANOMALY_WINDOW = 15
COREIOT_RETRY_S = 30.0


def _optional_float(value: Any) -> float | None:
    """Return a finite float, or None when the device sent null/invalid."""
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _build_telemetry_values(
    online: bool,
    temperature: float | None,
    humidity: float | None,
    soil_moisture: int | None,
    fan: bool,
    pump: bool,
    anomaly: bool,
    anomaly_score: float | None,
    auto_enabled: bool = False,
    pump_auto_ready: bool = False,
    fw_version: str | None = None,
) -> dict[str, Any]:
    """Build the CoreIOT telemetry payload values (PROTOCOL.md 5.3).

    When offline, publish actual actuator states for OFF routes, but no stale
    sensor values. No automatic ON route is permitted when offline.

    When online, missing measurements (failed sensor) are omitted instead of
    being sent as 0. Fan/pump/node_online are always present.
    """
    if not online:
        return {"node_online": False, "pump_state": bool(pump), "fan_state": bool(fan)}

    values: dict[str, Any] = {
        "fan_state": bool(fan),
        "pump_state": bool(pump),
        "node_online": True,
        "anomaly": bool(anomaly),
        "auto_enabled": bool(auto_enabled),
        "pump_auto_ready": bool(pump_auto_ready),
    }
    if temperature is not None:
        values["temperature"] = float(temperature)
    if humidity is not None:
        values["humidity"] = float(humidity)
    if soil_moisture is not None:
        values["soil_moisture"] = int(soil_moisture)
    if anomaly_score is not None:
        values["anomaly_score"] = float(anomaly_score)
    if fw_version:
        values["current_fw_version"] = str(fw_version)
    return values


def _fmt_measurement(value: float | int | None, digits: int = 1) -> str:
    return "n/a" if value is None else f"{float(value):.{digits}f}"


def _coerce_bool(value: Any) -> bool:
    """CoreIOT sends `true`/`false`, sometimes wrapped as {"value": ...}."""
    if isinstance(value, dict):
        value = value.get("value")
    if type(value) is bool:
        return value
    raise ValueError(f"expected bool params, got {value!r}")


class GatewayService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        init_db(settings.db_path)

        self.yolo = YoloClient(
            base_url=settings.yolo_base_url,
            api_key=settings.yolo_api_key,
        )
        self.coreiot = CoreIotClient(
            host=settings.coreiot_host,
            port=settings.coreiot_port,
            token=settings.coreiot_gateway_token,
        )
        self.detector = AnomalyDetector(settings.anomaly_model_path)
        self.detector.load()

        self._window: deque[dict[str, Any]] = deque(maxlen=ANOMALY_WINDOW)
        self._coreiot_attempted = False
        self._last_coreiot_attempt = 0.0
        self._running = True
        self._auto_lock = threading.Lock()

        self.coreiot.set_rpc_handler(self.handle_rpc)

    # --------------------------------------------------------------- CoreIOT
    def _ensure_coreiot(self) -> None:
        """Connect once; retry slowly if the first attempt failed."""
        if self.coreiot.connected:
            return
        if self._coreiot_attempted:
            if time.monotonic() - self._last_coreiot_attempt < COREIOT_RETRY_S:
                return
        self._coreiot_attempted = True
        self._last_coreiot_attempt = time.monotonic()
        self.coreiot.connect()

    def _apply_device(self, device: str, on: bool, source: str) -> dict[str, Any]:
        result = self.yolo.send_cmd(device, on)
        ok = bool(result.get("ok"))
        insert_command(source=source, device=device, on=on,
                       result="ok" if ok else str(result.get("error", "error")))
        return result

    def handle_rpc(self, method: str, params: Any, request_id: str) -> None:
        """Map CoreIOT RPC methods to YoloClient calls (PROTOCOL.md 5.4)."""
        try:
            if method in ("setFan", "setPump"):
                device = "fan" if method == "setFan" else "pump"
                on = _coerce_bool(params)
                automatic = isinstance(params, dict) and params.get("source") == "auto"
                if automatic and on:
                    with self._auto_lock:
                        state = self.yolo.get_state()
                        if not self.settings.auto_enabled or state is None or not state.get("node_online"):
                            result = {"ok": False, "error": "auto_disabled_or_sensor_offline"}
                        elif device == "pump" and (
                            not self._pump_auto_ready() or
                            _optional_int(state.get("soil_moisture")) is None or
                            int(state["soil_moisture"]) >= 40
                        ):
                            result = {"ok": False, "error": "pump_cooldown_or_soil_not_dry"}
                        elif device == "fan" and (
                            _optional_float(state.get("temperature")) is None or
                            float(state["temperature"]) <= 32
                        ):
                            result = {"ok": False, "error": "temperature_not_high"}
                        else:
                            result = self._apply_device(device, on, source="auto")
                else:
                    result = self._apply_device(device, on, source="auto" if automatic else "rpc")
            elif method == "getStatus":
                state = self.yolo.get_state()
                result = state if state is not None else {"ok": False, "error": "yolo_offline"}
            else:
                result = {"ok": False, "error": f"unknown_method:{method}"}
        except ValueError as exc:
            result = {"ok": False, "error": str(exc)}
        except Exception as exc:  # noqa: BLE001 - always answer the RPC
            logger.warning("RPC %s failed: %s", method, exc)
            result = {"ok": False, "error": "internal_error"}

        logger.info("RPC %s -> %s", method, result)
        self.coreiot.reply_rpc(request_id, result)

    def _pump_auto_ready(self) -> bool:
        last = last_successful_auto_pump_start_ms()
        if last is None:
            return True
        elapsed = now_ms() - last
        return elapsed >= self.settings.pump_cooldown_s * 1000

    # ------------------------------------------------------------------ loop
    def step(self) -> None:
        state = self.yolo.get_state()
        if state is None:
            logger.warning("YoloUNO unreachable at %s", self.settings.yolo_base_url)
            return

        online = bool(state.get("node_online"))
        temperature = _optional_float(state.get("temperature"))
        humidity = _optional_float(state.get("humidity"))
        soil = _optional_int(state.get("soil_moisture"))
        reading = {
            "ts": now_ms(),
            "temperature": temperature,
            "humidity": humidity,
            "soil_moisture": soil,
            "fan": bool(state.get("fan")),
            "pump": bool(state.get("pump")),
            "node_online": online,
        }

        anomaly = False
        anomaly_score: float | None = None
        if online:
            self._window.append(reading)
            # Only score when the sliding window is full and measurements are complete.
            if (
                self.detector.loaded
                and len(self._window) >= ANOMALY_WINDOW
                and temperature is not None
                and humidity is not None
                and soil is not None
            ):
                anomaly, score = self.detector.score(build_features(self._window))
                anomaly_score = float(score)
        else:
            # Drop stale history so the first sample after reconnection is not
            # compared with values from before the outage.
            self._window.clear()

        insert_reading(
            ts=reading["ts"],
            temperature=temperature,
            humidity=humidity,
            soil_moisture=soil,
            fan=reading["fan"],
            pump=reading["pump"],
            node_online=online,
            anomaly=anomaly,
            anomaly_score=anomaly_score,
        )

        self._ensure_coreiot()
        if self.coreiot.connected:
            values = _build_telemetry_values(
                online=online,
                temperature=temperature,
                humidity=humidity,
                soil_moisture=soil,
                fan=reading["fan"],
                pump=reading["pump"],
                anomaly=anomaly,
                anomaly_score=anomaly_score,
                auto_enabled=self.settings.auto_enabled,
                pump_auto_ready=self._pump_auto_ready(),
                fw_version=state.get("fw_version"),
            )
            self.coreiot.publish_telemetry(values, ts_ms=reading["ts"])

        logger.info(
            "online=%s t=%s h=%s soil=%s fan=%s pump=%s anomaly=%s score=%s",
            online,
            _fmt_measurement(temperature),
            _fmt_measurement(humidity),
            _fmt_measurement(soil, 0),
            reading["fan"],
            reading["pump"],
            anomaly,
            _fmt_measurement(anomaly_score, 3),
        )

    def run(self, once: bool = False) -> None:
        logger.info(
            "Gateway starting: yolo=%s db=%s coreiot=%s",
            self.settings.yolo_base_url,
            self.settings.db_path,
            "configured" if self.settings.coreiot_configured else "NOT configured",
        )
        self._ensure_coreiot()

        try:
            while self._running:
                try:
                    self.step()
                except Exception:  # noqa: BLE001 - keep the daemon alive
                    logger.exception("Unexpected error in poll cycle")
                if once:
                    break
                time.sleep(max(0.5, float(self.settings.poll_interval_s)))
        except KeyboardInterrupt:
            logger.info("Interrupted by user")
        finally:
            self.coreiot.disconnect()
            logger.info("Gateway stopped")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smart storage gateway")
    parser.add_argument("--once", action="store_true", help="run one poll cycle and exit")
    parser.add_argument("--verbose", action="store_true", help="debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    settings = Settings.load()
    GatewayService(settings).run(once=args.once)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
