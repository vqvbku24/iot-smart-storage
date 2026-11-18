"""Safety tests for automatic RPC gating and persisted pump cooldown."""

import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

from gateway.main import GatewayService
from gateway.store import init_db


def _service(tmp_path, *, auto_enabled):
    init_db(tmp_path / "gateway.db")
    service = GatewayService.__new__(GatewayService)
    service.settings = SimpleNamespace(auto_enabled=auto_enabled, pump_cooldown_s=180)
    service.yolo = MagicMock()
    service.yolo.get_state.return_value = {
        "node_online": True,
        "soil_moisture": 0,
        "temperature": 35.0,
    }
    service.yolo.send_cmd.return_value = {"ok": True}
    service.coreiot = MagicMock()
    service._auto_lock = threading.Lock()
    return service


def test_automatic_pump_on_is_blocked_when_auto_disabled(tmp_path):
    service = _service(tmp_path, auto_enabled=False)
    service.handle_rpc("setPump", {"value": True, "source": "auto"}, "1")
    service.yolo.send_cmd.assert_not_called()
    reply = service.coreiot.reply_rpc.call_args.args[1]
    assert reply == {"ok": False, "error": "auto_disabled_or_sensor_offline"}


def test_manual_rpc_still_works_when_auto_disabled(tmp_path):
    service = _service(tmp_path, auto_enabled=False)
    service.handle_rpc("setPump", True, "2")
    service.yolo.send_cmd.assert_called_once_with("pump", True)


def test_second_automatic_pump_start_is_blocked_by_cooldown(tmp_path):
    service = _service(tmp_path, auto_enabled=True)
    params = {"value": True, "source": "auto"}
    service.handle_rpc("setPump", params, "3")
    service.handle_rpc("setPump", params, "4")
    service.yolo.send_cmd.assert_called_once_with("pump", True)
    reply = service.coreiot.reply_rpc.call_args.args[1]
    assert reply == {"ok": False, "error": "pump_cooldown_or_soil_not_dry"}


def test_off_command_is_allowed_when_auto_disabled(tmp_path):
    service = _service(tmp_path, auto_enabled=False)
    service.handle_rpc("setPump", {"value": False, "source": "auto"}, "5")
    service.yolo.send_cmd.assert_called_once_with("pump", False)
