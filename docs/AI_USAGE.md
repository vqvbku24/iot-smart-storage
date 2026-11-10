# Mức độ sử dụng công cụ AI (AI_USAGE)

Ghi ngay khi dùng, không để cuối kỳ. Mục đích: minh bạch mức độ đóng góp và phục vụ yêu cầu của đề.

**Mức độ gợi ý:**

- `Gợi ý` — hỏi ý tưởng/giải thích, tự viết code.
- `Viết hộ` — AI sinh phần lớn code/nội dung, người dùng đọc và sửa.
- `Sửa lỗi` — AI hỗ trợ debug, người dùng áp dụng bản sửa.

| Ngày | Người | Công cụ AI | Dùng cho phần nào | Mức độ | Đã tự kiểm tra? |
|---|---|---|---|---|---|
| 2026-11-04 | Cả nhóm | OpenCode agent (AI) | Toàn bộ skeleton ban đầu: firmware, gateway, tools, docs | Viết hộ (khung code + hướng dẫn) | Có: build 2 firmware, 31 pytest, mock API + Streamlit; **chưa nạp/chạy trên phần cứng thật** |
| 2026-11-07 | B | Antigravity (AI) | Async RPC dispatch, Gemini cooldown/error handling, crop_profiles, IsolationForest evaluation script, Streamlit evaluation UI | Viết hộ + Sửa lỗi | Có: 34 pytest passed, huấn luyện model anomaly.joblib, chạy 20 test kịch bản AI đạt 95.7% accuracy |
| 2026-11-09 | A | Antigravity | Sửa firmware Sensor/Central, validation, ESP-NOW, HTTP/relay/WiFi, OTA preflight và tài liệu A | Viết hộ; cần A/nhóm review code | Host helper pass, Gateway YoloClient 5 pass; Windows PlatformIO build 2/2 pass sau sửa compile; board/server chưa xác minh |

> **Khai báo bắt buộc trong báo cáo:** skeleton ban đầu do công cụ AI tạo theo `AGENT_SKELETON.md`. Nhóm phải đọc, hiểu và chịu trách nhiệm từng phần khi vấn đáp; không chỉ "chạy được". Các phần AI viết nhiều hơn mức khung (`espnow_rx`, `POST /api/cmd`, trang HTML, gateway loop) cần được A/B rà lại và ghi bổ sung vào bảng trên khi sửa.

## Ghi chú khi khai báo trong báo cáo

- Nêu rõ phần nào **tái sử dụng** từ sample CoreIOT/thư viện mã nguồn mở.
- Nêu công cụ AI dùng để **lập trình** và để **viết báo cáo** (nếu có).
- Mỗi thành viên phải giải thích được phần mình khi vấn đáp, kể cả phần có AI hỗ trợ.
