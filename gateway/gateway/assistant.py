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
_key_index = 0


def _get_api_keys(settings: "Settings") -> tuple[str, ...]:
    """Return ordered, deduplicated Gemini API keys from settings."""
    effective = getattr(settings, "effective_gemini_api_keys", None)
    if effective:
        return tuple(effective)
    raw = getattr(settings, "gemini_api_key", "") or ""
    return tuple(k.strip() for k in raw.split(",") if k.strip())


def _classify_error(exc: Exception) -> str:
    """Map a Gemini/network exception into an internal error category."""
    text_exc = str(exc)
    lower_exc = text_exc.lower()
    if "429" in text_exc or "resource_exhausted" in lower_exc or "quota" in lower_exc:
        return "quota_exceeded"
    if (
        "401" in text_exc
        or "403" in text_exc
        or "api_key_invalid" in lower_exc
        or "permission_denied" in lower_exc
    ):
        return "auth_error"
    if "404" in text_exc or "not_found" in lower_exc:
        return "model_not_found"
    if "timeout" in lower_exc or "timed out" in lower_exc:
        return "timeout"
    return "other"

ACTION_SCHEMA = (
    '{"answer": "<câu trả lời ngắn gọn bằng tiếng Việt>", '
    '"action": null | {"device": "fan"|"pump", "on": true|false}}'
)


def build_prompt(
    state: dict[str, Any],
    crop: str,
    question: str,
    profile_info: dict[str, Any] | None = None,
    chat_history: list[dict[str, Any]] | None = None,
) -> str:
    """Build the full prompt: current telemetry + thresholds/profiles + history + question."""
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

    history_block = ""
    if chat_history:
        recent_lines: list[str] = []
        for msg in chat_history[-6:]:
            role = "Người dùng" if msg.get("role") == "user" else "Trợ lý"
            content = str(msg.get("content", "")).strip()
            if content:
                recent_lines.append(f"- {role}: {content}")
        if recent_lines:
            history_block = "\nLịch sử hội thoại gần đây:\n" + "\n".join(recent_lines) + "\n"

    return f"""Bạn là chuyên gia nông nghiệp và trợ lý thông minh cho kho bảo quản nông sản ({crop}).
Số liệu cảm biến thời gian thực (JSON): {json.dumps(state_view, ensure_ascii=False)}
{crop_context}{history_block}
Ngưỡng vận hành thiết bị cơ bản:
- Bật bơm khi độ ẩm thiếu hụt, tắt khi đã đạt ngưỡng ẩm.
- Bật quạt khi nhiệt độ phòng bảo quản cao hơn ngưỡng an toàn, tắt khi nhiệt độ đã hạ về mức mát.
- Cảnh báo khi nhiệt độ bất thường hoặc AI gắn cờ anomaly = true.

Quy tắc:
1. Trả lời ngắn gọn, thực tế, bằng tiếng Việt.
2. CHỈ trả về đúng một object JSON theo schema: {ACTION_SCHEMA}
3. Chỉ đề xuất action (`fan` hoặc `pump`) khi người dùng yêu cầu điều khiển `fan`/`pump` HOẶC hỏi tư vấn/đánh giá tình trạng kho mà thông số thực tế đang vượt ngưỡng cần can thiệp. Nếu không, đặt `action = null`.
4. Nếu người dùng yêu cầu thiết bị không được hỗ trợ (ví dụ: đèn, cửa, điều hoà...), hỏi chủ đề ngoài phạm vi bảo quản nông sản, hoặc `node_online` là `false`/thiếu số liệu đo, hãy giải thích rõ và BẮT BUỘC đặt `action = null` (không tự ý đề xuất `fan`/`pump` thay thế).
5. Không tự ý khẳng định "đã bật/tắt" hay "hệ thống sẽ tự bật/tắt"; nếu có `action`, chỉ nói "đề xuất bật/tắt..., vui lòng bấm Xác nhận".
6. Không bịa số liệu; nếu thiếu dữ liệu hãy nói rõ.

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
    timeout_s: float = 30.0,
    chat_history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Ask Gemini and return {"answer", "action", "error"}.

    Rotates across configured Gemini API keys automatically on quota (429) or
    auth (401/403) errors using a sticky active-key pointer.
    """
    global _last_call_ts, _key_index

    api_keys = _get_api_keys(settings)
    if not api_keys or not settings.gemini_model:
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

    prompt = build_prompt(state, crop, question, profile_info, chat_history=chat_history)

    # VERIFY: google-genai is the current SDK (not google-generativeai).
    from google import genai
    from google.genai import types

    if hasattr(types, "GenerateContentConfig") and hasattr(types, "ThinkingConfig"):
        gen_config: Any = types.GenerateContentConfig(
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
    else:
        gen_config = {"response_mime_type": "application/json"}

    data: dict[str, Any] | None = None
    start_idx = _key_index % len(api_keys)
    for offset in range(len(api_keys)):
        idx = (start_idx + offset) % len(api_keys)
        current_key = api_keys[idx]
        try:
            client = genai.Client(
                api_key=current_key,
                http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
            )
            try:
                response = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=prompt,
                    config=gen_config,
                )
            except Exception as cfg_exc:
                if not isinstance(gen_config, dict) and "thinking" in str(cfg_exc).lower():
                    response = client.models.generate_content(
                        model=settings.gemini_model,
                        contents=prompt,
                        config={"response_mime_type": "application/json"},
                    )
                else:
                    raise

            text = getattr(response, "text", "") or ""
            data = _extract_json(text)
            _key_index = idx
            break
        except Exception as exc:  # noqa: BLE001 - UI must always get a dict back
            err_kind = _classify_error(exc)
            if err_kind in ("quota_exceeded", "auth_error") and offset + 1 < len(api_keys):
                logger.warning(
                    "Gemini key #%d/%d failed (%s); rotating to next key",
                    idx + 1,
                    len(api_keys),
                    err_kind,
                )
                _key_index = (idx + 1) % len(api_keys)
                continue

            logger.warning("Gemini call failed on key #%d/%d: %s", idx + 1, len(api_keys), exc)
            if err_kind == "quota_exceeded":
                return {
                    "answer": "Trợ lý AI đã hết hạn mức gọi API tạm thời trên tất cả key. Vui lòng thử lại sau ít phút.",
                    "action": None,
                    "error": "quota_exceeded",
                }
            if err_kind == "auth_error":
                return {
                    "answer": "API key Gemini không hợp lệ hoặc không có quyền truy cập. Kiểm tra GEMINI_API_KEY/GEMINI_API_KEYS trong gateway/.env.",
                    "action": None,
                    "error": "auth_error",
                }
            if err_kind == "model_not_found":
                return {
                    "answer": f"Không tìm thấy model `{settings.gemini_model}`. Kiểm tra GEMINI_MODEL trong gateway/.env.",
                    "action": None,
                    "error": "model_not_found",
                }
            if err_kind == "timeout":
                return {
                    "answer": "Trợ lý AI phản hồi quá thời gian chờ. Vui lòng thử lại.",
                    "action": None,
                    "error": "timeout",
                }
            return {
                "answer": "Không gọi được trợ lý AI. Kiểm tra mạng/API key rồi thử lại.",
                "action": None,
                "error": str(exc),
            }

    assert data is not None
    answer = str(data.get("answer", "")).strip()
    if not answer:
        answer = "Trợ lý không trả về nội dung. Vui lòng thử lại."
    action = validate_action(data.get("action"))
    if data.get("action") is not None and action is None:
        logger.warning("Rejected invalid LLM action: %r", data.get("action"))

    return {"answer": answer, "action": action, "error": None}
