"""Tests for YoloClient using a fake requests session (no real network)."""

import requests
import pytest

from gateway.yolo_client import YoloClient


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


def test_get_state_uses_contract_path_and_api_key(monkeypatch):
    client = YoloClient("http://mock:8080", "secret-key")
    calls = []

    def fake_request(method, url, json=None, timeout=None):
        calls.append({"method": method, "url": url, "json": json, "timeout": timeout})
        return FakeResponse({"temperature": 27.4, "humidity": 71.2})

    monkeypatch.setattr(client._session, "request", fake_request)

    state = client.get_state()

    assert state == {"temperature": 27.4, "humidity": 71.2}
    assert calls[0]["method"] == "GET"
    assert calls[0]["url"] == "http://mock:8080/api/state"
    assert client._session.headers["X-API-Key"] == "secret-key"


def test_send_cmd_sends_device_and_on(monkeypatch):
    client = YoloClient("http://mock", "k")
    calls = []

    def fake_request(method, url, json=None, timeout=None):
        calls.append((method, url, json))
        return FakeResponse({"ok": True, "fan": True, "pump": False})

    monkeypatch.setattr(client._session, "request", fake_request)

    result = client.send_cmd("fan", True)

    assert result == {"ok": True, "fan": True, "pump": False}
    assert calls == [("POST", "http://mock/api/cmd", {"device": "fan", "on": True})]


def test_invalid_device_or_flag_raises():
    client = YoloClient("http://mock", "k")
    with pytest.raises(ValueError):
        client.send_cmd("light", True)
    with pytest.raises(ValueError):
        client.send_cmd("fan", 1)


def test_retry_then_success(monkeypatch):
    client = YoloClient("http://mock", "k", retries=1, retry_delay_s=0)
    attempts = {"count": 0}

    def fake_request(method, url, json=None, timeout=None):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise requests.ConnectionError("boom")
        return FakeResponse({"temperature": 25.0})

    monkeypatch.setattr(client._session, "request", fake_request)

    assert client.get_state() == {"temperature": 25.0}
    assert attempts["count"] == 2


def test_unreachable_returns_none_and_error_dict(monkeypatch):
    client = YoloClient("http://mock", "k", retries=0)

    def fake_request(*args, **kwargs):
        raise requests.ConnectionError("no route")

    monkeypatch.setattr(client._session, "request", fake_request)

    assert client.get_state() is None
    assert client.send_cmd("pump", False) == {"ok": False, "error": "request_failed"}
