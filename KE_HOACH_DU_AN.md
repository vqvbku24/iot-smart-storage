# KẾ HOẠCH DỰ ÁN IoT: HỆ THỐNG GIÁM SÁT VÀ BẢO QUẢN NÔNG SẢN THÔNG MINH

**Nền tảng bắt buộc:** CoreIOT + ESP32-S3 (YoloUNO). **Nhóm:** 3 người (A, B, C). **Hạn nộp:** tuần 16 qua LMS.

> Tài liệu này thay thế đề cương cũ. Các điểm khác với đề cương cũ nằm ở mục 0.

---

## 0. Tóm tắt và những điểm đã chỉnh so với đề cương cũ

| # | Đề cương cũ | Bản này | Lý do |
|---|---|---|---|
| 1 | Tổng đúng 8.0, không dư | Lõi 8.0 + **T14 OTA (2.0)** + N01 bonus | Thầy chấm theo mức hoàn thành, cần khoảng dư |
| 2 | Thiếu T13 | **Thêm T13** (cảnh báo, 0.5) | Rẻ, làm trên RuleChain |
| 3 | Claim T01 (DHT20 I2C) | **Không claim T01** | Đề ghi "I2C trên **Tasmota**"; node cảm biến của ta chạy firmware tự viết (để dùng ESP-NOW), hai thứ xung đột trên cùng một board |
| 4 | T08 chỉ có chiều lên | Gateway **hai chiều**: data lên CoreIOT, RPC từ CoreIOT xuống thiết bị | Đúng mô tả T08 của đề |
| 5 | YoloUNO ↔ PC chưa rõ (Serial/WiFi) | Chốt **HTTP qua WiFi LAN**, tái dùng API của web server T07 | Ít thành phần, không cần broker cục bộ, không cần cắm dây |
| 6 | Không nói YoloUNO nối CoreIOT thế nào | YoloUNO nối **trực tiếp CoreIOT chỉ để OTA**; dữ liệu và điều khiển đi qua Gateway | OTA của CoreIOT cần thiết bị kết nối trực tiếp |
| 7 | Mua thêm ESP32 NodeMCU | Dùng **ESP32 dư của nhóm** | Nhóm đã có sẵn |

---

## 1. Phạm vi điểm

Công thức của đề: `min(8, ΣTechnology) + Report (≤2) + min(1, ΣAdvanced)`, tối đa 10.

| Mã | Tính năng | Điểm | Người chính | Cách thực hiện |
|---|---|---|---|---|
| T06 | ESP-NOW | 1.5 | A | Node cảm biến (ESP32) gửi gói tin sang YoloUNO |
| T07 | Web server trên thiết bị | 1.0 | A | YoloUNO tự viết web UI + API: xem số liệu, bật/tắt quạt/bơm |
| T08 | Local IoT Gateway (PC) | 1.0 | B | Python: thu data từ YoloUNO, đẩy lên CoreIOT, nhận RPC từ CoreIOT rồi chuyển xuống YoloUNO |
| T09 | AI trên Gateway | 1.0 | B | IsolationForest phát hiện bất thường, đẩy kết quả lên CoreIOT |
| T10 | Giao diện trên Gateway | 1.0 | B | Streamlit: giám sát + điều khiển |
| T11 | Dashboard CoreIOT từ template | 1.0 | C | Dashboard giám sát và điều khiển từ xa |
| T12 | RuleChain | 1.0 | C | Tự bật bơm/quạt theo ngưỡng qua RPC |
| T13 | Cảnh báo vượt ngưỡng | 0.5 | C | Email (hoặc kênh thay thế) khi vượt ngưỡng nguy hiểm |
| | **Tổng lõi** | **8.0** | | |
| T14 | OTA firmware | 2.0 | A (firmware) + C (CoreIOT) | CoreIOT đẩy firmware, YoloUNO tự cập nhật |
| N01 | Trợ lý ảo LLM | 1.0 (bonus) | B | Chat trên Streamlit gọi Gemini, tư vấn bảo quản, đề xuất lệnh |

