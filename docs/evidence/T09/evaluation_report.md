# BÁO CÁO ĐÁNH GIÁ MÔ HÌNH AI PHÁT HIỆN BẤT THƯỜNG (T09)

- **Thời điểm đánh giá:** 2026-11-07 16:02:27
- **Hồ sơ nông sản:** Sầu riêng (sau_rieng)
- **Mô hình:** IsolationForest (`models/anomaly.joblib`)
- **Chế độ dữ liệu:** `realtime` (Mô phỏng theo hồ sơ tham chiếu)

## 1. Ma trận nhầm lẫn & Các chỉ số định lượng

| Chỉ số | Giá trị | Ý nghĩa |
|---|---|---|
| **Độ chính xác (Accuracy)** | **95.7%** | Tỷ lệ mẫu phân loại đúng toàn bộ (67/70) |
| **Precision** | **94.7%** | Tỷ lệ cảnh báo đúng trong số các lần AI báo động |
| **Recall (Độ nhạy)** | **90.0%** | Tỷ lệ phát hiện được sự kiện bất thường (18/20) |
| **F1-Score** | **92.3%** | Trung bình điều hòa giữa Precision và Recall |
| **Tỷ lệ báo động giả** | **2.0%** | Tần suất báo động sai khi kho bình thường (1/50) |

## 2. Chi tiết kết quả 20 kịch bản bất thường có chủ đích

| Mã | Nhóm | Mô tả kịch bản | Dữ liệu đầu vào | Điểm số AI | Kết luận | Đạt |
|---|---|---|---|---|---|:---:|
| ANOM-01 | Sốc nhiệt | Nhiệt độ tăng vọt lên 36.5°C do mất điều hòa | `T=36.5°C, H=87.5%, S=47.5%` | -0.0865 | Bất thường | ✅ ĐÚNG |
| ANOM-02 | Sốc nhiệt | Nhiệt độ phòng tăng vọt lên 32.0°C | `T=32.0°C, H=87.5%, S=47.5%` | -0.0865 | Bất thường | ✅ ĐÚNG |
| ANOM-03 | Sốc nhiệt | Gió nóng thổi qua đẩy nhiệt độ lên 28.5°C | `T=28.5°C, H=87.5%, S=47.5%` | -0.0865 | Bất thường | ✅ ĐÚNG |
| ANOM-04 | Sốc nhiệt | Đốt đèn sưởi tăng nhiệt đột ngột lên 34.0°C | `T=34.0°C, H=77.5%, S=47.5%` | -0.1425 | Bất thường | ✅ ĐÚNG |
| ANOM-05 | Sốc nhiệt | Cực nhiệt: buồng bảo quản tăng lên 39.0°C | `T=39.0°C, H=72.5%, S=47.5%` | -0.1425 | Bất thường | ✅ ĐÚNG |
| ANOM-06 | Độ ẩm cao / Ứng nước | Rò rỉ ống tưới khiến độ ẩm đất vọt lên 92% | `T=14.0°C, H=87.5%, S=92%` | -0.0311 | Bất thường | ✅ ĐÚNG |
| ANOM-07 | Độ ẩm cao / Ứng nước | Mưa hắt làm độ ẩm không khí đạt 98% (nguy cơ nấm mốc) | `T=14.0°C, H=98.0%, S=47.5%` | -0.0302 | Bất thường | ✅ ĐÚNG |
| ANOM-08 | Độ ẩm cao / Ứng nước | Độ ẩm đất ngập úng 88% kéo dài | `T=14.0°C, H=96.0%, S=88%` | -0.0972 | Bất thường | ✅ ĐÚNG |
| ANOM-09 | Độ ẩm cao / Ứng nước | Hơi nước bốc mạnh độ ẩm không khí 99% | `T=16.0°C, H=99.0%, S=47.5%` | -0.1620 | Bất thường | ✅ ĐÚNG |
| ANOM-10 | Độ ẩm cao / Ứng nước | Bơm bị kẹt rơ le làm đất ướt sũng 95% | `T=14.0°C, H=92.5%, S=95%` | -0.0972 | Bất thường | ✅ ĐÚNG |
| ANOM-11 | Khô hạn / Héo hắt | Hạn kiệt: Độ ẩm đất tụt xuống 18% | `T=14.0°C, H=87.5%, S=18%` | 0.0329 | Bình thường | ❌ SAI |
| ANOM-12 | Khô hạn / Héo hắt | Không khí quá khô: Độ ẩm tụt xuống 45% (khô gai sầu riêng) | `T=14.0°C, H=45.0%, S=47.5%` | -0.0143 | Bất thường | ✅ ĐÚNG |
| ANOM-13 | Khô hạn / Héo hắt | Đất khô trắng 22%, không khí 52% | `T=17.0°C, H=52.0%, S=22%` | -0.1743 | Bất thường | ✅ ĐÚNG |
| ANOM-14 | Khô hạn / Héo hắt | Hỏng van tưới cấp ẩm, đất tụt còn 25% | `T=14.0°C, H=60.0%, S=25%` | -0.0700 | Bất thường | ✅ ĐÚNG |
| ANOM-15 | Khô hạn / Héo hắt | Quạt thông gió quá mạnh làm ẩm không khí tụt còn 40% | `T=15.0°C, H=40.0%, S=30%` | -0.1743 | Bất thường | ✅ ĐÚNG |
| ANOM-16 | Lỗi cảm biến | Cảm biến nhiệt độ nhảy vọt ảo lên 55.0°C (nhiễu ADC) | `T=55.0°C, H=87.5%, S=47.5%` | -0.0865 | Bất thường | ✅ ĐÚNG |
| ANOM-17 | Lỗi cảm biến | Cảm biến tuột dây: Độ ẩm không khí báo 0.0% | `T=14.0°C, H=0.0%, S=47.5%` | -0.0143 | Bất thường | ✅ ĐÚNG |
| ANOM-18 | Lỗi cảm biến | Rút que đo đất: Độ ẩm đất báo 0% | `T=14.0°C, H=87.5%, S=0%` | 0.0329 | Bình thường | ❌ SAI |
| ANOM-19 | Lỗi cảm biến | Lệch âm: Nhiệt độ báo âm -5.0°C | `T=-5.0°C, H=87.5%, S=47.5%` | -0.0427 | Bất thường | ✅ ĐÚNG |
| ANOM-20 | Lỗi cảm biến | Cảm biến chập chân: Cả nhiệt và ẩm báo max biên độ (t=60°C, h=100%) | `T=60.0°C, H=100.0%, S=100%` | -0.1920 | Bất thường | ✅ ĐÚNG |
