# AGENT_SKELETON.md: Chỉ dẫn cho agent tạo skeleton dự án

**Vai trò của bạn:** tạo sẵn cấu trúc repo và các file skeleton (khung code biên dịch/chạy được, chưa có logic hoàn chỉnh) để 3 thành viên (A, B, C) bắt tay làm ngay.

**Nguồn sự thật:** `docs/KE_HOACH_DU_AN.md` (bản kế hoạch). Mọi hợp đồng giao tiếp (gói ESP-NOW, HTTP API, key telemetry, RPC) nằm ở **mục 5** của kế hoạch. **Không tự đổi tên key, trường, đường dẫn.**

---

## 1. Quy tắc chung

1. **Skeleton, không phải bản hoàn chỉnh.** Mỗi hàm có chữ ký, docstring/comment ngắn và `TODO(A|B|C): ...` mô tả việc cần làm. Chỉ viết logic thật ở các phần được đánh dấu "viết đầy đủ" bên dưới.
2. **Phải biên dịch/chạy được** ngay sau khi tạo (xem mục 7 về tiêu chí hoàn thành).
3. **Không đặt bí mật vào repo:** không token, API key, mật khẩu WiFi. Chỉ commit file mẫu (`.env.example`, `config.example.h`). File thật nằm trong `.gitignore`.
4. **Không thêm thư viện ngoài danh sách** ở mục 4. Nếu bắt buộc, ghi lý do trong `docs/DECISIONS.md`.
5. **Không bịa thông tin chưa chắc.** Chỗ nào chưa xác nhận được (tên board YoloUNO, flash, thư viện OTA, địa chỉ server CoreIOT), để `TODO(...)` có chữ `VERIFY` và ghi vào `docs/DECISIONS.md`.
6. Comment code bằng tiếng Anh, tài liệu trong `docs/` bằng tiếng Việt. Đặt tên theo đúng mục 2.
7. Gắn thẻ chủ sở hữu trong `TODO`:
   - `TODO(A)`: Firmware (Sensor Node, YoloUNO, ESP-NOW, web server, OTA)
   - `TODO(B)`: Gateway Python (T08, T09, T10, N01)
   - `TODO(C)`: CoreIOT, báo cáo, tích hợp

---

## 2. Cây thư mục cần tạo

```
iot-smart-storage/
├── README.md
├── .gitignore
├── docs/
│   ├── KE_HOACH_DU_AN.md          # sao chép bản kế hoạch vào đây
│   ├── PROTOCOL.md                # chép nguyên mục 5 của kế hoạch
│   ├── DECISIONS.md               # nhật ký quyết định + các mục VERIFY
│   ├── AI_USAGE.md                # mẫu ghi mức độ dùng công cụ AI
│   ├── report/
│   │   └── README.md              # cấu trúc báo cáo + bảng tự đánh giá + bảng phân công (mẫu trống)
│   └── evidence/
│       ├── T06/.gitkeep  T07/.gitkeep  T08/.gitkeep  T09/.gitkeep  T10/.gitkeep
│       ├── T11/.gitkeep  T12/.gitkeep  T13/.gitkeep  T14/.gitkeep  N01/.gitkeep
├── firmware/
│   ├── shared/
│   │   └── GhProtocol/
│   │       ├── library.json
│   │       └── src/gh_protocol.h
│   ├── sensor_node/               # ESP32 NodeMCU  (Owner: A)
│   │   ├── platformio.ini
│   │   ├── include/config.example.h
│   │   └── src/
│   │       ├── main.cpp
│   │       ├── sensors.h / sensors.cpp
│   │       └── espnow_tx.h / espnow_tx.cpp
│   └── central_node/              # YoloUNO ESP32-S3  (Owner: A, OTA phối hợp C)
│       ├── platformio.ini
│       ├── include/config.example.h
│       └── src/
│           ├── main.cpp
│           ├── wifi_manager.h / wifi_manager.cpp
│           ├── espnow_rx.h / espnow_rx.cpp
│           ├── relay_ctrl.h / relay_ctrl.cpp
│           ├── web_server.h / web_server.cpp
│           └── ota_service.h / ota_service.cpp
├── gateway/                       # Python  (Owner: B)
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/thresholds.yaml
│   ├── gateway/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── yolo_client.py
│   │   ├── coreiot_client.py
│   │   ├── store.py
│   │   ├── anomaly.py
│   │   ├── assistant.py
│   │   └── main.py
│   ├── ui/app.py
│   ├── scripts/collect_data.py
│   ├── scripts/train_anomaly.py
│   ├── models/.gitkeep
│   ├── data/.gitkeep
│   └── tests/
│       ├── test_assistant_validate.py
│       ├── test_anomaly_features.py
│       └── test_yolo_client.py
├── tools/
│   ├── mock_yolo.py               # giả lập API YoloUNO để B làm không cần phần cứng
│   └── send_fake_telemetry.py     # gửi telemetry giả lên CoreIOT cho C dựng dashboard
└── coreiot/
    ├── README.md                  # cách tạo 2 device, xuất dashboard/rulechain, cấu hình alert, OTA
    ├── rulechain_design.md        # liệt kê node RuleChain theo mục 5.5 của kế hoạch
    └── exports/.gitkeep
```