**Khoảng dư:** Technology danh nghĩa 10.0 so với cap 8, dư 2.0. Bonus N01 cho thêm lớp bảo hiểm. Nếu T14 bị chấm thiếu thì lõi vẫn giữ 8.0.

**Không làm (ghi vào Future Work):** T01, T04/T05, T15 (Gateway trên CoreIOT đồng bộ với Gateway cục bộ), T02/T03.

**Thứ tự cắt khi thiếu thời gian:** N01 trước, rồi T14, tuyệt đối giữ lõi 8.0.

---

## 2. Việc cần hỏi thầy (email ngay trong tuần đăng ký)

1. Thầy có cấp/cho mượn AIoT Kit (DHT20, cảm biến độ ẩm đất, relay, quạt, bơm) và board YoloUNO không, khi nào?
2. Cấu trúc "YoloUNO nối trực tiếp CoreIOT chỉ để OTA, còn dữ liệu đi qua Local Gateway" có hợp lệ cho T08 và T14 không?
3. Nếu node cảm biến dùng DHT20 (I2C) nhưng không chạy Tasmota, thầy có tính một phần T01 không? (Chỉ để biết, kế hoạch không dựa vào đó.)
4. Báo cáo và mô tả CoreIOT: server dùng chung có cho cấu hình gửi email (Send Email node) không?

---

## 3. Kiến trúc hệ thống

```
 [Khay nông sản]                      [Trung tâm]                       [PC - Local Gateway]                 [Cloud]
 ┌────────────────┐   ESP-NOW     ┌────────────────────┐   HTTP/WiFi   ┌──────────────────────┐   MQTT   ┌───────────┐
 │ Sensor Node    │ ────────────▶ │ Central Node       │ ◀───────────▶ │ gateway (Python)     │ ◀──────▶ │ CoreIOT   │
 │ ESP32 + DHT20  │  gói 2 giây   │ YoloUNO (ESP32-S3) │  poll 2 giây  │  - poll & điều phối  │ telemetry│ Dashboard │
 │ + độ ẩm đất    │               │  - Web server (T07)│  POST lệnh    │  - AI anomaly (T09)  │ RPC      │ RuleChain │
 └────────────────┘               │  - Relay quạt/bơm  │               │  - Streamlit UI (T10)│          │ Alert     │
                                  │  - OTA client (T14)│               │  - LLM chat (N01)    │          │ OTA server│
                                  └─────────┬──────────┘               └──────────────────────┘          └─────┬─────┘
                                            │   MQTT trực tiếp, CHỈ cho OTA + phiên bản firmware                │
                                            └───────────────────────────────────────────────────────────────────┘
```

**Hai đường đi tách biệt:**

- **Đường dữ liệu và điều khiển (T08):** Sensor Node → ESP-NOW → YoloUNO → HTTP → Gateway → MQTT → CoreIOT. Chiều ngược lại: RuleChain/Dashboard → RPC → Gateway → HTTP POST → YoloUNO → relay.
- **Đường OTA (T14):** YoloUNO ↔ CoreIOT trực tiếp qua MQTT/HTTP theo sample OTA của CoreIOT.

**Hai thiết bị trên CoreIOT:**

| Device | Token dùng ở | Vai trò |
|---|---|---|
| `gh-gateway` | Gateway Python | Nhận telemetry, nhận RPC, đích của RuleChain |
| `gh-yolo-central` | YoloUNO | Nhận firmware OTA, báo `fw_version` |

**Logic tự động nằm ở RuleChain (T12), không nằm ở Gateway.** Gateway chỉ chuyển tiếp để tránh hai nơi cùng điều khiển một relay. Firmware YoloUNO chỉ giữ cơ chế an toàn (giới hạn thời gian bơm).

---

## 4. Phần cứng và đấu nối

| Khối | Thiết bị | Ghi chú |
|---|---|---|
| Sensor Node | ESP32 NodeMCU (dư của nhóm) + DHT20 (I2C, địa chỉ 0x38) + cảm biến độ ẩm đất analog | Đọc độ ẩm đất ở chân **ADC1** (GPIO32–39). **Không dùng ADC2**, vì ADC2 xung đột khi WiFi/ESP-NOW hoạt động |
| Central Node | YoloUNO (ESP32-S3) + module relay + quạt mini + bơm mini | Chân relay khai báo trong `config.h`, kiểm tra theo sơ đồ chân YoloUNO |
| Gateway | Laptop/PC Linux, cùng mạng WiFi LAN với YoloUNO | Chạy Python 3.10+ |
| Mạng | Router 2.4 GHz của nhóm (hoặc hotspot) | ESP32 không dùng 5 GHz. WiFi trường thường chặn client-to-client, nên **không dùng để demo** |

