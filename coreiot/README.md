# CoreIOT - hướng dẫn cấu hình (Owner: C)

Tài liệu này là khung. C điền chi tiết (ảnh, tên server, token, file xuất) khi làm thật.

> **Lưu ý:** Server CoreIOT dùng chung của môn học. Mọi thông tin đăng nhập/token **không** commit vào repo.

## 1. Tạo hai device

| Device | Dùng ở | Vai trò |
|---|---|---|
| `gh-gateway` | Gateway Python | Nhận telemetry (5.3), nhận RPC (5.4), là đích của RuleChain |
| `gh-yolo-central` | YoloUNO firmware | Nhận firmware OTA, báo `fw_version` |

Các bước:

1. Đăng nhập CoreIOT → **Devices** → **+** → tạo `gh-gateway`.
2. Mở device → **Details** → copy **access token** → dán vào `gateway/.env` (`COREIOT_GATEWAY_TOKEN`).
3. Tạo tiếp `gh-yolo-central`, copy token → dán vào `firmware/central_node/include/config.h` (`COREIOT_TOKEN_YOLO`).
4. Ghi `COREIOT_HOST` / `COREIOT_PORT` vào `.env` và `config.h` (VERIFY theo sample môn học).

`TODO(C): chụp ảnh 2 device + phần token đã che, lưu docs/evidence/T08/ và T14/.`

## 2. Kiểm tra telemetry

Chạy từ repo:

```bash
python tools/send_fake_telemetry.py --soil 35 --count 10 --interval 2
```

Mở device `gh-gateway` → **Latest telemetry**. Phải thấy các key ở mục 5.3:
`temperature`, `humidity`, `soil_moisture`, `fan_state`, `pump_state`,
`node_online`, `anomaly`, `anomaly_score`.

Khi sensor node offline, Gateway chỉ gửi `{"node_online": false}` (không gửi số 0 cho các trường đo). Dashboard/alert cần xử lý trường hợp thiếu dữ liệu, không coi là 0.

`TODO(C): ảnh màn hình latest telemetry -> docs/evidence/T08/.`

## 3. Dashboard (T11)

1. **Dashboards** → **+** → chọn template phù hợp (hoặc dashboard trống).
2. Thêm widget:
   - Time series: `temperature`, `humidity`, `soil_moisture`.
   - Latest value / indicator: `fan_state`, `pump_state`, `node_online`, `anomaly`.
   - Control widget gọi RPC `setFan` / `setPump` (đích: `gh-gateway`).
   - Card/entity: `fw_version` của `gh-yolo-central`.
3. **Export dashboard JSON** → lưu `coreiot/exports/dashboard.json`.

`TODO(C): xuất file + ảnh dashboard -> docs/evidence/T11/.`

## 4. RuleChain (T12)

Thiết kế chi tiết ở [`rulechain_design.md`](rulechain_design.md).

1. **Rule chains** → **+** → tạo chain (ví dụ `gh-rules`).
2. Thêm node **Filter/Script** kiểm tra điều kiện (mục 5.5). R1/R2 bắt buộc có `node_online = true`.
3. Thêm node **RPC call request** tới device `gh-gateway`:
   - `setPump` / `setFan`, params `true`/`false`.
4. Nối input → filter → RPC → output.
5. Gán RuleChain làm **root** hoặc gắn vào device profile.
6. **Export RuleChain JSON** → lưu `coreiot/exports/rulechain.json`.

`TODO(C): xuất file + ảnh + log kích hoạt -> docs/evidence/T12/.`

## 5. Cảnh báo (T13)

- Ưu tiên node **Send Email** nếu server cho phép. **Kiểm tra sớm** (tuần 11).
- Nếu không: dùng **REST API Call** tới Telegram Bot API (hoặc webhook tương đương).
- Điều kiện: `temperature > 38` hoặc `anomaly = true`.

`TODO(C) VERIFY: server có cấu hình mail không (docs/DECISIONS.md). Lưu ảnh email/Telegram -> docs/evidence/T13/.`

## 6. OTA (T14, phía server)

1. Build firmware central_node (đã cấu hình đúng partitions có 2 app partition).
2. **OTA updates** / device `gh-yolo-central` → upload gói firmware.
3. Gán package cho device, theo dõi trạng thái.
4. Xác nhận `fw_version` trên dashboard đổi từ phiên bản cũ sang mới.

`TODO(A/C) VERIFY: làm theo sample OTA của CoreIOT. Ảnh trước/sau + log Serial -> docs/evidence/T14/.`

## 7. Checklist bằng chứng

- [ ] `exports/dashboard.json`
- [ ] `exports/rulechain.json`
- [ ] Ảnh 2 device (đã che token)
- [ ] Ảnh latest telemetry
- [ ] Ảnh dashboard + nút điều khiển hoạt động
- [ ] Ảnh email/Telegram cảnh báo
- [ ] Ảnh OTA + `fw_version` trước/sau