---

## 3. Nội dung từng file

### 3.1 Gốc repo

**`.gitignore`** gồm tối thiểu:
```
.env
firmware/**/include/config.h
firmware/**/.pio/
.vscode/
__pycache__/
*.pyc
.venv/
gateway/data/*
gateway/models/*
!gateway/data/.gitkeep
!gateway/models/.gitkeep
*.db
```

**`README.md`** (khung, các mục để trống có TODO): giới thiệu 3 dòng, sơ đồ kiến trúc (copy mục 3 kế hoạch), yêu cầu phần cứng/phần mềm, hướng dẫn chạy nhanh từng thành phần (firmware, gateway, mock), cách lấy token CoreIOT, bảng người phụ trách. Đây sẽ là nền cho mục 6 của báo cáo.

**`docs/DECISIONS.md`:** bảng `Ngày | Quyết định | Lý do | Trạng thái`. Điền sẵn các dòng VERIFY ở mục 14 kế hoạch (tên board, flash/partitions, thư viện OTA, địa chỉ CoreIOT, gửi email).

**`docs/AI_USAGE.md`:** bảng `Ngày | Người | Công cụ AI | Dùng cho phần nào | Mức độ (gợi ý/viết hộ/sửa lỗi) | Đã tự kiểm tra?`.

**`docs/report/README.md`:** liệt kê 6 mục báo cáo theo đề, kèm 2 bảng trống: *Technology Element Self-Assessment* (cột: Mã, Tính năng, Điểm tối đa, Mức hoàn thành, Bằng chứng) và *Task Assignment* (cột: Thành viên, Công việc, Mã T/N).

### 3.2 `firmware/shared/GhProtocol`

**`library.json`:** `{"name":"GhProtocol","version":"1.0.0"}`.

**`src/gh_protocol.h`** (viết đầy đủ, dùng đúng như sau):
```cpp
#pragma once
#include <stdint.h>

#define GH_PROTOCOL_VERSION 1
#define GH_NODE_ID_TRAY1    1
#define GH_STATUS_DHT_OK    (1u << 0)
#define GH_STATUS_SOIL_OK   (1u << 1)

typedef struct __attribute__((packed)) {
  uint8_t  version;       // GH_PROTOCOL_VERSION
  uint8_t  node_id;       // GH_NODE_ID_TRAY1
  uint32_t seq;           // increments per packet
  float    temperature;   // deg C, NAN if read failed
  float    humidity;      // %RH
  uint16_t soil_raw;      // ADC1 raw 0..4095
  uint8_t  soil_pct;      // 0..100 calibrated
  uint8_t  status;        // GH_STATUS_* bits
  uint32_t uptime_s;
} GhSensorPacket;
```

### 3.3 `firmware/sensor_node` (Owner: A)

**`platformio.ini`:**
```ini
[env:sensor_node]
platform = espressif32
board = nodemcu-32s            ; VERIFY: đổi nếu ESP32 dư là dòng khác
framework = arduino
monitor_speed = 115200
lib_extra_dirs = ../shared
lib_deps =
    robtillaart/DHT20          ; VERIFY tên thư viện DHT20 trên PlatformIO Registry
```

**`include/config.example.h`:** `ESPNOW_CHANNEL` (mặc định 6), `CENTRAL_MAC` (mảng 6 byte, TODO điền MAC YoloUNO), `SEND_INTERVAL_MS` = 2000, `SOIL_ADC_PIN` (chỉ chân ADC1, ví dụ 34; ghi chú *không dùng ADC2*), `SOIL_RAW_DRY`, `SOIL_RAW_WET` (giá trị tạm, TODO hiệu chuẩn), `I2C_SDA`, `I2C_SCL`.

**`src/main.cpp`:** `setup()` gọi `sensors_init()` và `espnow_tx_init()`; `loop()` mỗi `SEND_INTERVAL_MS` đọc cảm biến, đóng gói `GhSensorPacket`, gọi `espnow_tx_send()`, in log. **Viết khung đầy đủ**, phần quy đổi và xử lý lỗi để `TODO(A)`.

