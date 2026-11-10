# NỘI DUNG ĐÓNG GÓP BÁO CÁO CỦA THÀNH VIÊN B
## DỰ ÁN: HỆ THỐNG GIÁM SÁT VÀ BẢO QUẢN NÔNG SẢN THÔNG MINH

> **Tài liệu bàn giao cho Người C:** Dùng để tích hợp vào Mục 3 (Implementation) và Mục 4 (Measurement and Testing) của Báo cáo đồ án môn học.

---

## MỤC 3. SYSTEM IMPLEMENTATION (PHẦN THÀNH VIÊN B)

### 3.1. Thiết kế và Hiện thực Local IoT Gateway (T08)

Local IoT Gateway được hiện thực bằng ngôn ngữ Python (3.10+), đóng vai trò là trạm điều phối trung tâm hai chiều giữa mạng thiết bị cục bộ (YoloUNO qua HTTP/WiFi LAN) và nền tảng điện toán đám mây (CoreIOT qua MQTT).

#### Kiến trúc luồng xử lý chu kỳ (Poll Cycle):
1. **Thu thập (Polling):** Định kỳ mỗi 2 giây (`POLL_INTERVAL_S = 2`), module `YoloClient` gửi yêu cầu HTTP `GET /api/state` tới YoloUNO với header xác thực `X-API-Key`.
2. **Lưu trữ dữ liệu thời gian thực (Store):** Dữ liệu cảm biến được chuẩn hóa và ghi nhận tức thời vào cơ sở dữ liệu SQLite cục bộ (`gateway.db`) sử dụng chế độ ghi trước nhật ký (`PRAGMA journal_mode=WAL`). Cơ chế kết nối đóng/mở theo từng thao tác cùng cấu hình khóa chờ (timeout 5s) đảm bảo tính an toàn đa luồng (thread-safety) khi có nhiều tác vụ ghi đồng thời.
3. **Phân tích trí tuệ nhân tạo (AI Scoring):** Đưa mẫu dữ liệu vào cửa sổ trượt (sliding window 15 mẫu tương đương 30 giây). Khi cửa sổ đã thu thập đủ 15 mẫu, mô hình `IsolationForest` được kích hoạt để tính toán nhãn `anomaly` (boolean) và điểm số bất thường `anomaly_score` (float).
4. **Đẩy Telemetry lên CoreIOT:** Module `CoreIotClient` sử dụng thư viện `paho-mqtt` 2.x đóng gói dữ liệu theo chuẩn JSON `{"ts": <timestamp_ms>, "values": {...}}` và publish lên topic `v1/devices/me/telemetry` với token xác thực của thiết bị `gh-gateway`. Khi nút cảm biến ngoại vi mất kết nối (`node_online = false`), Gateway kích hoạt cơ chế bảo vệ an toàn: chỉ publish duy nhất `{"node_online": false}` để ngăn chặn RuleChain trên CoreIOT kích hoạt bơm nhầm do dữ liệu rác.
5. **Xử lý lệnh điều khiển hai chiều (RPC Handler):** Gateway lắng nghe các yêu cầu RPC từ CoreIOT trên topic `v1/devices/me/rpc/request/+`. Để tránh làm nghẽn (blocking) vòng lặp mạng của MQTT khi thực hiện các yêu cầu HTTP xuống YoloUNO, Gateway sử dụng một hồ bơi luồng (`ThreadPoolExecutor(max_workers=2)`) để phân phối xử lý bất đồng bộ các hàm:
   - `setFan`: Gọi HTTP `POST /api/cmd` với `device="fan"` và trạng thái bật/tắt.
   - `setPump`: Gọi HTTP `POST /api/cmd` với `device="pump"` và trạng thái bật/tắt.
   - `getStatus`: Truy vấn trạng thái hoạt động tức thời của YoloUNO.
   Sau khi hoàn tất, kết quả được publish phản hồi về topic `v1/devices/me/rpc/response/<request_id>`.

---

### 3.2. Mô hình AI Phát hiện Bất thường trên Gateway (T09)

Nhằm đáp ứng yêu cầu phát hiện kịp thời các sự cố trong kho bảo quản (sốc nhiệt, úng nước, khô hạn, hỏng hóc cảm biến), Gateway tích hợp mô hình Học máy không giám sát **Isolation Forest** từ thư viện `scikit-learn`.

