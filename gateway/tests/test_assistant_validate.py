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
