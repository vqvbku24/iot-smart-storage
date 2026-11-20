"""Streamlit UI (T10 + N01, owner: B).

Run from the repository root:
    streamlit run gateway/ui/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

GATEWAY_ROOT = Path(__file__).resolve().parents[1]
# Put gateway/ on sys.path so `import gateway.*` resolves to the package
# regardless of whether streamlit is launched from the repo root or gateway/.
if str(GATEWAY_ROOT) not in sys.path:
    sys.path.insert(0, str(GATEWAY_ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from gateway.assistant import ask  # noqa: E402
from gateway.config import Settings  # noqa: E402
from gateway.store import (  # noqa: E402
    history,
    init_db,
    insert_command,
    latest,
    recent_commands,
)
from gateway.yolo_client import YoloClient  # noqa: E402

st.set_page_config(page_title="Smart Storage Gateway", page_icon="🌱", layout="wide")


def _metric_text(value, digits: int = 1, suffix: str = "") -> str:
    if value is None:
        return "—"
    try:
        return f"{float(value):.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return "—"


def _metric_int(value) -> str:
    if value is None:
        return "—"
    try:
        return f"{int(float(value))} %"
    except (TypeError, ValueError):
        return "—"


def _score_text(value) -> str:
    if value is None:
        return "score —"
    try:
        return f"score {float(value):.3f}"
    except (TypeError, ValueError):
        return "score —"

settings = Settings.load()
init_db(settings.db_path)
yolo = YoloClient(settings.yolo_base_url, settings.yolo_api_key, timeout=1.5, retries=0)
yolo_cmd = YoloClient(settings.yolo_base_url, settings.yolo_api_key, timeout=3.0, retries=1)

latest_rows = latest(1)
current = latest_rows[0] if latest_rows else {}
live_state = yolo.get_state()
yolo_live = live_state is not None
if live_state is None:
    state = dict(current)
else:
    state = dict(live_state)
    # Merge the AI verdict from SQLite into the fresh device state.
    state.setdefault("anomaly", current.get("anomaly", False))
    state.setdefault("anomaly_score", current.get("anomaly_score"))

st.title("🌱 Smart Storage Gateway")
st.caption(
    f"Nguồn: `{settings.data_source.upper()}` · YoloUNO: `{settings.yolo_base_url}` "
    f"({'live' if yolo_live else 'offline'}) · SQLite: `{settings.db_path.name}` · "
    f"AI model: {'loaded' if settings.anomaly_model_path.exists() else 'not trained'} · "
    f"Gemini: {f'`{settings.gemini_model}`' if settings.gemini_configured else 'chưa cấu hình'}"
)

tab_monitor, tab_control, tab_anomaly, tab_assistant = st.tabs(
    ["Giám sát", "Điều khiển", "Bất thường", "Trợ lý"]
)

# ---------------------------------------------------------------------------
# Tab 1: monitoring
# ---------------------------------------------------------------------------
with tab_monitor:
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Nhiệt độ", _metric_text(state.get("temperature"), 1, " °C"))
    col2.metric("Độ ẩm không khí", _metric_text(state.get("humidity"), 1, " %RH"))
    col3.metric("Độ ẩm đất", _metric_int(state.get("soil_moisture")))
    col4.metric(
        "Sensor node",
        "ONLINE" if state.get("node_online") else "OFFLINE",
        delta=f"{state.get('node_age_s', '?')} s",
        delta_color="off",
    )

    col5, col6, col7 = st.columns(3)
    col5.metric("Quạt", "ON" if state.get("fan") else "OFF")
    col6.metric("Bơm", "ON" if state.get("pump") else "OFF")
    col7.metric(
        "Bất thường",
        "CÓ" if state.get("anomaly") else "Không",
        delta=_score_text(state.get("anomaly_score")),
        delta_color="off",
    )

    st.divider()
    minutes = st.slider("Khoảng thời gian (phút)", 5, 240, 30, 5)
    rows = history(minutes=minutes)
    if not rows:
        st.info("Chưa có dữ liệu. Chạy mock YoloUNO và `python -m gateway.main` trước.")
    else:
        df = pd.DataFrame(rows)
        df["time"] = pd.to_datetime(df["ts"], unit="ms")
        for column in ("temperature", "humidity", "soil_moisture"):
            if column in df.columns:
                # Offline rows store NULL -> NaN, so charts show a gap instead of 0.
                df[column] = pd.to_numeric(df[column], errors="coerce")
        df = df.set_index("time")
        st.subheader("Nhiệt độ và độ ẩm không khí")
        st.line_chart(df[["temperature", "humidity"]])
        st.subheader("Độ ẩm đất (%)")
        st.line_chart(df[["soil_moisture"]])
        st.caption(f"{len(df)} mẫu · mới nhất {df.index[-1]}")

    st.download_button(
        "Tải CSV",
        data=pd.DataFrame(history(minutes=minutes)).to_csv(index=False).encode("utf-8"),
        file_name="readings.csv",
        mime="text/csv",
        disabled=not rows,
    )

# ---------------------------------------------------------------------------
# Tab 2: control
# ---------------------------------------------------------------------------
with tab_control:
    st.subheader("Điều khiển relay")
    st.caption("Lệnh được gửi thẳng tới YoloUNO và ghi vào bảng `commands` (source=ui).")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Quạt**")
        b1, b2 = st.columns(2)
        if b1.button("Bật quạt", key="fan_on", use_container_width=True):
            _result = yolo_cmd.send_cmd("fan", True)
            insert_command("ui", "fan", True, _result)
            st.rerun()
        if b2.button("Tắt quạt", key="fan_off", use_container_width=True):
            _result = yolo_cmd.send_cmd("fan", False)
            insert_command("ui", "fan", False, _result)
            st.rerun()
    with c2:
        st.markdown("**Bơm**")
        b3, b4 = st.columns(2)
        if b3.button("Bật bơm", key="pump_on", use_container_width=True):
            _result = yolo_cmd.send_cmd("pump", True)
            insert_command("ui", "pump", True, _result)
            st.rerun()
        if b4.button("Tắt bơm", key="pump_off", use_container_width=True):
            _result = yolo_cmd.send_cmd("pump", False)
            insert_command("ui", "pump", False, _result)
            st.rerun()

    st.caption(
        "An toàn firmware: bơm tự tắt sau PUMP_MAX_RUN_MS (mặc định 30 giây, xem config.h)."
    )

    st.divider()
    st.subheader("Lịch sử lệnh")
    commands = recent_commands(50)
    if commands:
        cmd_df = pd.DataFrame(commands)
        cmd_df["time"] = pd.to_datetime(cmd_df["ts"], unit="ms")
        st.dataframe(
            cmd_df[["time", "source", "device", "on", "result"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Chưa có lệnh nào.")

# ---------------------------------------------------------------------------
# Tab 3: anomalies
# ---------------------------------------------------------------------------
with tab_anomaly:
    st.subheader("Điểm bất thường theo thời gian")
    st.caption(
        "IsolationForest: `anomaly_score` càng thấp càng bất thường; "
        "`anomaly = true` khi model dự đoán -1."
    )
    rows = history(minutes=240)
    if not rows:
        st.info("Chưa có dữ liệu để hiển thị.")
    else:
        adf = pd.DataFrame(rows)
        adf["time"] = pd.to_datetime(adf["ts"], unit="ms")
        for column in ("anomaly_score", "temperature", "humidity", "soil_moisture"):
            if column in adf.columns:
                adf[column] = pd.to_numeric(adf[column], errors="coerce")
        adf = adf.set_index("time")
        st.line_chart(adf[["anomaly_score"]])
        flagged = adf[adf["anomaly"] == True]  # noqa: E712 - pandas boolean series
        st.write(f"Số mẫu bị gắn cờ: **{len(flagged)}** / {len(adf)}")
        if len(flagged):
            st.dataframe(
                flagged[["temperature", "humidity", "soil_moisture", "anomaly_score"]],
                use_container_width=True,
            )

    eval_summary_path = GATEWAY_ROOT / "data" / "evaluation_summary.json"
    if eval_summary_path.exists():
        st.divider()
        st.subheader("Bảng đánh giá kiểm thử mô hình AI (Kịch bản 7)")
        try:
            with eval_summary_path.open("r", encoding="utf-8") as fh:
                eval_data = json.load(fh)
            m = eval_data.get("metrics", {})
            cm = eval_data.get("confusion_matrix", {})
            st.caption(
                f"Hồ sơ đánh giá: **{eval_data.get('crop_name')}** · "
                f"Nguồn: `{eval_data.get('data_source_mode')}` · "
                f"Đã phát hiện: **{eval_data.get('anomalies_detected')}** sự kiện"
            )
            mc1, mc2, mc3, mc4 = st.columns(4)
            mc1.metric("Accuracy", f"{m.get('accuracy', 0)}%")
            mc2.metric("Precision", f"{m.get('precision', 0)}%")
            mc3.metric("Recall (Độ nhạy)", f"{m.get('recall', 0)}%")
            mc4.metric("F1-Score", f"{m.get('f1_score', 0)}%")

            sc_rows = eval_data.get("scenarios", [])
            if sc_rows:
                sc_df = pd.DataFrame(sc_rows)
                sc_df["Kết quả"] = sc_df["correct"].apply(lambda c: "✅ ĐÚNG" if c else "❌ SAI")
                sc_df["Dự đoán AI"] = sc_df["predicted"].apply(lambda p: "Bất thường" if p else "Bình thường")
                sc_df["Điểm score"] = sc_df["score"].apply(lambda s: f"{s:.4f}")
                st.dataframe(
                    sc_df[["id", "category", "description", "input", "Điểm score", "Dự đoán AI", "Kết quả"]],
                    use_container_width=True,
                    hide_index=True,
                )
        except Exception as exc:  # noqa: BLE001
            st.caption(f"Không thể đọc file đánh giá: {exc}")

# ---------------------------------------------------------------------------
# Tab 4: LLM assistant (N01)
# ---------------------------------------------------------------------------
with tab_assistant:
    st.subheader("Trợ lý bảo quản nông sản (N01)")
    st.caption("LLM chỉ đề xuất hành động; bạn phải bấm Xác nhận thì lệnh mới được gửi tới YoloUNO.")

    if settings.gemini_configured:
        if yolo_live:
            sensor_source_text = "Trực tiếp từ YoloUNO"
        elif current:
            sensor_source_text = "Dữ liệu gần nhất từ SQLite (YoloUNO offline)"
        else:
            sensor_source_text = "Chưa có dữ liệu cảm biến"
        st.success(
            f"✅ Gemini sẵn sàng · Model: `{settings.gemini_model}` "
            f"({len(settings.effective_gemini_api_keys)} API keys) · Ngữ cảnh: {sensor_source_text}"
        )
    else:
        st.error(
            "⚠️ Chưa cấu hình `GEMINI_API_KEY` hoặc `GEMINI_MODEL` trong `gateway/.env`. "
            "Chatbot tạm thời bị khoá."
        )

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []
    if "pending_action" not in st.session_state:
        st.session_state.pending_action = None

    crop_items = list(settings.crop_profiles.items()) if settings.crop_profiles else []
    crop_options = [p.get("name", k) for k, p in crop_items if isinstance(p, dict)]
    if "Khác" not in crop_options:
        crop_options.append("Khác")

    default_crop_name = (
        settings.crop_profiles.get(settings.crop_profile, {}).get("name")
        if settings.crop_profiles
        else None
    )
    default_crop_idx = crop_options.index(default_crop_name) if default_crop_name in crop_options else 0

    ctrl_col1, ctrl_col2, ctrl_col3 = st.columns([3, 1, 1])
    with ctrl_col1:
        crop = st.selectbox("Loại nông sản", crop_options, index=default_crop_idx)
    with ctrl_col2:
        st.write("")
        st.write("")
        if st.button("🔄 Làm mới số liệu", key="refresh_assistant_state", use_container_width=True):
            st.rerun()
    with ctrl_col3:
        st.write("")
        st.write("")
        if st.button("🗑️ Xoá hội thoại", key="clear_assistant_chat", use_container_width=True):
            st.session_state.chat_messages = []
            st.session_state.pending_action = None
            st.rerun()

    selected_profile = next(
        (
            p
            for p in settings.crop_profiles.values()
            if isinstance(p, dict) and p.get("name") == crop
        ),
        None,
    )
    if selected_profile:
        st.caption(
            f"Tiêu chuẩn **{crop}**: Nhiệt độ {selected_profile.get('temp_min')}–{selected_profile.get('temp_max')} °C · "
            f"Độ ẩm KK {selected_profile.get('humidity_min')}–{selected_profile.get('humidity_max')} %RH · "
            f"Độ ẩm đất {selected_profile.get('soil_moisture_min')}–{selected_profile.get('soil_moisture_max')} %"
        )

    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Nhiệt độ", _metric_text(state.get("temperature"), 1, " °C"))
    m2.metric("Độ ẩm KK", _metric_text(state.get("humidity"), 1, " %RH"))
    m3.metric("Độ ẩm đất", _metric_int(state.get("soil_moisture")))
    m4.metric("Quạt", "ON" if state.get("fan") else "OFF")
    m5.metric("Bơm", "ON" if state.get("pump") else "OFF")
    m6.metric(
        "Cảm biến / AI",
        "ONLINE" if state.get("node_online") else "OFFLINE",
        delta="Bất thường" if state.get("anomaly") else "Bình thường",
        delta_color="inverse" if state.get("anomaly") else "off",
    )

    quick_question: str | None = None
    q1, q2, q3 = st.columns(3)
    if q1.button(
        "📊 Đánh giá tình trạng kho",
        key="quick_eval",
        disabled=not settings.gemini_configured,
        use_container_width=True,
    ):
        quick_question = "Hãy đánh giá tình trạng kho hiện tại so với tiêu chuẩn bảo quản."
    if q2.button(
        "🌀 Có cần bật quạt/bơm?",
        key="quick_control",
        disabled=not settings.gemini_configured,
        use_container_width=True,
    ):
        quick_question = "Với số liệu hiện tại, có cần bật hoặc tắt quạt hay bơm không?"
    if q3.button(
        "📋 Hướng dẫn bảo quản",
        key="quick_guide",
        disabled=not settings.gemini_configured,
        use_container_width=True,
    ):
        quick_question = "Hướng dẫn ngắn gọn cách bảo quản tối ưu cho loại nông sản này."

    with st.container(height=420, border=True):
        if not st.session_state.chat_messages:
            with st.chat_message("assistant"):
                st.markdown(
                    f"Xin chào! Tôi là trợ lý bảo quản **{crop}**. "
                    "Hãy chọn một gợi ý nhanh ở trên hoặc nhập câu hỏi ở ô bên dưới."
                )
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                msg_action = msg.get("action")
                if msg_action:
                    dev_label = "Quạt" if msg_action.get("device") == "fan" else "Bơm"
                    on_label = "BẬT" if msg_action.get("on") else "TẮT"
                    st.caption(f"💡 Đề xuất: {on_label} {dev_label}")
                if msg.get("error"):
                    st.caption(f"⚠️ Mã lỗi: `{msg['error']}`")

    action = st.session_state.pending_action
    if action:
        device = action["device"]
        on = action["on"]
        dev_label = "Quạt" if device == "fan" else "Bơm"
        on_label = "BẬT" if on else "TẮT"
        offline_note = (
            ""
            if yolo_live
            else " Lưu ý: YoloUNO hiện không phản hồi trực tiếp, lệnh có thể thất bại."
        )
        st.warning(
            f"Trợ lý đề xuất: **{on_label} {dev_label}** (`{device} = {'ON' if on else 'OFF'}`). "
            f"Kiểm tra số liệu rồi xác nhận.{offline_note}"
        )
        c1, c2 = st.columns(2)
        if c1.button(
            "✅ Xác nhận thực thi",
            key="confirm_action",
            type="primary",
            use_container_width=True,
        ):
            cmd_result = yolo_cmd.send_cmd(device, on)
            insert_command("assistant", device, on, cmd_result)
            if cmd_result.get("ok"):
                outcome = f"✅ Đã thực thi thành công: **{on_label} {dev_label}**."
            else:
                reason = cmd_result.get("error", "không rõ nguyên nhân")
                outcome = f"❌ Không gửi được lệnh **{on_label} {dev_label}** (lỗi: `{reason}`)."
            st.session_state.chat_messages.append({"role": "assistant", "content": outcome})
            st.session_state.pending_action = None
            st.rerun()
        if c2.button("❌ Huỷ", key="cancel_action", use_container_width=True):
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": f"Đã huỷ đề xuất **{on_label} {dev_label}**.",
                }
            )
            st.session_state.pending_action = None
            st.rerun()

    typed_question = st.chat_input(
        "Hỏi về cách bảo quản hoặc nhờ điều chỉnh quạt/bơm...",
        disabled=not settings.gemini_configured,
        key="assistant_chat_input",
    )
    question = typed_question or quick_question
    if question:
        prior_history = list(st.session_state.chat_messages)
        st.session_state.chat_messages.append({"role": "user", "content": question})
        with st.spinner("Đang hỏi trợ lý Gemini..."):
            result = ask(state, crop, question, settings, chat_history=prior_history)
        st.session_state.chat_messages.append(
            {
                "role": "assistant",
                "content": result["answer"],
                "action": result["action"],
                "error": result["error"],
            }
        )
        st.session_state.pending_action = result["action"]
        st.rerun()

st.divider()
with st.expander("Ngưỡng tham chiếu (chỉ hiển thị, không tự điều khiển)"):
    st.json(settings.thresholds or {})
    st.caption(
        "Logic tự động nằm ở RuleChain CoreIOT (T12). "
        "Gateway không dùng các ngưỡng này để đóng relay."
    )