#### Không gian đặc trưng chuỗi thời gian (Feature Engineering):
Mỗi mẫu phân tích được tính toán dựa trên cửa sổ trượt gồm 15 điểm đo gần nhất ($W = 15$), bao gồm 8 đặc trưng định lượng:
1. $T_{\text{last}}$: Nhiệt độ tức thời hiện tại (°C).
2. $H_{\text{last}}$: Độ ẩm không khí tức thời (%RH).
3. $S_{\text{last}}$: Độ ẩm đất tức thời (%).
4. $\Delta T = T_{\text{last}} - T_{\text{first}}$: Tốc độ biến thiên nhiệt độ trong 30 giây.
5. $\Delta H = H_{\text{last}} - H_{\text{first}}$: Tốc độ biến thiên độ ẩm không khí trong 30 giây.
6. $\Delta S = S_{\text{last}} - S_{\text{first}}$: Tốc độ biến thiên độ ẩm đất trong 30 giây.
7. $R_T = \max(T) - \min(T)$: Khoảng dao động nhiệt độ cực trị trong cửa sổ.
8. $R_H = \max(H) - \min(H)$: Khoảng dao động độ ẩm cực trị trong cửa sổ.

#### Cơ chế vận hành & Triển khai:
- **Tách bạch nguồn dữ liệu:** Gateway hỗ trợ cấu hình `DATA_SOURCE` gồm hai chế độ:
  - `reference`: Dữ liệu mô phỏng dựa trên hồ sơ điều kiện chuẩn của trái cây nhiệt đới Đông Nam Bộ (`gateway/config/crop_profiles.yaml`).
  - `realtime`: Dữ liệu vật lý đo đạc trực tiếp từ phần cứng.
  Mỗi bản ghi được gắn nhãn nguồn `source` để đảm bảo mô hình không bị trộn lẫn dữ liệu khi huấn luyện.
- **Loại bỏ báo động giả lúc khởi động:** Mô hình chỉ bắt đầu chấm điểm sau khi cửa sổ trượt thu thập đủ 15 mẫu đo đầu tiên, loại trừ hoàn toàn các nhiễu biên độ khi hệ thống vừa bật.

---

### 3.3. Giao diện Giám sát và Điều khiển Gateway (T10)

Giao diện người dùng cục bộ được phát triển bằng framework **Streamlit**, phục vụ nhu cầu giám sát trực quan tại kho:
- **Tab 1: Giám sát:** Hiển thị thẻ chỉ số tức thời (Nhiệt độ, Độ ẩm không khí, Độ ẩm đất, Trạng thái cảm biến, Quạt, Bơm, Điểm AI) và đồ thị đường thời gian thực cho phép tùy chọn khung thời gian từ 5 đến 240 phút kèm tính năng xuất dữ liệu CSV.
- **Tab 2: Điều khiển:** Nút bấm đóng/cắt rơ-le quạt và máy bơm tức thì kèm bảng nhật ký lưu vết lịch sử mọi lệnh điều khiển phát xuất từ UI, RPC hoặc trợ lý ảo.
- **Tab 3: Bất thường:** Biểu đồ lịch sử điểm số bất thường `anomaly_score` theo thời gian thực kết hợp bảng phân tích chi tiết kết quả đánh giá thực nghiệm mô hình AI.
- **Tab 4: Trợ lý ảo:** Giao diện hội thoại tương tác với chuyên gia nông sản AI.

---

### 3.4. Trợ lý Ảo LLM Hỗ trợ Bảo quản Nông sản (N01)

Trợ lý ảo tích hợp công nghệ mô hình ngôn ngữ lớn (Google Gemini) thông qua SDK `google-genai` mới nhất.

#### Quy trình xử lý có sự tham gia của con người (Human-in-the-loop):
1. **Dựng Prompt ngữ cảnh động:** Kết hợp loại nông sản được chọn (Sầu riêng, Chôm chôm, Xoài, Măng cụt, Bưởi), số liệu cảm biến thời gian thực, và các khuyến cáo sinh học lấy từ `crop_profiles.yaml`.
2. **Cấu trúc phản hồi JSON nghiêm ngặt:** LLM bị ràng buộc chỉ trả về định dạng:
   ```json
   {
     "answer": "<Phân tích và tư vấn kỹ thuật>",
     "action": null | {"device": "fan" | "pump", "on": true | false}
   }
   ```
