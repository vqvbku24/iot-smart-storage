# Nhật ký quyết định (DECISIONS)

Bảng dưới ghi các quyết định kỹ thuật và **mọi điểm cần kiểm chứng (VERIFY)**. Khi xác nhận được trên phần cứng/server thật, cập nhật cột Trạng thái và ghi kết quả vào báo cáo.

| Ngày | Quyết định / điểm cần kiểm chứng | Lý do | Trạng thái |
|---|---|---|---|
| 2026-11-04 | Build skeleton với PlatformIO: `sensor_node` + `central_node` biên dịch thành công (espressif32 8.0.0, Arduino core 3.3.12, ArduinoJson 7.4.3) | Kiểm chứng tiêu chí mục 7 của AGENT_SKELETON | `Đã xác nhận` — chưa nạp/chạy trên phần cứng thật |
| 2026-11-04 | Tên board PlatformIO cho YoloUNO: tạm dùng `esp32-s3-devkitc-1` | Chưa có board thật để đối chiếu; kế hoạch mục 14 yêu cầu VERIFY | `VERIFY` — đối chiếu sample môn/CoreIOT và `pio boards` |
| 2026-11-04 | Tên board cho Sensor Node: tạm dùng `nodemcu-32s` | Chưa xác nhận dòng ESP32 dư của nhóm | `VERIFY` — kiểm tra nhãn board/`esptool flash_id` |
| 2026-11-04 | Dung lượng flash + file partitions cho OTA của YoloUNO | OTA cần 2 phân vùng app; chưa đo flash thực tế | `VERIFY` — chạy `esptool flash_id`, chọn partitions có `ota_0`/`ota_1` |
| 2026-11-04 | Thư viện OTA/MQTT mà sample CoreIOT dùng | Kế hoạch cấm thêm thư viện ngoài danh sách khi chưa xác nhận | `VERIFY` — xem sample CoreIOT, ghi tên + phiên bản vào đây |
| 2026-11-04 | Địa chỉ server, cổng MQTT và cách cấu hình CoreIOT | Phụ thuộc server môn học | `VERIFY` — lấy từ sample CoreIOT, điền `.env`/`config.h` |
| 2026-11-04 | Server CoreIOT có hỗ trợ gửi email (Send Email node) không | Nếu không, dùng REST API Telegram thay thế cho T13 | `VERIFY` — hỏi thầy / thử RuleChain |
| 2026-11-04 | Khi `node_online = false`: YoloUNO trả `null` cho temperature/humidity/soil_moisture; Gateway chỉ publish `{"node_online": false}`, không đưa mẫu vào AI, xoá cửa sổ AI; RuleChain R1/R2 thêm `node_online = true` | Tránh bơm tự chạy khi rút/mất sensor node và tránh nhiễu AI | `Đã chốt` — cần kiểm thử lại khi có phần cứng |
| 2026-11-04 | Chân relay chưa chốt: `PIN_RELAY_FAN = -1`, `PIN_RELAY_PUMP = -1` (relay bị vô hiệu hoá) | ESP32-S3 không có GPIO22–25; GPIO26–32 thường dùng cho flash/PSRAM. Để 25/26 sẽ biên dịch được nhưng relay không chạy | `VERIFY` — A mở sơ đồ chân YoloUNO/sample môn học, chọn chân thật rồi điền; kiểm tra cả mức active HIGH/LOW |
| 2026-11-04 | Thư viện DHT20: `robtillaart/DHT20@^0.3.3` | Đã build thành công với espressif32 8.0.0 (2026-11-04) | `Đã xác nhận` — build sensor_node OK |
| 2026-11-04 | SDK Gemini dùng `google-genai` (không dùng `google-generativeai` đã cũ) | Khuyến nghị hiện hành của Google | `VERIFY` — chốt phiên bản khi chạy N01 |
| 2026-11-04 | YoloUNO ↔ Gateway dùng HTTP qua WiFi LAN, tái dùng API T07 | Ít thành phần, không cần broker cục bộ (kế hoạch mục 0.5) | `Đã chốt` |
| 2026-11-04 | CoreIOT có 2 device: `gh-gateway` (data/RPC) và `gh-yolo-central` (OTA) | Tách đường dữ liệu và OTA (kế hoạch mục 3) | `Đã chốt` |
| 2026-11-04 | Gateway không tự điều khiển relay; logic tự động nằm ở RuleChain | Tránh hai nơi cùng điều khiển (kế hoạch mục 3) | `Đã chốt` |
| 2026-11-04 | Cảm biến độ ẩm đất: giả định ADC cao = khô (`SOIL_RAW_DRY > SOIL_RAW_WET`) | Phổ biến với cảm biến resistive; `soil_to_pct()` tự xử lý nếu ngược | `VERIFY` — hiệu chuẩn thực tế, ghi 2 giá trị raw |
| 2026-11-04 | `ts` trong SQLite và telemetry dùng mili-giây Unix | Khớp payload CoreIOT `{"ts": <ms>}` | `Đã chốt` |
| 2026-11-04 | `anomaly_score` = `IsolationForest.decision_function`, càng thấp càng bất thường | Đúng quy ước scikit-learn (mục 5.3) | `Đã chốt` |
| 2026-11-04 | Khóa API của mock YoloUNO mặc định `dev-key` | Để B chạy được ngay không cần phần cứng | `Đã chốt` — đổi qua biến môi trường khi demo |
| 2026-11-04 | Skeleton dùng thêm `flask` cho mock và `pytest` cho test | Đã có trong `requirements.txt` mục 3.5 | `Đã chốt` |
| 2026-11-04 | Số mẫu lấy trung bình ADC đất = 8 lần | Giảm nhiễu; có thể chỉnh trong `config.h` | `Tạm chốt` |
| 2026-11-04 | Cửa sổ đặc trưng AI mặc định 15 mẫu (~30 giây với poll 2 giây) | Khớp gợi ý kế hoạch mục 6.4 | `Tạm chốt` — B tinh chỉnh khi có dữ liệu |