**`sensors.*`:** `bool sensors_init()`, `bool sensors_read(float& t, float& h)`, `uint16_t soil_read_raw()`, `uint8_t soil_to_pct(uint16_t raw)` (nội suy tuyến tính giữa DRY/WET, kẹp 0–100; **viết đầy đủ hàm này**).

**`espnow_tx.*`:** `bool espnow_tx_init()` (WiFi STA, đặt channel, `esp_now_init`, thêm peer `CENTRAL_MAC`), `bool espnow_tx_send(const GhSensorPacket&)`. Phần thân để `TODO(A)` nhưng phải có đủ `#include` và biên dịch được.

### 3.4 `firmware/central_node` (Owner: A; OTA phối hợp C)

**`platformio.ini`:**
```ini
[env:yolo_uno]
platform = espressif32
board = esp32-s3-devkitc-1     ; VERIFY: tên board đúng của YoloUNO
framework = arduino
monitor_speed = 115200
lib_extra_dirs = ../shared
lib_deps =
    bblanchon/ArduinoJson@^7
; TODO(A) VERIFY: board_build.partitions phải có 2 phân vùng app cho OTA,
;   kiểm tra flash thực tế bằng `esptool flash_id` rồi chọn file phù hợp.
; TODO(A) VERIFY: thêm thư viện OTA/MQTT đúng theo sample CoreIOT (xem DECISIONS.md).
```

**`include/config.example.h`:** `WIFI_SSID`, `WIFI_PASS`, `API_KEY` (cho POST), `PIN_RELAY_FAN`, `PIN_RELAY_PUMP`, `RELAY_ACTIVE_LEVEL` (HIGH/LOW), `PUMP_MAX_RUN_MS` = 30000, `NODE_OFFLINE_MS` = 10000, `FW_VERSION` = "1.0.0", `COREIOT_HOST`, `COREIOT_PORT`, `COREIOT_TOKEN_YOLO`. Tất cả là giá trị giữ chỗ.

**`src/main.cpp`:** khởi tạo theo thứ tự `relay_init` → `wifi_connect` → `espnow_rx_init` → `web_server_begin` → `ota_begin`; `loop()` gọi `web_server_handle()`, `relay_tick()` (kiểm tra giới hạn bơm), `ota_loop()`. In MAC và `WiFi.channel()` ra Serial lúc khởi động (**viết đầy đủ**, để nhóm điền vào `ESPNOW_CHANNEL` và `CENTRAL_MAC`).

**`wifi_manager.*`:** `wifi_connect()`, `wifi_ensure_connected()` (tự kết nối lại), `int wifi_rssi()`.

**`espnow_rx.*`:** `espnow_rx_init()`, callback nhận gói (kiểm tra độ dài và `version`, lưu vào biến bản mới nhất kèm `millis()`), `bool espnow_rx_get(GhSensorPacket& out, uint32_t& age_ms)`, `bool node_online()` theo `NODE_OFFLINE_MS`.

**`relay_ctrl.*`:** `relay_init()`, `relay_set(Device dev, bool on)`, `bool relay_get(Device dev)`, `relay_tick()` với giới hạn thời gian bơm (**viết đầy đủ phần giới hạn bơm**, vì đây là cơ chế an toàn). `enum Device { DEV_FAN, DEV_PUMP }`.

**`web_server.*`:** dùng `WebServer` có sẵn của core (không thêm thư viện). Route đúng mục 5.2: `GET /`, `GET /api/state`, `POST /api/cmd`; POST kiểm tra header `X-API-Key`. Trang HTML đặt trong `PROGMEM`, có số liệu, hai nút, tự cập nhật bằng `fetch('/api/state')` mỗi 2 giây. **Viết đầy đủ `GET /api/state`** theo JSON ở mục 5.2 (dùng ArduinoJson); `POST /api/cmd` và HTML để khung với `TODO(A)`.

**`ota_service.*`:** chỉ là **stub không phụ thuộc thư viện ngoài**: `ota_begin()`, `ota_loop()`, `const char* ota_fw_version()`. Comment mô tả rõ luồng cần làm (kết nối CoreIOT bằng token `gh-yolo-central`, nhận thuộc tính chia sẻ `fw_title`, `fw_version`, `fw_size`, `fw_checksum`, tải gói, ghi phân vùng OTA, khởi động lại, báo `fw_version`). Ghi `TODO(A) VERIFY: làm theo sample OTA của CoreIOT`.

### 3.5 `gateway` (Owner: B)

