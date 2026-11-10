"""Evaluate anomaly detection model with 20 deliberate scenarios (T09, owner: B).

Computes Confusion Matrix: Precision, Recall, F1-Score, False Alarm Rate.
Saves results to:
  - gateway/data/evaluation_summary.json (read by Streamlit Tab 3)
  - docs/evidence/T09/evaluation_report.md (evidence for project report)
"""

from __future__ import annotations

import json
import random
import sys
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np

GATEWAY_ROOT = Path(__file__).resolve().parents[1]
if str(GATEWAY_ROOT) not in sys.path:
    sys.path.insert(0, str(GATEWAY_ROOT))

REPO_ROOT = GATEWAY_ROOT.parent
from gateway.anomaly import WINDOW_SIZE, AnomalyDetector, build_features
from gateway.config import Settings

EVIDENCE_DIR = REPO_ROOT / "docs" / "evidence" / "T09"
SUMMARY_FILE = GATEWAY_ROOT / "data" / "evaluation_summary.json"


def generate_test_scenarios(profile: dict) -> list[dict]:
    """Generate 20 distinct deliberate anomaly scenarios and normal baseline."""
    t_center = (profile.get("temp_min", 13.0) + profile.get("temp_max", 15.0)) / 2.0
    h_center = (profile.get("humidity_min", 85.0) + profile.get("humidity_max", 90.0)) / 2.0
    s_center = (profile.get("soil_moisture_min", 40.0) + profile.get("soil_moisture_max", 55.0)) / 2.0

    scenarios = []

    # Category 1: Heat Shock / High Temperature (5 scenarios)
    scenarios.extend([
        {"id": "ANOM-01", "cat": "Sốc nhiệt", "desc": "Nhiệt độ tăng vọt lên 36.5°C do mất điều hòa", "t": 36.5, "h": h_center, "s": s_center, "label": True},
        {"id": "ANOM-02", "cat": "Sốc nhiệt", "desc": "Nhiệt độ phòng tăng vọt lên 32.0°C", "t": 32.0, "h": h_center, "s": s_center, "label": True},
        {"id": "ANOM-03", "cat": "Sốc nhiệt", "desc": "Gió nóng thổi qua đẩy nhiệt độ lên 28.5°C", "t": 28.5, "h": h_center, "s": s_center, "label": True},
        {"id": "ANOM-04", "cat": "Sốc nhiệt", "desc": "Đốt đèn sưởi tăng nhiệt đột ngột lên 34.0°C", "t": 34.0, "h": h_center - 10, "s": s_center, "label": True},
        {"id": "ANOM-05", "cat": "Sốc nhiệt", "desc": "Cực nhiệt: buồng bảo quản tăng lên 39.0°C", "t": 39.0, "h": h_center - 15, "s": s_center, "label": True},
    ])

    # Category 2: Overwatering / Humidity Spikes (5 scenarios)
    scenarios.extend([
        {"id": "ANOM-06", "cat": "Độ ẩm cao / Ứng nước", "desc": "Rò rỉ ống tưới khiến độ ẩm đất vọt lên 92%", "t": t_center, "h": h_center, "s": 92, "label": True},
        {"id": "ANOM-07", "cat": "Độ ẩm cao / Ứng nước", "desc": "Mưa hắt làm độ ẩm không khí đạt 98% (nguy cơ nấm mốc)", "t": t_center, "h": 98.0, "s": s_center, "label": True},
        {"id": "ANOM-08", "cat": "Độ ẩm cao / Ứng nước", "desc": "Độ ẩm đất ngập úng 88% kéo dài", "t": t_center, "h": 96.0, "s": 88, "label": True},
        {"id": "ANOM-09", "cat": "Độ ẩm cao / Ứng nước", "desc": "Hơi nước bốc mạnh độ ẩm không khí 99%", "t": t_center + 2, "h": 99.0, "s": s_center, "label": True},
        {"id": "ANOM-10", "cat": "Độ ẩm cao / Ứng nước", "desc": "Bơm bị kẹt rơ le làm đất ướt sũng 95%", "t": t_center, "h": h_center + 5, "s": 95, "label": True},
    ])

    # Category 3: Drought / Low Humidity Desiccation (5 scenarios)
    scenarios.extend([
        {"id": "ANOM-11", "cat": "Khô hạn / Héo hắt", "desc": "Hạn kiệt: Độ ẩm đất tụt xuống 18%", "t": t_center, "h": h_center, "s": 18, "label": True},
        {"id": "ANOM-12", "cat": "Khô hạn / Héo hắt", "desc": "Không khí quá khô: Độ ẩm tụt xuống 45% (khô gai sầu riêng)", "t": t_center, "h": 45.0, "s": s_center, "label": True},
        {"id": "ANOM-13", "cat": "Khô hạn / Héo hắt", "desc": "Đất khô trắng 22%, không khí 52%", "t": t_center + 3, "h": 52.0, "s": 22, "label": True},
        {"id": "ANOM-14", "cat": "Khô hạn / Héo hắt", "desc": "Hỏng van tưới cấp ẩm, đất tụt còn 25%", "t": t_center, "h": 60.0, "s": 25, "label": True},
        {"id": "ANOM-15", "cat": "Khô hạn / Héo hắt", "desc": "Quạt thông gió quá mạnh làm ẩm không khí tụt còn 40%", "t": t_center + 1, "h": 40.0, "s": 30, "label": True},
    ])

    # Category 4: Sensor Hardware Faults & Freezing (5 scenarios)
    scenarios.extend([
        {"id": "ANOM-16", "cat": "Lỗi cảm biến", "desc": "Cảm biến nhiệt độ nhảy vọt ảo lên 55.0°C (nhiễu ADC)", "t": 55.0, "h": h_center, "s": s_center, "label": True},
        {"id": "ANOM-17", "cat": "Lỗi cảm biến", "desc": "Cảm biến tuột dây: Độ ẩm không khí báo 0.0%", "t": t_center, "h": 0.0, "s": s_center, "label": True},
        {"id": "ANOM-18", "cat": "Lỗi cảm biến", "desc": "Rút que đo đất: Độ ẩm đất báo 0%", "t": t_center, "h": h_center, "s": 0, "label": True},
        {"id": "ANOM-19", "cat": "Lỗi cảm biến", "desc": "Lệch âm: Nhiệt độ báo âm -5.0°C", "t": -5.0, "h": h_center, "s": s_center, "label": True},
        {"id": "ANOM-20", "cat": "Lỗi cảm biến", "desc": "Cảm biến chập chân: Cả nhiệt và ẩm báo max biên độ (t=60°C, h=100%)", "t": 60.0, "h": 100.0, "s": 100, "label": True},
    ])

    return scenarios