**Lưu ý ESP-NOW:** Sensor Node và YoloUNO phải cùng WiFi channel. YoloUNO bị khóa theo channel của router, nên cố định channel của router (ví dụ 6) và khai báo `ESPNOW_CHANNEL` ở Sensor Node. YoloUNO in channel hiện tại ra Serial lúc khởi động để dễ kiểm tra.

**Nguồn:** bơm/quạt dùng nguồn riêng nếu dòng lớn, nối chung GND. Có diode/relay có bảo vệ cho tải cảm ứng.

---

## 5. Hợp đồng giao tiếp (CHỐT TRONG TUẦN ĐẦU, ai đổi phải báo cả nhóm)

### 5.1 Gói ESP-NOW (Sensor Node → YoloUNO)

Chu kỳ 2000 ms. Định nghĩa trong thư viện dùng chung `firmware/shared/GhProtocol/src/gh_protocol.h`:

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `version` | uint8 | = 1 |
| `node_id` | uint8 | = 1 (khay 1) |
| `seq` | uint32 | Số thứ tự gói, dùng đo tỉ lệ mất gói |
| `temperature` | float | °C, NAN nếu đọc lỗi |
| `humidity` | float | %RH |
| `soil_raw` | uint16 | ADC1 thô 0–4095 |
| `soil_pct` | uint8 | 0–100, đã hiệu chuẩn (hằng `SOIL_RAW_DRY`, `SOIL_RAW_WET`) |
| `status` | uint8 | bit0 = DHT OK, bit1 = soil OK |
| `uptime_s` | uint32 | |

YoloUNO coi `node_online = false` nếu quá 10 giây không nhận gói.

### 5.2 HTTP API của YoloUNO (T07, đồng thời là giao diện cho Gateway)

Mọi request ghi (POST) yêu cầu header `X-API-Key: <YOLO_API_KEY>` (khóa cấu hình trong `config.h`).

