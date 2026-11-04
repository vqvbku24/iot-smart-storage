# Hợp đồng giao tiếp (chép nguyên mục 5 của kế hoạch)

> Nguồn sự thật: `docs/KE_HOACH_DU_AN.md` mục 5. Ai đổi key/trường/đường dẫn phải báo cả nhóm trước.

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

## Ghi chú triển khai đã chốt (không thay đổi hợp đồng gốc)

- **Khi `node_online = false`:** YoloUNO trả `null` cho `temperature`, `humidity`, `soil_moisture` trong `GET /api/state` (không trả `0`). Gateway chỉ publish `{"node_online": false}` lên CoreIOT và bỏ mẫu đó khỏi cửa sổ AI. RuleChain R1/R2 có thêm điều kiện `node_online = true`.
- Lý do: tránh RuleChain hiểu `soil_moisture = 0` là "đất khô" và tự bật bơm khi mất kết nối sensor node.
- Khi node online nhưng một cảm biến lỗi, trường tương ứng cũng là `null`/bị bỏ khỏi telemetry thay vì gửi `0`.

