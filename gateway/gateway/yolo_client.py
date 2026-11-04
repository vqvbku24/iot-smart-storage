"""HTTP client for the YoloUNO local API (T08).

Full implementation. Contract: docs/PROTOCOL.md section 5.2.
"""

from __future__ import annotations

import logging
import time
from typing import Any

import requests

logger = logging.getLogger(__name__)

VALID_DEVICES = ("fan", "pump")


class YoloClient:
    """Small retrying client for GET /api/state and POST /api/cmd."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 3.0,
        retries: int = 1,
        retry_delay_s: float = 0.3,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.retries = max(0, int(retries))
        self.retry_delay_s = retry_delay_s
        self._session = requests.Session()
        self._session.headers.update({"X-API-Key": self.api_key})

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """Send a request with a simple retry. Returns parsed JSON or None."""
        url = f"{self.base_url}{path}"
        last_error: Exception | None = None

        for attempt in range(self.retries + 1):
            try:
                response = self._session.request(
                    method,
                    url,
                    json=json_body,
                    timeout=self.timeout,
                )
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    logger.warning("Unexpected JSON from %s: %r", url, data)
                    return None
                return data
            except (requests.RequestException, ValueError) as exc:
                last_error = exc
                if attempt < self.retries:
                    time.sleep(self.retry_delay_s)

        logger.warning("%s %s failed: %s", method, url, last_error)
        return None

    def get_state(self) -> dict[str, Any] | None:
        """GET /api/state. Returns None on network/parse error."""
        return self._request("GET", "/api/state")

    def send_cmd(self, device: str, on: bool) -> dict[str, Any]:
        """POST /api/cmd with the X-API-Key header.

        Returns the parsed body, or ``{"ok": False, "error": ...}`` on failure.
        Raises ValueError for a device/flag outside the contract.
        """
        if device not in VALID_DEVICES:
            raise ValueError(f"device must be one of {VALID_DEVICES}, got {device!r}")
        if not isinstance(on, bool):
            raise ValueError(f"on must be a bool, got {type(on).__name__}")

        result = self._request(
            "POST", "/api/cmd", json_body={"device": device, "on": on}
        )
        if result is None:
            return {"ok": False, "error": "request_failed"}
        return result
