"""Settings loaded from gateway/.env and gateway/config/thresholds.yaml.

Full implementation (owner: B). Importing this module does not require a .env
file; call Settings.load() explicitly.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

GATEWAY_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = GATEWAY_ROOT / ".env"
DEFAULT_THRESHOLDS_FILE = GATEWAY_ROOT / "config" / "thresholds.yaml"
DEFAULT_CROP_PROFILES_FILE = GATEWAY_ROOT / "config" / "crop_profiles.yaml"
DEFAULT_DB_PATH = GATEWAY_ROOT / "data" / "gateway.db"
DEFAULT_MODEL_PATH = GATEWAY_ROOT / "models" / "anomaly.joblib"


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _parse_api_keys(*raw_values: str) -> tuple[str, ...]:
    """Split comma-separated keys, strip whitespace, and deduplicate in order."""
    seen: dict[str, None] = {}
    for raw in raw_values:
        if not raw:
            continue
        for part in str(raw).split(","):
            key = part.strip()
            if key and key not in seen:
                seen[key] = None
    return tuple(seen.keys())


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid integer for %s=%r, using %s", name, raw, default)
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("Invalid float for %s=%r, using %s", name, raw, default)
        return default


def _resolve_path(raw: str, default: Path) -> Path:
    """Resolve relative paths against the gateway/ folder (not the CWD)."""
    path = Path(raw) if raw else default
    if not path.is_absolute():
        path = GATEWAY_ROOT / path
    return path.resolve()


def load_thresholds(path: Path | None = None) -> dict[str, Any]:
    """Read thresholds.yaml. Missing/invalid file returns an empty dict."""
    thresholds_path = Path(path) if path else DEFAULT_THRESHOLDS_FILE
    if not thresholds_path.exists():
        logger.warning("Thresholds file not found: %s", thresholds_path)
        return {}
    try:
        with thresholds_path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError) as exc:
        logger.warning("Cannot read thresholds file %s: %s", thresholds_path, exc)
        return {}
    if not isinstance(data, dict):
        logger.warning("Thresholds file %s must contain a mapping", thresholds_path)
        return {}
    return data


def load_crop_profiles(path: Path | None = None) -> dict[str, Any]:
    """Read crop_profiles.yaml. Missing/invalid file returns an empty dict."""
    profiles_path = Path(path) if path else DEFAULT_CROP_PROFILES_FILE
    if not profiles_path.exists():
        return {}
    try:
        with profiles_path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError) as exc:
        logger.warning("Cannot read crop profiles file %s: %s", profiles_path, exc)
        return {}
    if not isinstance(data, dict):
        return {}
    return data.get("profiles", data)


@dataclass(frozen=True)
class Settings:
    """Runtime configuration for the gateway process and the Streamlit UI."""

    coreiot_host: str = ""
    coreiot_port: int = 1883
    coreiot_gateway_token: str = ""
    yolo_base_url: str = "http://127.0.0.1:8080"
    yolo_api_key: str = ""
    poll_interval_s: float = 2.0
    gemini_api_key: str = ""
    gemini_api_keys: tuple[str, ...] = ()
    gemini_model: str = ""
    db_path: Path = DEFAULT_DB_PATH
    anomaly_model_path: Path = DEFAULT_MODEL_PATH
    thresholds: dict[str, Any] = field(default_factory=dict)
    data_source: str = "realtime"
    crop_profile: str = "sau_rieng"
    crop_profiles: dict[str, Any] = field(default_factory=dict)
    auto_enabled: bool = False
    pump_cooldown_s: int = 180

    @classmethod
    def load(
        cls,
        env_file: str | Path | None = None,
        thresholds_file: str | Path | None = None,
        crop_profiles_file: str | Path | None = None,
    ) -> "Settings":
        """Load .env (if present), thresholds.yaml and crop_profiles.yaml."""
        env_path = Path(env_file) if env_file else DEFAULT_ENV_FILE
        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=True)
        else:
            logger.warning("No .env file at %s, using environment/defaults", env_path)

        thresholds = load_thresholds(
            Path(thresholds_file) if thresholds_file else DEFAULT_THRESHOLDS_FILE
        )
        crop_profiles = load_crop_profiles(
            Path(crop_profiles_file) if crop_profiles_file else DEFAULT_CROP_PROFILES_FILE
        )
        all_keys = _parse_api_keys(_env("GEMINI_API_KEY"), _env("GEMINI_API_KEYS"))

        return cls(
            coreiot_host=_env("COREIOT_HOST"),
            coreiot_port=_env_int("COREIOT_PORT", 1883),
            coreiot_gateway_token=_env("COREIOT_GATEWAY_TOKEN"),
            yolo_base_url=_env("YOLO_BASE_URL", "http://127.0.0.1:8080"),
            yolo_api_key=_env("YOLO_API_KEY"),
            poll_interval_s=_env_float("POLL_INTERVAL_S", 2.0),
            gemini_api_key=all_keys[0] if all_keys else "",
            gemini_api_keys=all_keys,
            gemini_model=_env("GEMINI_MODEL"),
            db_path=_resolve_path(_env("DB_PATH"), DEFAULT_DB_PATH),
            anomaly_model_path=_resolve_path(
                _env("ANOMALY_MODEL_PATH"), DEFAULT_MODEL_PATH
            ),
            thresholds=thresholds,
            data_source=_env("DATA_SOURCE", "realtime").lower(),
            crop_profile=_env("CROP_PROFILE", "sau_rieng"),
            crop_profiles=crop_profiles,
            auto_enabled=_env("AUTO_ENABLED", "false").lower() == "true",
            pump_cooldown_s=max(180, _env_int("PUMP_COOLDOWN_S", 180)),
        )

    @property
    def coreiot_configured(self) -> bool:
        """True when host and gateway token are both present."""
        return bool(self.coreiot_host and self.coreiot_gateway_token)

    @property
    def effective_gemini_api_keys(self) -> tuple[str, ...]:
        """Deduplicated Gemini API keys from both gemini_api_key and gemini_api_keys."""
        return _parse_api_keys(self.gemini_api_key, *self.gemini_api_keys)

    @property
    def gemini_configured(self) -> bool:
        return bool(self.effective_gemini_api_keys and self.gemini_model)
