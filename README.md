# Hệ thống giám sát và bảo quản nông sản thông minh (IoT Smart Storage)

Hệ thống IoT giám sát nhiệt độ, độ ẩm không khí và độ ẩm đất của khay nông sản, điều khiển quạt/bơm, phát hiện bất thường bằng AI và đẩy dữ liệu lên CoreIOT.

- **Sensor Node**: ESP32 (NodeMCU) + DHT20 + cảm biến độ ẩm đất → gửi gói ESP-NOW.
- **Central Node**: YoloUNO (ESP32-S3) → nhận ESP-NOW, web server/API, relay, OTA.
- **Gateway**: Python trên PC → poll HTTP, lưu SQLite, AI (IsolationForest), MQTT CoreIOT, Streamlit, trợ lý LLM.
- **Cloud**: CoreIOT → dashboard, RuleChain, cảnh báo, OTA server.

## Kiến trúc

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

Hai đường đi tách biệt:

1. **Dữ liệu & điều khiển (T08):** Sensor → ESP-NOW → YoloUNO → HTTP → Gateway → MQTT → CoreIOT; chiều ngược: CoreIOT RPC → Gateway → HTTP POST → YoloUNO → relay.
2. **OTA (T14):** YoloUNO ↔ CoreIOT trực tiếp (MQTT/HTTP theo sample OTA của CoreIOT).

Hợp đồng giao tiếp đầy đủ: [`docs/PROTOCOL.md`](docs/PROTOCOL.md). Kế hoạch gốc: [`docs/KE_HOACH_DU_AN.md`](docs/KE_HOACH_DU_AN.md).

## Yêu cầu

**Phần cứng**

| Khối | Thiết bị |
|---|---|
| Sensor Node | ESP32 NodeMCU + DHT20 (I2C 0x38) + cảm biến độ ẩm đất analog (chân ADC1) |
| Central Node | YoloUNO (ESP32-S3) + module relay + quạt mini + bơm mini |
| Gateway | Laptop/PC cùng mạng WiFi LAN với YoloUNO |
| Mạng | Router 2.4 GHz cố định channel (ví dụ 6) |

**Phần mềm:** PlatformIO (VS Code hoặc CLI), Python 3.10+, Git.

> Lưu ý: không dùng WiFi trường (thường chặn client-to-client) để demo. ESP32 không dùng 5 GHz.

## Chạy nhanh

### 0. Clone và tạo file cấu hình

```bash
git clone <repo-url> iot-smart-storage
cd iot-smart-storage

cp firmware/sensor_node/include/config.example.h  firmware/sensor_node/include/config.h
cp firmware/central_node/include/config.example.h firmware/central_node/include/config.h
cp gateway/.env.example gateway/.env
```

Điền MAC YoloUNO, WiFi, API key, token CoreIOT trong các file vừa copy. **Không commit** `.env` và `config.h`.

> Windows PowerShell: thay `cp a b` bằng `Copy-Item a b`; thay `source .venv/bin/activate` bằng `.venv\Scripts\activate`.

### 1. Firmware (Owner: A)

```bash
pip install platformio                            # nếu chưa có PlatformIO CLI
pio run -d firmware/sensor_node
pio run -d firmware/central_node
pio run -d firmware/sensor_node -t upload      # nạp Sensor Node
pio run -d firmware/central_node -t upload     # nạp YoloUNO
pio device monitor -d firmware/central_node    # xem MAC + WiFi channel
```

Lấy MAC và channel in ra Serial để điền `CENTRAL_MAC` (Sensor Node) và `ESPNOW_CHANNEL` (cả hai).

### 2. Giả lập YoloUNO (không cần phần cứng)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r gateway/requirements.txt

