# Cấu trúc báo cáo và bảng nộp bài

> Đây là khung mẫu. C điều phối, mỗi người điền phần của mình. Không xoá các mục của đề.

## 1. Introduction

- Bối cảnh bảo quản nông sản sau thu hoạch.
- Vấn đề: nhiệt độ/độ ẩm/độ ẩm đất sai lệch, giám sát thủ công, phản ứng chậm.
- Mục tiêu, phạm vi, đóng góp.
- Ít nhất **5 tài liệu tham khảo** (CoreIOT docs, ESP-NOW docs, scikit-learn, Gemini API, tài liệu nông nghiệp).

`TODO(C): viết, chèn trích dẫn.`

## 2. System Analysis

- Kiến trúc tổng thể (chép sơ đồ mục 3 kế hoạch).
- Phân lớp: Sensors → Communication (ESP-NOW) → Gateway → AI → Platform (CoreIOT).
- Bảng ánh xạ tính năng T06–T14, N01 sang thành phần code.
- Hai đường đi: dữ liệu/điều khiển và OTA.

`TODO(C): tổng hợp.`

## 3. Implementation

- **A:** Sensor Node, ESP-NOW, relay, web server/API, OTA firmware.
- **B:** Gateway (poll, SQLite, MQTT, RPC), AI bất thường, Streamlit, LLM.
- **C:** CoreIOT dashboard, RuleChain, cảnh báo, OTA phía server.

`TODO(A/B/C): mỗi người viết phần mình, kèm ảnh/log.`

## 4. Measurement and Testing

Chép bảng 9 kịch bản ở mục 10 kế hoạch, điền số đo thật:

| # | Kịch bản | Cách đo | Kết quả | Người |
|---|---|---|---|---|
| 1 | Độ chính xác cảm biến | | | A |
| 2 | ESP-NOW (mất gói) | | | A |
| 3 | Độ trễ đầu-cuối | | | C |
| 4 | Độ trễ điều khiển | | | C |
| 5 | Độ ổn định 2 giờ | | | B |
| 6 | OTA | | | A + C |
| 7 | AI (~20 sự kiện) | | | B |
| 8 | Cảnh báo | | | C |
| 9 | LLM (~10 câu) | | | B |

## 5. Conclusion and Future Work

- Kết quả đạt được so với mục tiêu.
- Hạn chế đã gặp.
- Future Work: T01, T15, T04/T05, cải thiện độ chính xác AI, đóng gói gateway.

`TODO(C): viết.`

## 6. Source Code User Guide

- Cài đặt môi trường, cấu hình `.env`/`config.h`.
- Lệnh build/nạp/chạy (xem README gốc).
- Cách chạy mock và test.
- Link video demo 5–10 phút.

`TODO(C): viết, đối chiếu README.`

---

## Technology Element Self-Assessment

Điền trung thực: mục nào xong, mục nào làm một phần. Cột "Bằng chứng" trỏ tới `docs/evidence/<mã>/`.

| Mã | Tính năng | Điểm tối đa | Mức hoàn thành | Bằng chứng |
|---|---|---|---|---|
| T06 | ESP-NOW | 1.5 | | `docs/evidence/T06/` |
| T07 | Web server trên thiết bị | 1.0 | | `docs/evidence/T07/` |
| T08 | Local IoT Gateway | 1.0 | | `docs/evidence/T08/` |
| T09 | AI trên Gateway | 1.0 | | `docs/evidence/T09/` |
| T10 | Giao diện Gateway | 1.0 | | `docs/evidence/T10/` |
| T11 | Dashboard CoreIOT | 1.0 | | `docs/evidence/T11/` |
| T12 | RuleChain | 1.0 | | `docs/evidence/T12/` |
| T13 | Cảnh báo | 0.5 | | `docs/evidence/T13/` |
| T14 | OTA firmware | 2.0 | | `docs/evidence/T14/` |
| N01 | Trợ lý ảo LLM (bonus) | 1.0 | | `docs/evidence/N01/` |

## Task Assignment

| Thành viên | Công việc | Mã T/N |
|---|---|---|
| A | Firmware Sensor Node + YoloUNO, ESP-NOW, web server, OTA firmware | T06, T07, T14 |
| B | Gateway Python, AI bất thường, Streamlit, trợ lý LLM | T08, T09, T10, N01 |
| C | CoreIOT dashboard/RuleChain/cảnh báo, OTA server, báo cáo | T11, T12, T13, T14 |

## Danh sách nộp

1. PDF `[ClassCode]_[GroupCode]_IoTReport.pdf`.
2. Repo GitHub (public hoặc cấp quyền thầy) có README + lịch sử commit từng người.
3. Video demo 5–10 phút, mọi tính năng claim đều chạy thật.
4. Nộp qua LMS trước tuần 16 (mục tiêu sớm 2–3 ngày).
