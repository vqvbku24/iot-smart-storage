"""Safety tests for the CoreIOT telemetry payload (owner: B)."""

from gateway.main import _build_telemetry_values, _optional_float


def test_offline_publishes_only_node_online():
    """An offline node must NEVER publish 0 for soil/temperature."""
    values = _build_telemetry_values(
        online=False,
        temperature=0.0,
        humidity=0.0,
        soil_moisture=0,
        fan=True,
        pump=True,
        anomaly=False,
        anomaly_score=0.0,
    )
    assert values == {"node_online": False}


def test_missing_measurements_are_omitted_when_online():
    values = _build_telemetry_values(
        online=True,
        temperature=None,
        humidity=60.0,
        soil_moisture=None,
        fan=False,
        pump=False,
        anomaly=False,
        anomaly_score=None,
    )
    assert values["humidity"] == 60.0
    assert values["fan_state"] is False
    assert values["pump_state"] is False
    assert values["node_online"] is True
    assert "temperature" not in values
    assert "soil_moisture" not in values
    assert "anomaly_score" not in values


def test_complete_online_sample_has_all_contract_keys():
    values = _build_telemetry_values(
        online=True,
        temperature=27.4,
        humidity=71.2,
        soil_moisture=52,
        fan=False,
        pump=True,
        anomaly=False,
        anomaly_score=0.12,
    )
    assert values == {
        "temperature": 27.4,
        "humidity": 71.2,
        "soil_moisture": 52,
        "fan_state": False,
        "pump_state": True,
        "node_online": True,
        "anomaly": False,
        "anomaly_score": 0.12,
    }


def test_optional_float_rejects_null_and_nan():
    assert _optional_float(None) is None
    assert _optional_float("nan") is None
    assert _optional_float("") is None
    assert _optional_float("27.5") == 27.5
