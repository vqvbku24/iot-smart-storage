"""Tests for build_features() (owner: B)."""

import numpy as np

from gateway.anomaly import FEATURE_NAMES, N_FEATURES, build_features


def _row(t, h, soil):
    return {"temperature": t, "humidity": h, "soil_moisture": soil}


def test_empty_window_returns_zeros():
    features = build_features([])
    assert features.shape == (1, N_FEATURES)
    assert np.all(features == 0.0)


def test_shape_and_finite_values():
    window = [_row(27.0 + i * 0.1, 70.0 - i, 50 - i) for i in range(10)]
    features = build_features(window)
    assert features.shape == (1, len(FEATURE_NAMES))
    assert np.all(np.isfinite(features))


def test_latest_value_and_delta():
    window = [_row(27.0, 70.0, 50.0), _row(27.5, 69.0, 48.0), _row(29.0, 65.0, 44.0)]
    features = build_features(window)[0]

    index = {name: i for i, name in enumerate(FEATURE_NAMES)}
    assert features[index["temperature"]] == 29.0
    assert features[index["humidity"]] == 65.0
    assert features[index["soil_moisture"]] == 44.0
    assert np.isclose(features[index["d_temperature"]], 2.0)
    assert np.isclose(features[index["d_humidity"]], -5.0)
    assert np.isclose(features[index["d_soil_moisture"]], -6.0)
    assert np.isclose(features[index["range_temperature"]], 2.0)
    assert np.isclose(features[index["range_humidity"]], 5.0)


def test_missing_values_do_not_produce_nan():
    window = [
        {"temperature": None, "humidity": "bad", "soil_moisture": 50},
        {"temperature": 28.0, "humidity": 60.0, "soil_moisture": None},
    ]
    features = build_features(window)
    assert np.all(np.isfinite(features))


def test_window_is_capped():
    from gateway.anomaly import WINDOW_SIZE

    window = [_row(20 + i, 50, 50) for i in range(WINDOW_SIZE + 20)]
    features = build_features(window)
    index = {name: i for i, name in enumerate(FEATURE_NAMES)}
    # The last row must win, independent of the extra history.
    assert np.isclose(features[0][index["temperature"]], 20 + WINDOW_SIZE + 19)
