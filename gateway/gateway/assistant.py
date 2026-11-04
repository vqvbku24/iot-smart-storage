"""LLM assistant (N01, owner: B).

The LLM only *proposes* an action as JSON. The gateway validates it with
`validate_action()` and the Streamlit UI requires an explicit confirmation
before sending anything to YoloUNO.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # avoid importing config/yaml/dotenv for validate-only tests
    from .config import Settings

logger = logging.getLogger(__name__)

ALLOWED_DEVICES = ("fan", "pump")

ACTION_SCHEMA = (
    '{"answer": "<câu trả lời ngắn gọn bằng tiếng Việt>", '
    '"action": null | {"device": "fan"|"pump", "on": true|false}}'
)


def build_prompt(state: dict[str, Any], crop: str, question: str) -> str:
    """Build the full prompt: current telemetry + thresholds + user question."""
    state_view = {
        "temperature": state.get("temperature"),
        "humidity": state.get("humidity"),
        "soil_moisture": state.get("soil_moisture"),
        "fan": state.get("fan"),
        "pump": state.get("pump"),
        "node_online": state.get("node_online"),
        "anomaly": state.get("anomaly"),
        "anomaly_score": state.get("anomaly_score"),
    }
    return f"""Bạn là trợ lý bảo quản nông sản cho một hệ thống IoT.
Loại nông sản: {crop}
Số liệu hiện tại (JSON): {json.dumps(state_view, ensure_ascii=False)}

Ngưỡng tham chiếu:
- Bật bơm khi độ ẩm đất < 40 %, tắt khi >= 55 %.
- Bật quạt khi nhiệt độ > 32 °C, tắt khi <= 30 °C.
- Cảnh báo khi nhiệt độ > 38 °C hoặc AI kết luận bất thường.

Quy tắc:
1. Trả lời ngắn gọn, thực tế, bằng tiếng Việt.
2. CHỈ trả về đúng một object JSON theo schema: {ACTION_SCHEMA}
3. Chỉ đề xuất action khi thật sự cần thiết; nếu không, đặt action = null.
4. Không bịa số liệu; nếu thiếu dữ liệu hãy nói rõ.

Câu hỏi của người dùng: {question}
"""


def validate_action(action: Any) -> dict[str, Any] | None:
    """Validate an LLM-proposed action.

    Full implementation. Accepts only:
        {"device": "fan"|"pump", "on": true|false}
    Anything else (wrong device, on not a real bool, non-dict, None) -> None.
    Extra keys are ignored, but the returned dict only has device/on.
    """
    if not isinstance(action, dict):
        return None

    device = action.get("device")
    on = action.get("on")

    if device not in ALLOWED_DEVICES:
        return None
    # bool is a subclass of int, so reject 0/1 explicitly with type(on) is bool.
    if type(on) is not bool:
        return None

    return {"device": device, "on": on}


def _extract_json(text: str) -> dict[str, Any]:
    """Parse the model output, tolerating markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object in model output")
    return json.loads(cleaned[start : end + 1])


def ask(
    state: dict[str, Any],
    crop: str,
    question: str,
    settings: "Settings",
    timeout_s: float = 20.0,
) -> dict[str, Any]:
    """Ask Gemini and return {"answer", "action", "error"}.

    Skeleton: the API call is implemented, but rate-limit handling and prompt
    tuning are left for B.
    TODO(B): handle 429/quota errors with a user-friendly message, cap request
    rate, and test with ~10 sample questions (plan section 10, test #9).
    """
    if not settings.gemini_api_key or not settings.gemini_model:
        return {
            "answer": "Trợ lý chưa được cấu hình (thiếu GEMINI_API_KEY/GEMINI_MODEL trong .env).",
            "action": None,
            "error": "not_configured",
        }

    prompt = build_prompt(state, crop, question)

    try:
        # VERIFY: google-genai is the current SDK (not google-generativeai).
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config={"response_mime_type": "application/json"},
        )
        text = getattr(response, "text", "") or ""
        data = _extract_json(text)
    except Exception as exc:  # noqa: BLE001 - UI must always get a dict back
        logger.warning("Gemini call failed: %s", exc)
        return {
            "answer": "Không gọi được trợ lý AI. Kiểm tra mạng/API key rồi thử lại.",
            "action": None,
            "error": str(exc),
        }

    answer = str(data.get("answer", "")).strip()
    action = validate_action(data.get("action"))
    if data.get("action") is not None and action is None:
        logger.warning("Rejected invalid LLM action: %r", data.get("action"))

    return {"answer": answer, "action": action, "error": None}
