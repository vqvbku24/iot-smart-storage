"""LLM assistant (N01, owner: B).

The LLM only *proposes* an action as JSON. The gateway validates it with
`validate_action()` and the Streamlit UI requires an explicit confirmation
before sending anything to YoloUNO.
"""

from __future__ import annotations

import json
import logging
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # avoid importing config/yaml/dotenv for validate-only tests
    from .config import Settings

logger = logging.getLogger(__name__)

ALLOWED_DEVICES = ("fan", "pump")

MIN_INTERVAL_S = 2.0  # client-side cooldown between Gemini calls
_last_call_ts = -MIN_INTERVAL_S

ACTION_SCHEMA = (
    '{"answer": "<câu trả lời ngắn gọn bằng tiếng Việt>", '
    '"action": null | {"device": "fan"|"pump", "on": true|false}}'
)


def build_prompt(
    state: dict[str, Any],
    crop: str,
    question: str,
    profile_info: dict[str, Any] | None = None,
) -> str:
    """Build the full prompt: current telemetry + thresholds/profiles + user question."""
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

    crop_context = ""
    if profile_info:
        crop_context = f"""
Tiêu chuẩn bảo quản tối ưu cho {crop}:
- Nhiệt độ thích hợp: {profile_info.get('temp_min')} - {profile_info.get('temp_max')} °C
- Độ ẩm không khí: {profile_info.get('humidity_min')} - {profile_info.get('humidity_max')} %RH
- Độ ẩm đất/khay: {profile_info.get('soil_moisture_min')} - {profile_info.get('soil_moisture_max')} %
- Khuyến cáo chuyên môn: {profile_info.get('notes', '')}
"""

    return f"""Bạn là chuyên gia nông nghiệp và trợ lý thông minh cho kho bảo quản nông sản ({crop}).
Số liệu cảm biến thời gian thực (JSON): {json.dumps(state_view, ensure_ascii=False)}
{crop_context}
Ngưỡng vận hành thiết bị cơ bản:
- Bật bơm khi độ ẩm thiếu hụt, tắt khi đã đạt ngưỡng ẩm.
- Bật quạt khi nhiệt độ phòng bảo quản cao hơn ngưỡng an toàn, tắt khi nhiệt độ đã hạ về mức mát.
- Cảnh báo khi nhiệt độ bất thường hoặc AI gắn cờ anomaly = true.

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

    Rate limiting: calls closer than MIN_INTERVAL_S are rejected locally, and
    429/quota errors get a friendly message.
    TODO(B): test with ~10 sample questions (plan section 10, test #9).
    """
    global _last_call_ts

    if not settings.gemini_api_key or not settings.gemini_model:
        return {
            "answer": "Trợ lý chưa được cấu hình (thiếu GEMINI_API_KEY/GEMINI_MODEL trong .env).",
            "action": None,
            "error": "not_configured",
        }

    wait = MIN_INTERVAL_S - (time.monotonic() - _last_call_ts)
    if wait > 0:
        return {
            "answer": f"Bạn hỏi quá nhanh, vui lòng thử lại sau {wait:.0f} giây.",
            "action": None,
            "error": "rate_limited_local",
        }
    _last_call_ts = time.monotonic()

    profile_info = None
    if getattr(settings, "crop_profiles", None):
        for p in settings.crop_profiles.values():
            if isinstance(p, dict) and p.get("name", "").lower() == crop.lower():
                profile_info = p
                break

    prompt = build_prompt(state, crop, question, profile_info)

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
        text_exc = str(exc)
        if "429" in text_exc or "RESOURCE_EXHAUSTED" in text_exc or "quota" in text_exc.lower():
            return {
                "answer": "Trợ lý AI đã hết hạn mức gọi API tạm thời. Vui lòng thử lại sau ít phút.",
                "action": None,
                "error": "quota_exceeded",
            }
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