**`requirements.txt`:**
```
requests
paho-mqtt>=2.0
streamlit
scikit-learn
pandas
numpy
joblib
python-dotenv
PyYAML
google-genai        # VERIFY: SDK Gemini hiện hành, không dùng gói google-generativeai đã cũ
flask               # chỉ cho tools/mock_yolo.py
pytest
```

**`.env.example`:**
```
COREIOT_HOST=            # VERIFY theo sample CoreIOT
COREIOT_PORT=1883
COREIOT_GATEWAY_TOKEN=
YOLO_BASE_URL=http://192.168.1.50
YOLO_API_KEY=
POLL_INTERVAL_S=2
GEMINI_API_KEY=
GEMINI_MODEL=            # điền tên model đang dùng
DB_PATH=data/gateway.db
ANOMALY_MODEL_PATH=models/anomaly.joblib
```

**`config/thresholds.yaml`:** theo mục 5.5 (các ngưỡng bật/tắt bơm, quạt, cảnh báo). Gateway **không** dùng file này để tự điều khiển, chỉ để hiển thị và đối chiếu; ghi chú rõ điều này ở đầu file.

**`gateway/config.py`:** dataclass `Settings` nạp từ `.env` (python-dotenv) và `thresholds.yaml`. **Viết đầy đủ.**

**`gateway/yolo_client.py`:**
```python
class YoloClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 3.0): ...
    def get_state(self) -> dict | None: ...           # GET /api/state, None nếu lỗi
    def send_cmd(self, device: str, on: bool) -> dict: ...  # POST /api/cmd, header X-API-Key
```
Viết đầy đủ (requests, timeout, bắt lỗi, retry đơn giản).

**`gateway/coreiot_client.py`:** class `CoreIotClient` dùng `paho.mqtt.client` **phiên bản 2.x**, tạo bằng `mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)`. Phương thức: `connect()`, `publish_telemetry(values: dict, ts_ms: int | None)`, `set_rpc_handler(callback)`, `reply_rpc(request_id, payload)`, tự kết nối lại (`loop_start`, `reconnect_delay_set`). Username = token, password rỗng, topic theo mục 5.3, 5.4. Khung có `TODO(B)` ở chỗ xử lý chi tiết.

**`gateway/store.py`:** SQLite, hàm `init_db()`, `insert_reading(...)`, `insert_command(source, device, on, result)`, `latest(n)`, `history(minutes)`. **Viết đầy đủ** (schema `readings(ts, temperature, humidity, soil_moisture, fan, pump, node_online, anomaly, anomaly_score)` và `commands(ts, source, device, on, result)`).

**`gateway/anomaly.py`:** `build_features(window: list[dict]) -> np.ndarray` (đặc trưng gốc + mức thay đổi trong cửa sổ), `class AnomalyDetector` với `load()`, `score(features) -> tuple[bool, float]`. Nếu chưa có model: trả `(False, 0.0)` và log cảnh báo. `TODO(B)` cho phần đặc trưng nâng cao.

**`gateway/assistant.py`:** `build_prompt(state, crop, question) -> str`, `ask(...) -> dict`, và hàm **`validate_action(action) -> dict | None`** (**viết đầy đủ**: chỉ chấp nhận `device` ∈ {fan, pump}, `on` kiểu bool, mọi thứ khác trả `None`). Gọi Gemini để khung `TODO(B)` (trả JSON theo mục 6.6 kế hoạch, có timeout và xử lý lỗi).

**`gateway/main.py`:** vòng lặp theo mục 6.3 kế hoạch: poll YoloUNO → lưu → AI → publish → xử lý RPC. RPC handler ánh xạ `setFan`/`setPump`/`getStatus` sang `YoloClient`. **Viết khung đầy đủ**, chi tiết xử lý lỗi để `TODO(B)`. Chạy bằng `python -m gateway.main`.

**`ui/app.py`:** Streamlit bốn tab (Giám sát, Điều khiển, Bất thường, Trợ lý) đọc SQLite qua `store.py`. Tab Giám sát hiển thị số liệu mới nhất + đồ thị thật từ `history()`. Các tab còn lại có khung và `TODO(B)`. Nút điều khiển gọi `YoloClient.send_cmd` và ghi `commands` với `source="ui"`. Tab Trợ lý có ô chọn loại nông sản, ô chat, và nút **Xác nhận** trước khi thực thi `action`.

**`scripts/collect_data.py`:** thu dữ liệu từ `YoloClient` theo chu kỳ vào CSV trong `data/` (viết đầy đủ). **`scripts/train_anomaly.py`:** đọc CSV, huấn luyện `IsolationForest`, lưu bằng joblib (khung + `TODO(B)` chọn đặc trưng/tham số).