python tools/mock_yolo.py           # http://localhost:8080
curl http://localhost:8080/api/state
```

Mock kiểm tra header `X-API-Key`; khóa mặc định là `dev-key` (đổi bằng biến môi trường `YOLO_API_KEY`).

### 3. Gateway (Owner: B)

```bash
cd gateway
python -m pytest -q                 # test
python -m gateway.main              # chạy nền: poll → SQLite → AI → CoreIOT
streamlit run ui/app.py             # UI 4 tab
```

Chạy gateway từ thư mục `gateway/` để `python -m gateway.main` tìm đúng package.
Nếu chưa cấu hình CoreIOT, gateway vẫn chạy và log rõ "CoreIOT chưa cấu hình" thay vì crash.

### 4. CoreIOT (Owner: C)

Xem [`coreiot/README.md`](coreiot/README.md): tạo 2 device `gh-gateway` và `gh-yolo-central`, lấy token, dashboard, RuleChain, cảnh báo, OTA.

### 5. Gửi telemetry giả (cho C dựng dashboard)

```bash
python tools/send_fake_telemetry.py --soil 25 --count 20 --interval 2
```

## Kiểm tra nhanh

```bash
# Firmware (cần PlatformIO)
pio run -d firmware/sensor_node
pio run -d firmware/central_node

# Python
python -m compileall gateway tools
cd gateway && python -m pytest -q
python tools/mock_yolo.py &                       # từ repo root
cd gateway && python -m gateway.main              # từ thư mục gateway
cd gateway && streamlit run ui/app.py
```

Ghi chú Linux: nạp firmware có thể cần thêm user vào nhóm `dialout` (hoặc cấu hình udev) để có quyền cổng Serial.

## Lấy token CoreIOT

1. Đăng nhập CoreIOT (server của môn học).
2. Tạo device `gh-gateway` (gateway Python) và `gh-yolo-central` (YoloUNO/OTA).
3. Mở device → **Copy access token**.
4. Dán token vào `gateway/.env` (`COREIOT_GATEWAY_TOKEN`) và `config.h` của central node (`COREIOT_TOKEN_YOLO`).
5. Điền `COREIOT_HOST` / `COREIOT_PORT` theo sample CoreIOT của môn học.

## Phân công

| Thành viên | Phạm vi | Điểm |
|---|---|---|
| **A** | Firmware: Sensor Node, YoloUNO, ESP-NOW, web server (T06, T07), OTA firmware (T14) | 2.5 + 2.0 |
| **B** | Gateway Python + AI: T08, T09, T10, N01 | 3.0 + 1.0 bonus |
| **C** | CoreIOT + báo cáo + tích hợp: T11, T12, T13, OTA phía server, tài liệu | 2.5 |

Chi tiết: [`docs/KE_HOACH_DU_AN.md`](docs/KE_HOACH_DU_AN.md) mục 7.

## Cấu trúc repo

```
docs/        kế hoạch, protocol, quyết định, mẫu báo cáo, bằng chứng
firmware/    PlatformIO: shared protocol, sensor_node, central_node
gateway/     Python gateway, Streamlit UI, script thu thập/huấn luyện, test
tools/       mock_yolo.py, send_fake_telemetry.py
coreiot/     hướng dẫn + thiết kế RuleChain + file xuất
```

## Ghi chú

- `PIN_RELAY_FAN` / `PIN_RELAY_PUMP` mặc định `-1` (relay bị vô hiệu hoá) cho tới khi A xác nhận chân thật từ sơ đồ YoloUNO. Không dùng GPIO22–25 (ESP32-S3 không có).
- Khi sensor node offline, API trả `null` cho số liệu đo; Gateway chỉ publish `node_online = false` và bỏ mẫu khỏi AI. RuleChain R1/R2 phải có `node_online = true`.
- Các mục cần kiểm chứng trên phần cứng/server thật được đánh dấu `VERIFY` trong code và tổng hợp tại [`docs/DECISIONS.md`](docs/DECISIONS.md).
- Mọi `TODO` trong code có thẻ chủ sở hữu: `TODO(A)`, `TODO(B)`, `TODO(C)`.
- Mức độ sử dụng công cụ AI ghi tại [`docs/AI_USAGE.md`](docs/AI_USAGE.md).
