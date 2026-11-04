"""Anomaly detection on the gateway (T09, owner: B).

Features are the latest sensor values plus their change/range over a sliding
window. The model is an IsolationForest trained by scripts/train_anomaly.py.

Score convention (PROTOCOL.md 5.3): IsolationForest.decision_function returns
LOWER values for more anomalous samples, so `anomaly_score` is negative-ish
when something is wrong. `predict() == -1` means anomaly.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Iterable

import numpy as np

logger = logging.getLogger(__name__)

WINDOW_SIZE = 15  # ~30 s at a 2 s poll interval

FEATURE_NAMES = (
    "temperature",
    "humidity",
    "soil_moisture",
    "d_temperature",
    "d_humidity",
    "d_soil_moisture",
    "range_temperature",
    "range_humidity",
)
N_FEATURES = len(FEATURE_NAMES)


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    if not np.isfinite(result):
        return default
    return result


def build_features(window: Iterable[dict[str, Any]]) -> np.ndarray:
    """Build one feature row (shape 1 x N_FEATURES) from recent readings.

    TODO(B): add rolling std/median, time-of-day, and cross-sensor features if
    the basic set is not sensitive enough during the AI evaluation.
    """
    rows = list(window)[-WINDOW_SIZE:]
    if not rows:
        return np.zeros((1, N_FEATURES), dtype=float)

    temperature = np.array([_to_float(r.get("temperature")) for r in rows], dtype=float)
    humidity = np.array([_to_float(r.get("humidity")) for r in rows], dtype=float)
    soil = np.array([_to_float(r.get("soil_moisture")) for r in rows], dtype=float)

    features = np.array(
        [
            [
                temperature[-1],
                humidity[-1],
                soil[-1],
                temperature[-1] - temperature[0],
                humidity[-1] - humidity[0],
                soil[-1] - soil[0],
                float(temperature.max() - temperature.min()),
                float(humidity.max() - humidity.min()),
            ]
        ],
        dtype=float,
    )
    # Never feed NaN/inf to the model.
    return np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)


class AnomalyDetector:
    """Thin wrapper around a persisted IsolationForest model."""

    def __init__(self, model_path: str | Path) -> None:
        self.model_path = Path(model_path)
        self._model: Any | None = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> bool:
        """Load the joblib model. Returns False (and warns) when unavailable."""
        if not self.model_path.exists():
            logger.warning(
                "Anomaly model not found at %s; anomaly scoring disabled "
                "(run scripts/train_anomaly.py)",
                self.model_path,
            )
            return False
        try:
            # Imported lazily so this module can be used without scikit-learn.
            import joblib

            self._model = joblib.load(self.model_path)
        except Exception as exc:  # noqa: BLE001 - never crash the poll loop
            logger.warning("Cannot load anomaly model %s: %s", self.model_path, exc)
            self._model = None
            return False
        logger.info("Anomaly model loaded from %s", self.model_path)
        return True

    def score(self, features: np.ndarray) -> tuple[bool, float]:
        """Return (is_anomaly, score). No model -> (False, 0.0)."""
        if self._model is None:
            return False, 0.0

        try:
            x = np.asarray(features, dtype=float)
            if x.ndim == 1:
                x = x.reshape(1, -1)
            prediction = int(self._model.predict(x)[0])
            score = float(self._model.decision_function(x)[0])
            return prediction == -1, score
        except Exception as exc:  # noqa: BLE001
            logger.warning("Anomaly scoring failed: %s", exc)
            return False, 0.0