def main() -> int:
    settings = Settings.load()
    profile_key = settings.crop_profile
    profile = settings.crop_profiles.get(profile_key, {})

    detector = AnomalyDetector(settings.anomaly_model_path)
    if not detector.load():
        print(f"ERROR: Cannot load model from {settings.anomaly_model_path}. Train model first!")
        return 1

    scenarios = generate_test_scenarios(profile)
    t_center = (profile.get("temp_min", 13.0) + profile.get("temp_max", 15.0)) / 2.0
    h_center = (profile.get("humidity_min", 85.0) + profile.get("humidity_max", 90.0)) / 2.0
    s_center = (profile.get("soil_moisture_min", 40.0) + profile.get("soil_moisture_max", 55.0)) / 2.0

    # Build baseline window of normal samples
    history: deque[dict] = deque(maxlen=WINDOW_SIZE)
    for _ in range(WINDOW_SIZE):
        history.append({
            "temperature": round(t_center + random.gauss(0, 0.2), 1),
            "humidity": round(h_center + random.gauss(0, 0.3), 1),
            "soil_moisture": int(round(s_center + random.gauss(0, 0.3))),
        })

    # 1. Test 50 Normal Samples (Ground truth = False)
    normal_results = []
    for i in range(50):
        new_sample = {
            "temperature": round(t_center + random.gauss(0, 0.2), 1),
            "humidity": round(h_center + random.gauss(0, 0.3), 1),
            "soil_moisture": int(round(s_center + random.gauss(0, 0.3))),
        }
        test_window = list(history)[1:] + [new_sample]
        features = build_features(test_window)
        is_anom, score = detector.score(features)
        normal_results.append({
            "sample_id": f"NORM-{i+1:02d}",
            "ground_truth": False,
            "predicted": is_anom,
            "score": score,
            "correct": (is_anom == False),
        })

    # 2. Test 20 Deliberate Anomaly Scenarios (Ground truth = True)
    anomaly_results = []
    for sc in scenarios:
        anom_sample = {
            "temperature": sc["t"],
            "humidity": sc["h"],
            "soil_moisture": sc["s"],
        }
        test_window = list(history)[1:] + [anom_sample]
        features = build_features(test_window)
        is_anom, score = detector.score(features)
        anomaly_results.append({
            "id": sc["id"],
            "category": sc["cat"],
            "description": sc["desc"],
            "input": f"T={sc['t']}°C, H={sc['h']}%, S={sc['s']}%",
            "ground_truth": True,
            "predicted": is_anom,
            "score": score,
            "correct": (is_anom == True),
        })

    # 3. Calculate Confusion Matrix Metrics
    TP = sum(1 for r in anomaly_results if r["predicted"] is True)
    FN = sum(1 for r in anomaly_results if r["predicted"] is False)
    TN = sum(1 for r in normal_results if r["predicted"] is False)
    FP = sum(1 for r in normal_results if r["predicted"] is True)

    precision = TP / (TP + FP) if (TP + FP) > 0 else 0.0
    recall = TP / (TP + FN) if (TP + FN) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    false_alarm_rate = FP / (FP + TN) if (FP + TN) > 0 else 0.0
    accuracy = (TP + TN) / (TP + TN + FP + FN)

    summary = {
        "evaluated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "profile": profile_key,
        "crop_name": profile.get("name", profile_key),
        "data_source_mode": settings.data_source,
        "confusion_matrix": {"TP": TP, "FP": FP, "TN": TN, "FN": FN},
        "metrics": {
            "accuracy": round(accuracy * 100, 1),
            "precision": round(precision * 100, 1),
            "recall": round(recall * 100, 1),
            "f1_score": round(f1 * 100, 1),
            "false_alarm_rate": round(false_alarm_rate * 100, 1),
        },
        "anomalies_detected": f"{TP}/20",
        "scenarios": anomaly_results,
    }

    # Save JSON summary for Streamlit UI
    SUMMARY_FILE.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_FILE.open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)
    print(f"Saved summary JSON -> {SUMMARY_FILE}")

    # Generate Markdown Report for docs/evidence/T09/
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    report_path = EVIDENCE_DIR / "evaluation_report.md"
    with report_path.open("w", encoding="utf-8") as fh:
        fh.write(f"# BÁO CÁO ĐÁNH GIÁ MÔ HÌNH AI PHÁT HIỆN BẤT THƯỜNG (T09)\n\n")
        fh.write(f"- **Thời điểm đánh giá:** {summary['evaluated_at']}\n")
        fh.write(f"- **Hồ sơ nông sản:** {summary['crop_name']} ({profile_key})\n")
        fh.write(f"- **Mô hình:** IsolationForest (`models/anomaly.joblib`)\n")
        fh.write(f"- **Chế độ dữ liệu:** `{settings.data_source}` (Mô phỏng theo hồ sơ tham chiếu)\n\n")

        fh.write("## 1. Ma trận nhầm lẫn & Các chỉ số định lượng\n\n")
        fh.write("| Chỉ số | Giá trị | Ý nghĩa |\n")
        fh.write("|---|---|---|\n")
        fh.write(f"| **Độ chính xác (Accuracy)** | **{summary['metrics']['accuracy']}%** | Tỷ lệ mẫu phân loại đúng toàn bộ ({TP+TN}/{TP+TN+FP+FN}) |\n")
        fh.write(f"| **Precision** | **{summary['metrics']['precision']}%** | Tỷ lệ cảnh báo đúng trong số các lần AI báo động |\n")
        fh.write(f"| **Recall (Độ nhạy)** | **{summary['metrics']['recall']}%** | Tỷ lệ phát hiện được sự kiện bất thường ({TP}/20) |\n")
        fh.write(f"| **F1-Score** | **{summary['metrics']['f1_score']}%** | Trung bình điều hòa giữa Precision và Recall |\n")
        fh.write(f"| **Tỷ lệ báo động giả** | **{summary['metrics']['false_alarm_rate']}%** | Tần suất báo động sai khi kho bình thường ({FP}/50) |\n\n")

        fh.write("## 2. Chi tiết kết quả 20 kịch bản bất thường có chủ đích\n\n")
        fh.write("| Mã | Nhóm | Mô tả kịch bản | Dữ liệu đầu vào | Điểm số AI | Kết luận | Đạt |\n")
        fh.write("|---|---|---|---|---|---|:---:|\n")
        for sc in anomaly_results:
            status = "✅ ĐÚNG" if sc["correct"] else "❌ SAI"
            pred_str = "Bất thường" if sc["predicted"] else "Bình thường"
            fh.write(f"| {sc['id']} | {sc['category']} | {sc['description']} | `{sc['input']}` | {sc['score']:.4f} | {pred_str} | {status} |\n")

    print(f"Saved evaluation markdown report -> {report_path}")
    print(f"\nEvaluation Results:")
    print(f"  Accuracy: {summary['metrics']['accuracy']}%")
    print(f"  Recall (Detected): {TP}/20 ({summary['metrics']['recall']}%)")
    print(f"  Precision: {summary['metrics']['precision']}%")
    print(f"  F1-Score: {summary['metrics']['f1_score']}%")
    print(f"  False Alarm Rate: {summary['metrics']['false_alarm_rate']}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

