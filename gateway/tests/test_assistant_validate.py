"""Full tests for the LLM action validator (owner: B)."""

import pytest

from gateway.assistant import validate_action


@pytest.mark.parametrize(
    "action",
    [
        {"device": "fan", "on": True},
        {"device": "fan", "on": False},
        {"device": "pump", "on": True},
        {"device": "pump", "on": False},
    ],
)
def test_accepts_valid_actions(action):
    assert validate_action(action) == action


@pytest.mark.parametrize(
    "action",
    [
        None,
        {},
        "fan",
        ["fan", True],
        {"device": "light", "on": True},
        {"device": "FAN", "on": True},
        {"device": None, "on": True},
        {"device": "fan"},                      # missing on
        {"device": "fan", "on": 1},             # int is not a real bool
        {"device": "fan", "on": 0},
        {"device": "fan", "on": "true"},        # string is not a bool
        {"on": True},                           # missing device
    ],
)
def test_rejects_invalid_actions(action):
    assert validate_action(action) is None


def test_extra_keys_are_ignored():
    result = validate_action(
        {"device": "pump", "on": True, "reason": "soil too dry", "confidence": 0.9}
    )
    assert result == {"device": "pump", "on": True}


def test_ask_not_configured():
    from gateway.assistant import ask
    from gateway.config import Settings

    settings = Settings(gemini_api_key="", gemini_model="")
    res = ask({}, "Sầu riêng", "Nhiệt độ bao nhiêu thì tốt?", settings)
    assert res["error"] == "not_configured"
    assert res["action"] is None


def test_ask_rate_limited_local(monkeypatch):
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(gemini_api_key="test_key", gemini_model="test_model")

    # Mock genai client inside assistant.ask
    class FakeModel:
        def generate_content(self, *args, **kwargs):
            class Response:
                text = '{"answer": "Tốt", "action": null}'
            return Response()

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.models = FakeModel()

    import types
    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    # Patch google.genai import
    import sys
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    # First call succeeds
    res1 = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert res1["error"] is None

    # Immediate second call is rate-limited
    res2 = assistant.ask({}, "Sầu riêng", "Câu 2", settings)
    assert res2["error"] == "rate_limited_local"
    assert "quá nhanh" in res2["answer"]


def test_ask_quota_exceeded(monkeypatch):
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(gemini_api_key="test_key", gemini_model="test_model")

    class FakeErrorModel:
        def generate_content(self, *args, **kwargs):
            raise Exception("429 RESOURCE_EXHAUSTED: Quota exceeded for model")

    class FakeErrorClient:
        def __init__(self, *args, **kwargs):
            self.models = FakeErrorModel()

    import types
    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeErrorClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    import sys
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert res["error"] == "quota_exceeded"
    assert "hết hạn mức" in res["answer"]

