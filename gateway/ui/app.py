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
yolo = YoloClient(settings.yolo_base_url, settings.yolo_api_key)

latest_rows = latest(1)
current = latest_rows[0] if latest_rows else {}
state = yolo.get_state()
if state is None:
    state = dict(current)
else:
    # Merge the AI verdict from SQLite into the fresh device state.
    state.setdefault("anomaly", current.get("anomaly", False))
    state.setdefault("anomaly_score", current.get("anomaly_score", 0.0))

st.title("🌱 Smart Storage Gateway")
st.caption(
    f"Nguồn: `{settings.data_source.upper()}` · YoloUNO: `{settings.yolo_base_url}` · "
    f"SQLite: `{settings.db_path.name}` · "
    f"AI model: {'loaded' if settings.anomaly_model_path.exists() else 'not trained'}"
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
            _result = yolo.send_cmd("fan", True)
            insert_command("ui", "fan", True, _result)
            st.rerun()
        if b2.button("Tắt quạt", key="fan_off", use_container_width=True):
            _result = yolo.send_cmd("fan", False)
            insert_command("ui", "fan", False, _result)
            st.rerun()
    with c2:
        st.markdown("**Bơm**")
        b3, b4 = st.columns(2)
        if b3.button("Bật bơm", key="pump_on", use_container_width=True):
            _result = yolo.send_cmd("pump", True)
            insert_command("ui", "pump", True, _result)
            st.rerun()
        if b4.button("Tắt bơm", key="pump_off", use_container_width=True):
            _result = yolo.send_cmd("pump", False)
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
    st.subheader("Trợ lý bảo quản nông sản")
    st.caption("LLM chỉ đề xuất; bạn phải bấm Xác nhận thì lệnh mới được gửi.")

    crop_options = [p.get("name", k) for k, p in settings.crop_profiles.items()] if settings.crop_profiles else []
    if "Khác" not in crop_options:
        crop_options.append("Khác")

    crop = st.selectbox("Loại nông sản", crop_options)

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []
    if "pending_action" not in st.session_state:
        st.session_state.pending_action = None

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("action"):
                st.caption(f"Đề xuất: {msg['action']}")

    question = st.chat_input("Hỏi về cách bảo quản hoặc nhờ điều chỉnh quạt/bơm...")
    if question:
        st.session_state.chat_messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Đang hỏi trợ lý..."):
                result = ask(state, crop, question, settings)
            st.markdown(result["answer"])
            if result["error"]:
                st.caption(f"Lỗi: {result['error']}")
        st.session_state.chat_messages.append(
            {
                "role": "assistant",
                "content": result["answer"],
                "action": result["action"],
            }
        )
        st.session_state.pending_action = result["action"]

    action = st.session_state.pending_action
    if action:
        device = action["device"]
        on = action["on"]
        st.warning(
            f"Trợ lý đề xuất: **{device} = {'ON' if on else 'OFF'}**. "
            "Kiểm tra rồi xác nhận."
        )
        c1, c2 = st.columns(2)
        if c1.button("✅ Xác nhận thực thi", key="confirm_action", use_container_width=True):
            result = yolo.send_cmd(device, on)
            insert_command("ui", device, on, result)
            st.session_state.chat_messages.append(
                {
                    "role": "assistant",
                    "content": f"Đã gửi lệnh `{device}={'on' if on else 'off'}`: {result}",
                }
            )
            st.session_state.pending_action = None
            st.rerun()
        if c2.button("Huỷ", key="cancel_action", use_container_width=True):
            st.session_state.pending_action = None
            st.rerun()

st.divider()
with st.expander("Ngưỡng tham chiếu (chỉ hiển thị, không tự điều khiển)"):
    st.json(settings.thresholds or {})
    st.caption(
        "Logic tự động nằm ở RuleChain CoreIOT (T12). "
        "Gateway không dùng các ngưỡng này để đóng relay."
    )
