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


def test_build_prompt_includes_profile_rules_and_history():
    from gateway.assistant import build_prompt

    profile = {
        "name": "Sầu riêng",
        "temp_min": 13.0,
        "temp_max": 15.0,
        "humidity_min": 85.0,
        "humidity_max": 90.0,
        "soil_moisture_min": 40.0,
        "soil_moisture_max": 55.0,
        "notes": "Tránh dưới 4°C",
    }
    history = [
        {"role": "user", "content": "Kho hiện tại thế nào?"},
        {"role": "assistant", "content": "Nhiệt độ hơi cao."},
    ]
    prompt = build_prompt(
        {"temperature": 20.0, "node_online": True},
        "Sầu riêng",
        "Vậy có nên bật quạt không?",
        profile_info=profile,
        chat_history=history,
    )
    assert "13.0 - 15.0 °C" in prompt
    assert "BẮT BUỘC đặt `action = null`" in prompt
    assert "Kho hiện tại thế nào?" in prompt
    assert "Nhiệt độ hơi cao." in prompt


def test_ask_passes_history_thinking_config_and_empty_answer_fallback(monkeypatch):
    import sys
    import types
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(gemini_api_key="test_key", gemini_model="gemini-3.5-flash")
    captured = {}

    class FakeModel:
        def generate_content(self, model, contents, config):
            captured["model"] = model
            captured["contents"] = contents
            captured["config"] = config

            class Response:
                text = '{"answer": "   ", "action": {"device": "fan", "on": true}}'

            return Response()

    class FakeClient:
        def __init__(self, *args, **kwargs):
            self.models = FakeModel()

    class FakeThinkingConfig:
        def __init__(self, thinking_budget=None):
            self.thinking_budget = thinking_budget

    class FakeGenerateContentConfig:
        def __init__(self, response_mime_type=None, thinking_config=None):
            self.response_mime_type = response_mime_type
            self.thinking_config = thinking_config

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: timeout
    fake_types.ThinkingConfig = FakeThinkingConfig
    fake_types.GenerateContentConfig = FakeGenerateContentConfig
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res = assistant.ask(
        {"temperature": 30.0},
        "Sầu riêng",
        "Bật quạt nhé",
        settings,
        chat_history=[{"role": "user", "content": "Câu trước đó"}],
    )
    assert res["error"] is None
    assert res["action"] == {"device": "fan", "on": True}
    assert "không trả về nội dung" in res["answer"]
    assert "Câu trước đó" in captured["contents"]
    assert captured["config"].thinking_config.thinking_budget == 0


@pytest.mark.parametrize(
    ("exc_msg", "expected_err"),
    [
        ("403 PERMISSION_DENIED: invalid key", "auth_error"),
        ("404 NOT_FOUND: model not found", "model_not_found"),
    ],
)
def test_ask_auth_and_model_errors(monkeypatch, exc_msg, expected_err):
    import sys
    import types
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(gemini_api_key="test_key", gemini_model="bad-model")

    class FakeErrorModel:
        def generate_content(self, *args, **kwargs):
            raise Exception(exc_msg)

    class FakeErrorClient:
        def __init__(self, *args, **kwargs):
            self.models = FakeErrorModel()

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeErrorClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert res["error"] == expected_err
    assert res["action"] is None


def test_settings_effective_gemini_api_keys_deduplicates():
    from gateway.config import Settings

    s = Settings(
        gemini_api_key="k1, k2",
        gemini_api_keys=("k2", "k3", " ", "k1"),
        gemini_model="gemini-3.5-flash",
    )
    assert s.effective_gemini_api_keys == ("k1", "k2", "k3")
    assert s.gemini_configured is True


def test_ask_rotates_key_on_429_and_sticks(monkeypatch):
    import sys
    import types
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(
        gemini_api_key="k1",
        gemini_api_keys=("k1", "k2", "k3"),
        gemini_model="gemini-3.5-flash",
    )
    calls = []

    class FakeModel:
        def __init__(self, key):
            self.key = key

        def generate_content(self, *args, **kwargs):
            calls.append(self.key)
            if self.key == "k1":
                raise Exception("429 RESOURCE_EXHAUSTED: rate limit")

            class Response:
                text = '{"answer": "Đã xoay sang key dự phòng.", "action": null}'

            return Response()

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            self.models = FakeModel(api_key)

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_key_index", 0)
    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res1 = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert res1["error"] is None
    assert calls == ["k1", "k2"]

    # Second call should start directly at sticky key k2 without retrying k1
    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    res2 = assistant.ask({}, "Sầu riêng", "Câu 2", settings)
    assert res2["error"] is None
    assert calls == ["k1", "k2", "k2"]


def test_ask_all_keys_quota_exceeded(monkeypatch):
    import sys
    import types
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(
        gemini_api_key="k1",
        gemini_api_keys=("k1", "k2", "k3"),
        gemini_model="gemini-3.5-flash",
    )
    calls = []

    class FakeErrorModel:
        def __init__(self, key):
            self.key = key

        def generate_content(self, *args, **kwargs):
            calls.append(self.key)
            raise Exception("429 RESOURCE_EXHAUSTED: quota exceeded")

    class FakeErrorClient:
        def __init__(self, api_key, **kwargs):
            self.models = FakeErrorModel(api_key)

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeErrorClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_key_index", 0)
    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert calls == ["k1", "k2", "k3"]
    assert res["error"] == "quota_exceeded"
    assert "tất cả key" in res["answer"]


def test_ask_rotates_key_on_auth_error(monkeypatch):
    import sys
    import types
    from gateway import assistant
    from gateway.config import Settings

    settings = Settings(
        gemini_api_key="bad_k1",
        gemini_api_keys=("bad_k1", "good_k2"),
        gemini_model="gemini-3.5-flash",
    )
    calls = []

    class FakeModel:
        def __init__(self, key):
            self.key = key

        def generate_content(self, *args, **kwargs):
            calls.append(self.key)
            if self.key == "bad_k1":
                raise Exception("403 API_KEY_INVALID")

            class Response:
                text = '{"answer": "OK với key 2", "action": null}'

            return Response()

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            self.models = FakeModel(api_key)

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeClient
    fake_types = types.ModuleType("google.genai.types")
    fake_types.HttpOptions = lambda timeout: None
    fake_genai.types = fake_types

    monkeypatch.setattr(assistant, "_key_index", 0)
    monkeypatch.setattr(assistant, "_last_call_ts", -10.0)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    res = assistant.ask({}, "Sầu riêng", "Câu 1", settings)
    assert calls == ["bad_k1", "good_k2"]
    assert res["error"] is None
    assert res["answer"] == "OK với key 2"

