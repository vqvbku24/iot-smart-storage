# Handoff firmware A cho B/C — 2026-11-09

## Hợp đồng giữ nguyên

`GhSensorPacket` v1 vẫn 22 byte, `GET /api/state`, `POST /api/cmd`, `X-API-Key`, key JSON/null/error hiện hành không đổi. Central lấy header custom bằng `collectHeaders`. Khi sensor offline (`age >= NODE_OFFLINE_MS`) hoặc nhóm sensor invalid, số đo tương ứng là JSON null. Khi calibration chưa xác nhận, `soil_moisture` null dù ADC có số; B/C không biến null/missing thành 0. `fan`/`pump` là commanded state, không phải contact feedback.

## Việc B/C cần xử lý

- B: khi có board/IP/key được chia sẻ riêng, chạy `YoloClient` với WebServer thật, test 401/400/503/null/timeout; kiểm Gateway khi Central HTTP mất hẳn (hiện chỉ log/return, chưa chắc publish reachability). Mock B có lỗi khác firmware (`bad_device` so với `bad_json`) và chưa có `relay_disabled`; A giữ nguyên mock.
- C: RuleChain chỉ dùng mẫu online, đủ trường và mới; không ép null thành 0. Chốt chính sách bơm sau timeout (ON mới hiện vẫn được phép), maintenance error trong OTA, và cập nhật README: channel chỉ đặt ở Sensor, Central theo router. Fixed channel không tự discovery.
- C→A cho T14: sample CoreIOT đúng URL/commit/project/version; device profile, transport/TLS/topics/chunk framing, metadata/title/version/size/checksum algorithm/status; cách gán package. A còn cần chip/flash/partition runtime trên YoloUNO thật. Token gửi riêng, không đưa vào docs/log.
- A→B/C khi có board: IP Central, MAC STA hai board, channel, kết quả hiệu chuẩn, relay pin/polarity/tải giả, HTTP fixtures khử secret, latency/deadline, log seq/epoch, hash image nạp. Hiện chưa có các số đo này.

Không thay wire/HTTP/telemetry/policy điều khiển trong phiên này. Đề xuất pump OFF khi sensor lỗi, latch/cooldown, maintenance error, auto-channel discovery vẫn pending cần B/C đồng ý trước khi đổi semantics. P4 hai chiều và P5b OTA thật bị chặn bởi board/server; P0–P3 code/host và P5a chuẩn bị đã làm ở mức ghi trong kết quả test.