**`tests/`:** `test_assistant_validate.py` (viết đầy đủ, kiểm tra hợp lệ/không hợp lệ), `test_anomaly_features.py` và `test_yolo_client.py` (khung có ít nhất một test chạy qua được; `test_yolo_client` dùng `mock_yolo` hoặc mock `requests`).

### 3.6 `tools`

**`mock_yolo.py`:** Flask giả lập đúng `GET /api/state` và `POST /api/cmd` (kiểm tra `X-API-Key`), dữ liệu random-walk quanh 27 °C / 70 %RH / 50 %; lệnh làm thay đổi `fan`/`pump`. **Viết đầy đủ**, chạy `python tools/mock_yolo.py` (cổng 8080).

**`send_fake_telemetry.py`:** gửi telemetry giả theo mục 5.3 lên CoreIOT bằng token từ `.env` (có thể ép `soil_moisture` thấp để thử RuleChain). **Viết đầy đủ.**

### 3.7 `coreiot` (Owner: C)

**`README.md`:** hướng dẫn từng bước: tạo 2 device (`gh-gateway`, `gh-yolo-central`), lấy token, tạo dashboard từ template, xuất JSON, cấu hình cảnh báo, thiết lập OTA. Để trống phần chi tiết cho C điền.

**`rulechain_design.md`:** bảng các luật R1 đến R4 theo mục 5.5 (điều kiện, node dự kiến, hành động RPC/cảnh báo), có cột "Trạng thái" và "Bằng chứng".

---

## 4. Thư viện được phép

- **Firmware:** core Arduino-ESP32 (WiFi, esp_now, WebServer, Wire), `ArduinoJson`, thư viện DHT20. Thư viện OTA/MQTT của CoreIOT: **chỉ thêm sau khi VERIFY** theo sample CoreIOT.
- **Python:** danh sách trong `requirements.txt` ở mục 3.5.

---

## 5. Lệnh kiểm tra nhanh (đưa vào README)

```bash
# Firmware (cần cài PlatformIO)
cp firmware/sensor_node/include/config.example.h  firmware/sensor_node/include/config.h
cp firmware/central_node/include/config.example.h firmware/central_node/include/config.h
pio run -d firmware/sensor_node
pio run -d firmware/central_node

# Gateway
python -m venv .venv && source .venv/bin/activate
pip install -r gateway/requirements.txt
cp gateway/.env.example gateway/.env
python tools/mock_yolo.py &                       # giả lập YoloUNO
cd gateway && python -m pytest -q
streamlit run ui/app.py
```

Ghi chú Linux: nạp firmware có thể cần thêm người dùng vào nhóm `dialout` (hoặc cấu hình udev) để có quyền cổng Serial.

---

## 6. Gợi ý Git cho skeleton

1. Tạo repo, commit skeleton lên `main` thành các commit nhỏ theo thư mục (`docs`, `firmware`, `gateway`, `tools`, `coreiot`).
2. Tạo sẵn ba branch `feat/a-firmware`, `feat/b-gateway`, `feat/c-coreiot`.
3. Không commit file `.env` hay `config.h` thật.

---

## 7. Tiêu chí hoàn thành (phải kiểm tra trước khi báo xong)

- [ ] `pio run -d firmware/sensor_node` và `pio run -d firmware/central_node` biên dịch thành công (sau khi sao chép `config.example.h` thành `config.h`).
- [ ] `python -m compileall gateway tools` không lỗi.
- [ ] `cd gateway && python -m pytest -q` chạy xong, các test viết đầy đủ đều qua.
- [ ] `python tools/mock_yolo.py` chạy, `curl localhost:8080/api/state` trả JSON đúng mục 5.2.
- [ ] `python -m gateway.main` (với `YOLO_BASE_URL` trỏ vào mock, CoreIOT chưa cấu hình) khởi động mà không văng lỗi, và log rõ việc thiếu cấu hình CoreIOT thay vì crash.
- [ ] `streamlit run ui/app.py` mở được, tab Giám sát hiển thị dữ liệu từ mock.
- [ ] Không có token, key, mật khẩu trong repo (`git grep -nEi "token|password|api_key"` chỉ ra file mẫu và tên biến).
- [ ] Mọi `TODO` có thẻ chủ sở hữu; mọi mục chưa xác nhận có chữ `VERIFY` và nằm trong `docs/DECISIONS.md`.
- [ ] Cuối cùng, in ra danh sách file đã tạo, các mục VERIFY còn mở, và những chỗ bạn buộc phải suy đoán.
