# Thiết kế RuleChain (Owner: C)

Nguồn điều kiện: mục 5.5 kế hoạch. **Logic tự động nằm ở đây, không nằm ở Gateway** để tránh hai nơi cùng đóng relay.

- Đích RPC: device `gh-gateway` (method `setFan` / `setPump`).
- RuleChain nhận telemetry từ `gh-gateway` (cùng originator).
- Dùng hai ngưỡng bật/tắt (trễ) để tránh relay đóng ngắt liên tục.

## Bảng luật (T12)

| Mã | Điều kiện | Node dự kiến | Hành động | Trạng thái | Bằng chứng |
|---|---|---|---|---|---|
| R1 | `node_online = true` **và** `soil_moisture < 40` **và** `pump_state = false` | Script/Filter → RPC call request | `setPump(true)` | `TODO(C)` | `docs/evidence/T12/` |
| R2 | `node_online = true` **và** `soil_moisture >= 55` **và** `pump_state = true` | Script/Filter → RPC call request | `setPump(false)` | `TODO(C)` | `docs/evidence/T12/` |
| R3 | `temperature > 32` **và** `fan_state = false` | Script/Filter → RPC call request | `setFan(true)` | `TODO(C)` | `docs/evidence/T12/` |
| R4 | `temperature <= 30` **và** `fan_state = true` | Script/Filter → RPC call request | `setFan(false)` | `TODO(C)` | `docs/evidence/T12/` |

## Cảnh báo (T13, tách khỏi 4 luật điều khiển)

| Mã | Điều kiện | Node dự kiến | Hành động | Trạng thái | Bằng chứng |
|---|---|---|---|---|---|
| A1 | `temperature > 38` **hoặc** `anomaly = true` | Filter → Send Email (hoặc REST API Telegram) | Gửi cảnh báo | `TODO(C)` | `docs/evidence/T13/` |

## Ghi chú triển khai

- **An toàn khi mất node:** YoloUNO trả `null` cho `temperature`, `humidity`, `soil_moisture` khi `node_online = false`. Gateway **không** publish các trường đo và **không** đưa mẫu đó vào AI; chỉ publish `{"node_online": false}`. R1/R2 bắt buộc có thêm `node_online = true`, nếu không RuleChain có thể hiểu `null`/thiếu dữ liệu là "đất khô" và bật bơm sai.
- `fan_state` / `pump_state` được gửi trong **cùng** bản tin telemetry để tránh gửi lệnh lặp (mục 5.5).
- Nếu RuleChain gửi RPC khi Gateway đang offline, RPC sẽ mất; ghi nhận trong báo cáo (hạn chế đã gặp).
- Sau khi chỉnh ngưỡng thực tế, cập nhật cả `gateway/config/thresholds.yaml` (chỉ để hiển thị) và RuleChain (nơi thực thi), rồi ghi vào `docs/DECISIONS.md`.
- Xuất file: `coreiot/exports/rulechain.json`.

`TODO(C): điền tên node thực tế trên CoreIOT (có thể khác "Script/Filter" tuỳ phiên bản server).`
