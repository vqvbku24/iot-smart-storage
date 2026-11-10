"""Unit tests for CoreIOT MQTT client (T08, owner: B)."""

import json
import time
from unittest.mock import MagicMock, patch

from gateway.coreiot_client import CoreIotClient


def test_coreiot_client_init_and_not_configured():
    client = CoreIotClient(host="", port=1883, token="")
    assert client.connect() is False
    assert client.connected is False


def test_coreiot_publish_telemetry_when_disconnected():
    client = CoreIotClient(host="localhost", port=1883, token="dummy_token")
    # Not connected -> dropping publish
    result = client.publish_telemetry({"temperature": 25.0}, ts_ms=1000)
    assert result is False


def test_coreiot_publish_telemetry_when_connected():
    client = CoreIotClient(host="localhost", port=1883, token="dummy_token")
    client._connected = True
    client._client = MagicMock()
    client._client.publish.return_value = MagicMock(rc=0)

    result = client.publish_telemetry({"temperature": 25.0, "fan_state": False}, ts_ms=123456)
    assert result is True
    client._client.publish.assert_called_once()
    args, kwargs = client._client.publish.call_args
    topic, payload = args
    assert topic == "v1/devices/me/telemetry"
    data = json.loads(payload)
    assert data["ts"] == 123456
    assert data["values"]["temperature"] == 25.0


def test_coreiot_rpc_dispatch_to_worker():
    client = CoreIotClient(host="localhost", port=1883, token="dummy_token")
    received_rpc = []

    def mock_rpc_handler(method, params, request_id):
        received_rpc.append((method, params, request_id))

    client.set_rpc_handler(mock_rpc_handler)

    # Simulate incoming MQTT RPC request
    class FakeMsg:
        topic = "v1/devices/me/rpc/request/42"
        payload = b'{"method": "setFan", "params": true}'

    client._on_message(client._client, None, FakeMsg())

    # Wait briefly for worker thread to process
    time.sleep(0.1)

    assert len(received_rpc) == 1
    method, params, request_id = received_rpc[0]
    assert method == "setFan"
    assert params is True
    assert request_id == "42"

    client.disconnect()


def test_coreiot_reply_rpc():
    client = CoreIotClient(host="localhost", port=1883, token="dummy_token")
    client._connected = True
    client._client = MagicMock()
    client._client.publish.return_value = MagicMock(rc=0)

    result = client.reply_rpc("42", {"ok": True, "fan": True})
    assert result is True
    args, kwargs = client._client.publish.call_args
    topic, payload = args
    assert topic == "v1/devices/me/rpc/response/42"
    assert json.loads(payload) == {"ok": True, "fan": True}