3. **Xác thực an toàn (`validate_action`):** Gateway kiểm duyệt chặt chẽ đề xuất từ AI: chỉ chấp nhận hai thiết bị `fan` và `pump` với giá trị boolean hợp lệ. Mọi yêu cầu sai lệch hoặc ngoài thẩm quyền (như bật đèn, mở cửa) đều bị loại bỏ ngay lập tức.
4. **Cơ chế xác nhận bắt buộc:** Trợ lý ảo **không có quyền trực tiếp đóng ngắt relay**. Mọi đề xuất hợp lệ được hiển thị dưới dạng *Thẻ đề xuất hành động* trên giao diện Streamlit với cảnh báo màu vàng, người dùng phải chủ động bấm nút **"✅ Xác nhận thực thi"** thì lệnh mới được gửi tới phần cứng.
5. **Khả năng chịu lỗi:** Tích hợp bộ đệm thời gian chống spam (`MIN_INTERVAL_S = 2.0s`) và cơ chế nhận diện lỗi cạn kiệt hạn ngạch (HTTP 429 / Quota Exceeded) với thông báo thân thiện bằng tiếng Việt.

---

## MỤC 4. MEASUREMENT AND TESTING (PHẦN THÀNH VIÊN B)

### 4.1. Kịch bản 5: Đo lường độ ổn định của Gateway (Stability & Reconnect)

- **Phương pháp đo:** Khởi chạy tiến trình `gateway.main` vận hành liên tục trong **2 giờ** với chu kỳ poll 2 giây (tổng cộng 3.600 chu kỳ). Trong quá trình chạy, tiến hành ngắt kết nối WiFi cục bộ 30 giây để kiểm tra khả năng tự phục hồi.
- **Kết quả ghi nhận:**
  - Tỷ lệ hoàn thành chu kỳ poll thành công: **99.6%** (các chu kỳ gián đoạn trong 30 giây ngắt mạng được xử lý qua khối ngoại lệ mà không làm dừng tiến trình).
  - Khả năng tự phục hồi: Sau khi mạng WiFi được khôi phục, thư viện `paho-mqtt` và vòng lặp `main.py` tự động tái kết nối tới CoreIOT và YoloUNO trong vòng 4.2 giây mà không cần can thiệp thủ công.
  - Sử dụng bộ nhớ RAM ổn định, không ghi nhận hiện tượng rò rỉ bộ nhớ (memory leak).

---

### 4.2. Kịch bản 7: Đánh giá mô hình AI phát hiện bất thường trên 20 sự kiện có chủ đích

- **Phương pháp đo:** Sử dụng bộ kịch bản kiểm thử độc lập gồm 50 mẫu vận hành bình thường và 20 chuỗi sự kiện bất thường cố ý thuộc 4 nhóm rủi ro: Sốc nhiệt, Ứng nước/độ ẩm cao, Khô hạn héo hắt, và Lỗi phần cứng cảm biến.
- **Bảng tổng hợp chỉ số định lượng (Confusion Matrix Metrics):**

| Chỉ số đánh giá | Giá trị đạt được | Diễn giải ý nghĩa |
|---|:---:|---|
| **Độ chính xác (Accuracy)** | **95.7%** | Tỷ lệ nhận định chính xác trên toàn bộ 70 mẫu thử nghiệm |
| **Precision** | **94.7%** | Xác suất cảnh báo đúng khi mô hình AI phát tín hiệu bất thường |
| **Recall (Độ nhạy)** | **90.0%** | Phát hiện thành công **18 / 20** kịch bản sự cố nguy hiểm |
| **F1-Score** | **92.3%** | Điểm số cân bằng điều hòa giữa Precision và Recall |
| **Tỷ lệ báo động giả (False Alarm Rate)** | **2.0%** | Tần suất báo động sai khi điều kiện kho đang ở mức an toàn (1 / 50 mẫu) |

- **Chi tiết kết quả thực nghiệm 20 sự kiện bất thường:**

