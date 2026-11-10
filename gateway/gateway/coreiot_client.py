"""CoreIOT MQTT client (T08, owner: B).

Uses paho-mqtt 2.x CallbackAPIVersion.VERSION2.
Topics (PROTOCOL.md 5.3 / 5.4):

    publish  v1/devices/me/telemetry
    request  v1/devices/me/rpc/request/+
    response v1/devices/me/rpc/response/<id>

Username = device access token, password = empty (CoreIOT convention).
"""

from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)

TELEMETRY_TOPIC = "v1/devices/me/telemetry"
RPC_REQUEST_TOPIC = "v1/devices/me/rpc/request/+"
RPC_RESPONSE_PREFIX = "v1/devices/me/rpc/response/"

RpcHandler = Callable[[str, Any, str], None]


def now_ms() -> int:
    return int(time.time() * 1000)


class CoreIotClient:
    """MQTT connection to the `gh-gateway` CoreIOT device."""

    def __init__(
        self,
        host: str,
        port: int,
        token: str,
        client_id: str = "gh-gateway",
        keepalive: int = 30,
    ) -> None:
        self.host = host
        self.port = int(port)
        self.token = token
        self.keepalive = keepalive
        self._connected = False
        self._rpc_handler: RpcHandler | None = None
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="coreiot-rpc")

        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            clean_session=True,
        )
        self._client.username_pw_set(token, "")
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

    # ------------------------------------------------------------------ setup
    @property
    def connected(self) -> bool:
        return self._connected

    def connect(self) -> bool:
        """Start the background network loop. Returns False without config."""
        if not self.host or not self.token:
            logger.warning(
                "CoreIOT is not configured (COREIOT_HOST/COREIOT_GATEWAY_TOKEN): "
                "telemetry and RPC are disabled"
            )
            return False

        try:
            self._client.connect_async(self.host, self.port, self.keepalive)
            self._client.loop_start()
        except Exception as exc:  # noqa: BLE001 - must not crash the gateway
            logger.warning("Cannot start CoreIOT MQTT client: %s", exc)
            return False

        logger.info("Connecting to CoreIOT at %s:%s", self.host, self.port)
        return True

    def disconnect(self) -> None:
        try:
            self._client.disconnect()
        finally:
            self._client.loop_stop()
            self._executor.shutdown(wait=False)
            self._connected = False

    # -------------------------------------------------------------- callbacks
    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        failed = bool(getattr(reason_code, "is_failure", False))
        if failed:
            logger.warning("CoreIOT connection refused: %s", reason_code)
            return
        self._connected = True
        logger.info("Connected to CoreIOT, subscribing to RPC requests")
        client.subscribe(RPC_REQUEST_TOPIC, qos=1)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self._connected = False
        logger.warning("CoreIOT disconnected (%s), paho will retry", reason_code)

    def _on_message(self, client, userdata, msg: mqtt.MQTTMessage) -> None:
        topic = msg.topic
        if not topic.startswith(RPC_RESPONSE_PREFIX) and "/rpc/request/" not in topic:
            return

        request_id = topic.rsplit("/", 1)[-1]
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.warning("Bad RPC payload on %s: %s", topic, exc)
            return

        method = payload.get("method")
        params = payload.get("params")
        if not isinstance(method, str):
            logger.warning("RPC without method: %r", payload)
            return

        if self._rpc_handler is None:
            logger.warning("No RPC handler registered, ignoring %s", method)
            return

        # Dispatch to worker thread to avoid blocking paho's network thread
        self._executor.submit(self._dispatch_rpc, method, params, request_id)

    def _dispatch_rpc(self, method: str, params: Any, request_id: str) -> None:
        if self._rpc_handler is None:
            return
        try:
            self._rpc_handler(method, params, request_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("RPC handler failed for %s: %s", method, exc)

    # ------------------------------------------------------------------- API
    def set_rpc_handler(self, callback: RpcHandler) -> None:
        """Register callback(method, params, request_id)."""
        self._rpc_handler = callback

    def publish_telemetry(
        self,
        values: dict[str, Any],
        ts_ms: int | None = None,
    ) -> bool:
        """Publish {"ts": <ms>, "values": {...}} to v1/devices/me/telemetry."""
        payload = {"ts": int(ts_ms if ts_ms is not None else now_ms()), "values": values}
        return self._publish(TELEMETRY_TOPIC, payload)

    def reply_rpc(self, request_id: str, payload: Any) -> bool:
        """Answer a two-way RPC at v1/devices/me/rpc/response/<id>."""
        return self._publish(f"{RPC_RESPONSE_PREFIX}{request_id}", payload)

    def _publish(self, topic: str, payload: Any) -> bool:
        if not self._connected:
            logger.debug("CoreIOT offline, dropping publish to %s", topic)
            return False
        try:
            body = json.dumps(payload, ensure_ascii=False)
            info = self._client.publish(topic, body, qos=1)
        except (TypeError, ValueError) as exc:
            logger.warning("Cannot serialize MQTT payload for %s: %s", topic, exc)
            return False
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.warning("MQTT publish to %s failed: rc=%s", topic, info.rc)
            return False
        return True