| Method | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/` | Trang web điều khiển |
| GET | `/api/state` | Trạng thái JSON (bên dưới) |
| POST | `/api/cmd` | Body `{"device":"fan"\|"pump","on":true\|false}` → `{"ok":true,"fan":..,"pump":..}` |

```json
{
  "temperature": 27.4, "humidity": 71.2, "soil_moisture": 52,
  "fan": false, "pump": false,
  "node_online": true, "node_age_s": 1, "seq": 1234,
  "fw_version": "1.0.0", "wifi_rssi": -52, "uptime_s": 3600
}
```

### 5.3 Telemetry Gateway → CoreIOT

MQTT, username = token của `gh-gateway`, topic `v1/devices/me/telemetry`, payload `{"ts": <ms>, "values": {...}}`:

| Key | Kiểu | Ý nghĩa |
|---|---|---|
| `temperature` | float | °C |
| `humidity` | float | %RH |
| `soil_moisture` | int | % |
| `fan_state` | bool | |
| `pump_state` | bool | |
| `node_online` | bool | |
| `anomaly` | bool | AI kết luận bất thường |
| `anomaly_score` | float | Điểm bất thường (càng thấp càng bất thường theo scikit-learn, ghi rõ trong code) |

### 5.4 RPC CoreIOT → Gateway

Gateway subscribe `v1/devices/me/rpc/request/+`, trả lời ở `v1/devices/me/rpc/response/<id>` khi là RPC hai chiều.

| method | params | Hành động |
|---|---|---|
| `setFan` | `true`/`false` | Gateway gọi `POST /api/cmd` với `device=fan` |
| `setPump` | `true`/`false` | Tương tự với `pump` |
| `getStatus` | (không) | Trả về `/api/state` |

### 5.5 Ngưỡng ban đầu (hiệu chỉnh sau khi đo thực tế)

| Điều kiện | Hành động |
|---|---|
| `soil_moisture` < 40 và `pump_state` = false | `setPump(true)` |
| `soil_moisture` ≥ 55 và `pump_state` = true | `setPump(false)` |
| `temperature` > 32 và `fan_state` = false | `setFan(true)` |
| `temperature` ≤ 30 và `fan_state` = true | `setFan(false)` |
| `temperature` > 38 hoặc `anomaly` = true | Cảnh báo (T13) |

Hai ngưỡng bật/tắt (trễ) để tránh relay đóng ngắt liên tục. Điều kiện `*_state` có sẵn trong cùng bản tin để tránh gửi lệnh lặp.

**An toàn ở firmware:** bơm tự tắt sau `PUMP_MAX_RUN_MS` (mặc định 30 000 ms) dù không có lệnh tắt.

---

## 6. Thiết kế từng thành phần

### 6.1 Sensor Node (A)
- Khởi động WiFi ở chế độ STA (không kết nối), đặt channel, khởi tạo ESP-NOW, thêm peer là MAC của YoloUNO.
- Vòng lặp mỗi 2 giây: đọc DHT20, đọc ADC1, quy đổi `soil_pct`, gửi gói, in log Serial.
- Đọc lỗi thì đặt cờ `status`, không gửi giá trị rác.

### 6.2 Central Node, YoloUNO (A, với T14 phối hợp C)
Module tách rõ để cùng làm không đụng nhau:
- `espnow_rx`: nhận gói, kiểm tra `version`, lưu bản mới nhất.
- `relay_ctrl`: điều khiển relay, giới hạn thời gian bơm.
- `web_server`: T07, các route ở mục 5.2.
- `wifi_manager`: kết nối WiFi, tự kết nối lại.
- `ota_service`: T14, kết nối CoreIOT, nhận firmware theo sample của CoreIOT, báo `fw_version`.
- `main.cpp` chỉ điều phối.

**Yêu cầu T14:** bảng phân vùng có hai phân vùng app (OTA). Kiểm tra dung lượng flash thực tế của YoloUNO rồi chọn file partitions tương ứng trước khi làm OTA.

### 6.3 Gateway Python (B)
Một tiến trình `gateway.main` chạy nền, một ứng dụng Streamlit riêng đọc cùng cơ sở dữ liệu SQLite.

| Module | Việc |
|---|---|
| `yolo_client` | GET state, POST lệnh, timeout, retry |
| `coreiot_client` | MQTT (paho-mqtt 2.x), publish telemetry, nhận RPC, tự kết nối lại |
| `store` | SQLite: bảng `readings`, `commands` |
| `anomaly` | Tạo đặc trưng, nạp model, chấm điểm |
| `assistant` | N01: dựng prompt, gọi Gemini, kiểm tra hành động |
| `main` | Vòng lặp poll 2 giây, gom bước trên, xử lý RPC |

**Luồng một vòng:** poll → lưu SQLite → chấm điểm AI → publish telemetry → (nếu có RPC) gọi YoloUNO → ghi log lệnh.

### 6.4 AI phát hiện bất thường (T09, B)
- Đặc trưng: `temperature`, `humidity`, `soil_moisture`, và mức thay đổi trong cửa sổ trượt (ví dụ 30 giây).
- Mô hình: `IsolationForest` huấn luyện trên dữ liệu bình thường thu từ hệ thống thật (`collect_data.py` rồi `train_anomaly.py`, lưu bằng joblib).
- Để có bằng chứng: gây sự kiện thật (hơ máy sấy làm nhiệt độ tăng nhanh, nhúng cảm biến đất vào nước, rút cảm biến) và ghi lại kết quả.
- Phải là mô hình học từ dữ liệu, không chỉ `if` ngưỡng, nếu không dễ bị chấm là chưa đạt T09.

### 6.5 Giao diện Gateway (T10, B)
Streamlit gồm các tab: **Giám sát** (số liệu hiện tại + biểu đồ lịch sử), **Điều khiển** (nút quạt/bơm, lịch sử lệnh), **Bất thường** (điểm AI theo thời gian), **Trợ lý** (N01).

### 6.6 Trợ lý ảo (N01, B)
- Người dùng chọn loại nông sản (ví dụ xà lách, rau muống, hoa hồng) và hỏi trong ô chat.
- Prompt gồm: số liệu hiện tại, trạng thái quạt/bơm, trạng thái AI, loại nông sản.
- LLM bắt buộc trả JSON: `{"answer": "...", "action": null | {"device": "fan"|"pump", "on": true|false}}`.
- Gateway **kiểm tra `action` theo danh sách cho phép**, và chỉ thực thi khi người dùng bấm **Xác nhận** trên giao diện (không để LLM điều khiển trực tiếp).
- Có timeout, xử lý lỗi giới hạn tốc độ, API key trong `.env`. Tên model đặt trong `.env`.

### 6.7 CoreIOT (C)
- **Dashboard (T11):** dựng từ template. Gồm đồ thị nhiệt độ/độ ẩm/độ ẩm đất, chỉ báo quạt/bơm, `node_online`, `anomaly`, nút điều khiển (gọi RPC `setFan`/`setPump`), thẻ phiên bản firmware của `gh-yolo-central`.
- **RuleChain (T12):** các luật ở mục 5.5, đích RPC là `gh-gateway`. Xuất file JSON của RuleChain và dashboard vào `coreiot/` để có bằng chứng.
- **Cảnh báo (T13):** gửi email khi vượt ngưỡng nguy hiểm. **Kiểm tra sớm** server có cấu hình mail được không; nếu không, dùng phương án thay thế (ví dụ gọi REST API của bot Telegram từ RuleChain).
- **OTA (T14, phía server):** tải gói firmware lên CoreIOT, gán cho `gh-yolo-central`, kiểm tra trạng thái cập nhật.

---

## 7. Phân công

| | **A, Firmware** | **B, Gateway & AI** | **C, CoreIOT & Báo cáo** |
|---|---|---|---|
| Điểm lõi | T06 + T07 = 2.5 | T08 + T09 + T10 = 3.0 | T11 + T12 + T13 = 2.5 |
| Điểm dư | T14 (firmware) | N01 | T14 (phía CoreIOT) |
| Phần cứng | Đấu nối cả hai node, relay | Không | Không |
| Báo cáo | Mục 3 phần firmware | Mục 3 phần Gateway/AI/LLM | Điều phối, gộp, mục 1, 2, 4, 5, 6, video, README gốc |

**Phụ thuộc chính:**
- B cần API YoloUNO của A: dùng `tools/mock_yolo.py` để B làm song song, không chờ phần cứng.
- C cần telemetry thật của B để dựng dashboard: tuần đầu dùng dữ liệu giả gửi tay lên CoreIOT.
- A, B, C chốt mục 5 trước khi viết code.

**Nếu A quá tải:** T14 phía firmware chuyển cho C (C quen CoreIOT) sau khi C xong T11–T13.

**Vấn đáp:** mỗi người phải giải thích được phần mình. Mỗi tuần dành 30 phút để hai người kia nghe người thứ ba trình bày phần của họ.

---

## 8. Lộ trình (theo mốc tuần của đề)

| Sprint | Tuần | A | B | C | Mốc |
|---|---|---|---|---|---|
| 0 | 10–11 | Nhận phần cứng, chạy ví dụ ESP-NOW | Dựng khung Gateway + mock YoloUNO | Tạo 2 device CoreIOT, chạy sample, gửi telemetry thủ công | Email thầy, đăng ký đề tài, repo + skeleton |
| 1 | 11–12 | Node → ESP-NOW → YoloUNO → Serial. Relay chạy | `yolo_client` + lưu SQLite với dữ liệu mock | Dashboard cơ bản, RuleChain đầu tiên với dữ liệu giả | **Lát cắt dọc 1:** có dữ liệu thật hiển thị |
| 2 | 12–13 | Web server T07, API đúng mục 5.2 | `coreiot_client`, RPC xuống YoloUNO thật | Dashboard hoàn chỉnh, T12 chạy với Gateway thật | **Proposal** (tuần 12–13). **Lát cắt dọc 2:** CoreIOT bật được bơm thật |
| 3 | 13–14 | T14 OTA phía firmware | Thu dữ liệu, huấn luyện AI (T09), Streamlit (T10) | T13 cảnh báo, OTA phía server, bắt đầu báo cáo | **Đóng băng tính năng lõi cuối tuần 14** |
| 4 | 14–15 | Hiệu chuẩn cảm biến, đo ESP-NOW, ổn định | N01 + đo AI/LLM | Chạy kịch bản kiểm thử tích hợp, thu số liệu | Hệ thống chạy liền mạch, đủ bằng chứng |
| 5 | 15–16 | Hoàn thiện phần báo cáo của mình | Như A | Gộp báo cáo, quay video, rà bảng tự đánh giá | **Nộp trước hạn 2–3 ngày** |

Nếu đến cuối Sprint 3 mà T14 chưa chạy, dừng và dồn sức cho lõi và báo cáo, ghi T14 là "làm một phần" kèm bằng chứng.

---

## 9. Quy trình Git

- Một repo, các thư mục xem trong `AGENT_SKELETON.md`. Mỗi người một branch: `feat/a-...`, `feat/b-...`, `feat/c-...`.
- Merge vào `main` qua pull request, người khác duyệt. Commit nhỏ, thường xuyên, vì lịch sử commit là bằng chứng đóng góp từng người.
- **Không commit** token, API key, mật khẩu WiFi: dùng `.env` và `config.h`, đã thêm `.gitignore`; commit file mẫu `.env.example`, `config.example.h`.
- Họp ngắn mỗi tuần: xem lại mục 5, cập nhật khi cần.

---

## 10. Kiểm thử và đo lường (cho mục 4 của báo cáo)

| # | Kịch bản | Cách đo | Người |
|---|---|---|---|
| 1 | Độ chính xác cảm biến | So DHT20 và cảm biến độ ẩm đất với nhiệt/ẩm kế tham chiếu ở vài điểm | A |
| 2 | ESP-NOW | Tỉ lệ mất gói qua `seq` ở các khoảng cách và vật cản khác nhau, 10 phút mỗi điều kiện | A |
| 3 | Độ trễ đầu-cuối | Từ lúc cảm biến đổi giá trị đến khi hiện trên dashboard CoreIOT (ghi thời gian ở Gateway và so với thời gian bản tin trên CoreIOT; hoặc quay video có đồng hồ bấm giờ) | C |
| 4 | Độ trễ điều khiển | Từ lúc vượt ngưỡng đến lúc relay đóng, ít nhất 10 lần, lấy trung bình | C |
| 5 | Độ ổn định | Chạy liên tục 2 giờ, đếm gói gửi/nhận. Ngắt WiFi và xem tự kết nối lại | B |
| 6 | OTA | Số lần thành công trên số lần thử, thời gian cập nhật, thử mất mạng giữa chừng | A + C |
| 7 | AI | Gây ~20 sự kiện bất thường có chủ đích, tính tỉ lệ phát hiện và báo động giả | B |
| 8 | Cảnh báo | Thời gian từ vượt ngưỡng đến lúc nhận email | C |
| 9 | LLM | Khoảng 10 câu hỏi/lệnh mẫu: đúng/sai, độ trễ, hành động bị từ chối khi không hợp lệ | B |

---

## 11. Bằng chứng cần thu thập (lưu ngay khi làm, vào `docs/evidence/<mã>/`)

| Mã | Bằng chứng |
|---|---|
| T06 | Ảnh đấu nối 2 node, log gửi/nhận, số liệu mất gói |
| T07 | Ảnh giao diện web, video bấm nút điều khiển relay |
| T08 | Log Gateway (poll, publish, nhận RPC, gọi YoloUNO), ảnh dữ liệu trên CoreIOT |
| T09 | Ảnh biểu đồ điểm bất thường, bảng kết quả kịch bản 7, script huấn luyện |
| T10 | Ảnh các tab Streamlit |
| T11 | Ảnh dashboard, nút điều khiển hoạt động, file xuất dashboard |
| T12 | Ảnh RuleChain, file xuất, log kích hoạt |
| T13 | Ảnh email/thông báo nhận được |
| T14 | Ảnh trang OTA trên CoreIOT, `fw_version` trước và sau, log Serial |
| N01 | Ảnh chat, log lệnh được xác nhận và thực thi |

---

## 12. Báo cáo và nộp bài

**Mục báo cáo theo đề:** 1 Introduction (≥5 tài liệu tham khảo), 2 System Analysis (kiến trúc mục 3, phân lớp Sensors/Communication/Gateway/AI/Platform, bảng ánh xạ T/N mục 1), 3 Implementation, 4 Measurement and Testing (mục 10), 5 Conclusion and Future Work (T01, T15, T04/T05, giới hạn đã gặp), 6 Source Code User Guide.

**Phải có thêm:**
- Bảng tự đánh giá yếu tố công nghệ (trung thực: mục nào xong, mục nào làm một phần).
- Bảng phân công (từ mục 7).
- Ghi rõ phần tái sử dụng từ sample CoreIOT/thư viện và **mức độ dùng công cụ AI** để lập trình và viết (dùng `docs/AI_USAGE.md` ghi dần).
- Trích dẫn đầy đủ tài liệu, mã nguồn mẫu.

**Danh sách nộp:**
1. PDF: `[ClassCode]_[GroupCode]_IoTReport.pdf`.
2. GitHub (public hoặc cấp quyền cho thầy) có `README.md` hướng dẫn cài đặt/cấu hình/chạy, lịch sử commit phản ánh từng người.
3. Video demo 5–10 phút, mọi tính năng claim đều thấy chạy thật, link nằm trong báo cáo.
4. Nộp qua LMS tuần 16.

**Kịch bản video gợi ý:** giới thiệu và kiến trúc → web cục bộ + ESP-NOW → Gateway/Streamlit + AI gây bất thường → CoreIOT dashboard + RuleChain tự bật bơm + email cảnh báo → OTA cập nhật firmware → chat LLM.

---

## 13. Rủi ro và cách xử lý

| Rủi ro | Xử lý |
|---|---|
| ESP-NOW không nhận được (lệch channel) | Cố định channel router, in channel ra Serial, kiểm tra từ Sprint 0 |
| WiFi trường chặn PC ↔ YoloUNO | Demo và phát triển bằng router/hotspot riêng |
| Gateway là điểm nghẽn (T08, T09, T10) | Demo bằng một máy đã thử trước, chuẩn bị video dự phòng, giữ `mock_yolo` để thử Gateway độc lập |
| OTA lỗi, cần đúng phân vùng flash | Làm sớm trên firmware trống, kiểm tra dung lượng flash và bảng phân vùng trước |
| Server CoreIOT không cho gửi email | Kiểm tra sớm; phương án thay thế qua REST API của Telegram |
| Cảm biến độ ẩm đất lệch/nhiễu | Hiệu chuẩn khô/ướt, lọc trung bình trượt |
| Relay đóng ngắt liên tục | Ngưỡng có độ trễ, giới hạn thời gian bơm ở firmware |
| Giới hạn tốc độ API Gemini | Giới hạn số lần gọi, thông báo lỗi dễ hiểu, N01 chỉ là bonus |
| Lệch giữa các branch | Họp tuần, merge thường xuyên, mục 5 là nguồn duy nhất |
| Nộp trễ bị trừ điểm | Mục tiêu nộp sớm 2–3 ngày |

---

## 14. Những điểm cần kiểm chứng trên thực tế (chưa thể khẳng định từ tài liệu)

Các mục sau phụ thuộc phần cứng/server thực tế, cần xác nhận khi bắt tay làm, rồi ghi kết quả vào báo cáo:
- Tên board PlatformIO phù hợp với YoloUNO (mặc định dùng `esp32-s3-devkitc-1`, đối chiếu với sample của môn/CoreIOT).
- Dung lượng flash và file partitions cho OTA.
- Địa chỉ server, cổng MQTT và cách cấu hình của CoreIOT (theo sample CoreIOT).
- Thư viện OTA và phiên bản cụ thể mà sample CoreIOT dùng.
- Server CoreIOT có hỗ trợ gửi email hay không.