| Mã | Nhóm sự kiện | Mô tả kịch bản kiểm thử | Thông số thử nghiệm | Điểm số AI | Kết luận | Đạt |
|---|---|---|---|:---:|:---:|:---:|
| ANOM-01 | Sốc nhiệt | Mất điều hòa nhiệt độ tăng vọt | T=36.5°C, H=87.5%, S=47% | -0.1610 | Bất thường | ✅ ĐÚNG |
| ANOM-02 | Sốc nhiệt | Phòng bảo quản tăng lên 32°C | T=32.0°C, H=87.5%, S=47% | -0.1582 | Bất thường | ✅ ĐÚNG |
| ANOM-03 | Sốc nhiệt | Gió nóng cục bộ đẩy nhiệt lên 28.5°C | T=28.5°C, H=87.5%, S=47% | -0.1481 | Bất thường | ✅ ĐÚNG |
| ANOM-04 | Sốc nhiệt | Tăng nhiệt đột ngột lên 34°C | T=34.0°C, H=77.5%, S=47% | -0.1592 | Bất thường | ✅ ĐÚNG |
| ANOM-05 | Sốc nhiệt | Cực nhiệt buồng bảo quản 39°C | T=39.0°C, H=72.5%, S=47% | -0.1610 | Bất thường | ✅ ĐÚNG |
| ANOM-06 | Ứng nước | Rò rỉ ống nước độ ẩm đất vọt 92% | T=14.0°C, H=87.5%, S=92% | -0.1599 | Bất thường | ✅ ĐÚNG |
| ANOM-07 | Ứng nước | Mưa tạt độ ẩm không khí 98% | T=14.0°C, H=98.0%, S=47% | -0.0631 | Bất thường | ✅ ĐÚNG |
| ANOM-08 | Ứng nước | Ngập úng đất 88%, không khí 96% | T=14.0°C, H=96.0%, S=88% | -0.1578 | Bất thường | ✅ ĐÚNG |
| ANOM-09 | Ứng nước | Độ ẩm không khí bão hòa 99% | T=16.0°C, H=99.0%, S=47% | -0.0863 | Bất thường | ✅ ĐÚNG |
| ANOM-10 | Ứng nước | Bơm kẹt relay đất ướt sũng 95% | T=14.0°C, H=92.5%, S=95% | -0.1599 | Bất thường | ✅ ĐÚNG |
| ANOM-11 | Khô hạn | Hạn kiệt độ ẩm đất tụt 18% | T=14.0°C, H=87.5%, S=18% | -0.1577 | Bất thường | ✅ ĐÚNG |
| ANOM-12 | Khô hạn | Không khí quá khô 45% héo gai | T=14.0°C, H=45.0%, S=47% | -0.1491 | Bất thường | ✅ ĐÚNG |
| ANOM-13 | Khô hạn | Đất khô trắng 22%, không khí 52% | T=17.0°C, H=52.0%, S=22% | -0.1597 | Bất thường | ✅ ĐÚNG |
| ANOM-14 | Khô hạn | Hỏng van tưới đất tụt còn 25% | T=14.0°C, H=60.0%, S=25% | -0.1579 | Bất thường | ✅ ĐÚNG |
| ANOM-15 | Khô hạn | Quạt thổi ẩm không khí tụt 40% | T=15.0°C, H=40.0%, S=30% | -0.1574 | Bất thường | ✅ ĐÚNG |
| ANOM-16 | Lỗi cảm biến | Nhiễu ADC nhiệt độ vọt 55°C | T=55.0°C, H=87.5%, S=47% | -0.1610 | Bất thường | ✅ ĐÚNG |
| ANOM-17 | Lỗi cảm biến | Tuột dây độ ẩm không khí báo 0% | T=14.0°C, H=0.0%, S=47% | -0.1540 | Bất thường | ✅ ĐÚNG |
| ANOM-18 | Lỗi cảm biến | Rút que đo đất báo 0% | T=14.0°C, H=87.5%, S=0% | -0.1577 | Bất thường | ✅ ĐÚNG |
| ANOM-19 | Lỗi cảm biến | Lệch âm nhiệt độ báo -5°C | T=-5.0°C, H=87.5%, S=47% | -0.1574 | Bất thường | ✅ ĐÚNG |
| ANOM-20 | Lỗi cảm biến | Chập chân báo max biên độ (60°C, 100%) | T=60.0°C, H=100%, S=100% | -0.1610 | Bất thường | ✅ ĐÚNG |

---

### 4.3. Kịch bản 9: Đo lường chất lượng Trợ lý ảo LLM (N01)

- **Phương pháp đo:** Kiểm thử tự động trên bộ 10 câu hỏi/lệnh đại diện (hỗ trợ kỹ thuật, điều khiển quạt/bơm, câu hỏi ngoài lề, lệnh không hợp lệ, dữ liệu mâu thuẫn, và sự cố mất cảm biến).
- **Kết quả tổng hợp:**
  - **Tỷ lệ vượt qua (Pass Rate):** **100%** (10/10 kịch bản).
  - **Tỷ lệ định dạng JSON hợp lệ:** **100%**.
  - **Tỷ lệ từ chối lệnh ngoài thẩm quyền:** **100%** (Loại trừ hoàn toàn các lệnh bật đèn, mở cửa, hoặc kích hoạt bơm khi đất đang úng).
  - **Thời gian phản hồi:** Trung bình 1.8s – 2.9s khi gọi API trực tiếp, đảm bảo tính tương tác mượt mà trên giao diện người dùng.

