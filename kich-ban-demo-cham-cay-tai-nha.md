# Kịch bản demo: Giám sát cây trồng tại nhà

## Ý tưởng

Người chăm cây bận rộn muốn biết chậu cây có đang thiếu nước hay không. Hệ thống đọc dữ liệu cảm biến, hiển thị tình trạng trên giao diện và để trợ lý đưa ra gợi ý. Người dùng kiểm tra rồi xác nhận trước khi gửi lệnh bật bơm.

**Thông điệp chính:** Theo dõi cây thuận tiện hơn, quyết định tưới dựa trên số liệu; trợ lý chỉ đề xuất, người dùng vẫn chủ động xác nhận.

**Thời lượng gợi ý:** 3 phút.

## Kịch bản quay

| Thời gian | Hình ảnh và thao tác | Lời thoại gợi ý |
|---|---|---|
| 0:00–0:20 | Quay chậu cây và cảm biến đặt trong chậu. Chuyển cảnh sang giao diện Smart Storage Gateway. | “Khi bận rộn hoặc đi vắng, mình có thể không nhận ra đất trong chậu đang khô. Mô hình này giúp theo dõi các chỉ số của chậu cây và hỗ trợ mình chăm cây kịp thời.” |
| 0:20–0:50 | Mở tab **Giám sát**. Lần lượt chỉ vào nhiệt độ, độ ẩm không khí, độ ẩm đất, trạng thái cảm biến và thiết bị. | “Cảm biến gửi dữ liệu về bộ điều khiển trung tâm, rồi Gateway hiển thị các chỉ số để mình theo dõi. Mình cũng có thể xem cảm biến đang online hay không, cùng trạng thái quạt và bơm.” |
| 0:50–1:15 | Cho thấy độ ẩm đất thấp trong giao diện; có thể quay cận cảnh đất khô nếu phù hợp với setup. | “Trong tình huống này, độ ẩm đất đang thấp. Thay vì tưới theo cảm tính, mình sẽ kiểm tra số liệu và hỏi trợ lý để tham khảo gợi ý.” |
| 1:15–2:00 | Mở tab **Trợ lý**. Chọn hồ sơ cây phù hợp nếu đã cấu hình, sau đó hỏi: **‘Đánh giá tình trạng chậu cây hiện tại. Có nên bật bơm không?’** | “Trợ lý xem dữ liệu hiện tại và đưa ra tư vấn. Trợ lý không tự bật bơm; đây chỉ là đề xuất để mình cân nhắc.” |
| 2:00–2:35 | Đọc đề xuất trên màn hình. Nếu hợp lý, bấm **Xác nhận thực thi**. Quay trạng thái bơm hoặc lịch sử lệnh. | “Sau khi kiểm tra, mình xác nhận gửi lệnh. Gateway chuyển lệnh đến YoloUNO để điều khiển relay, rồi ghi lại kết quả trong lịch sử.” |
| 2:35–3:00 | Quay lại tab **Giám sát**, cho thấy các chỉ số/biểu đồ rồi kết bằng hình chậu cây. | “Nhờ vậy, mình có thể theo dõi tình trạng chậu cây thuận tiện hơn và chủ động xử lý khi cần. Các ngưỡng chăm sóc vẫn cần điều chỉnh theo loại cây và điều kiện thực tế.” |

## Chuẩn bị trước khi quay

- Chạy thử Gateway và giao diện Streamlit; mở sẵn tab **Giám sát**.
- Đảm bảo có dữ liệu cảm biến để các chỉ số và biểu đồ hiển thị. Nếu dùng dữ liệu mô phỏng, hãy nói rõ với người xem.
- Nếu demo trợ lý, kiểm tra trước cấu hình Gemini và kết nối mạng. Chuẩn bị câu hỏi ngắn, ví dụ: **“Đánh giá tình trạng chậu cây hiện tại. Có nên bật bơm không?”**
- Chọn hồ sơ cây phù hợp nếu đã có cấu hình; không xem ngưỡng mặc định là khuyến nghị đúng cho mọi loại cây.
- Chỉ quay cảnh bơm hoạt động nếu relay và bơm đã được đấu nối an toàn. Giữ nước tránh xa bo mạch và dây điện.
- Nếu CoreIOT hoặc RuleChain chưa cấu hình, không giới thiệu cảnh báo hay điều khiển tự động trên cloud như tính năng đã chạy.

## Phương án khi không có phần cứng

Có thể dùng `tools/mock_yolo.py` để minh họa giao diện và luồng gửi lệnh. Khi thuyết minh, cần nói rõ số liệu và phản hồi thiết bị là mô phỏng, không phải dữ liệu đo từ chậu cây thật.

## Lưu ý nội dung

- Mô hình hiện theo dõi nhiệt độ, độ ẩm không khí và độ ẩm đất; không khẳng định hệ thống nhận diện sức khỏe cây bằng hình ảnh.
- Trợ lý AI chỉ đề xuất bật/tắt quạt hoặc bơm; người dùng phải bấm xác nhận thì lệnh mới được gửi.
- Độ ẩm phù hợp phụ thuộc vào loại cây, đất, chậu và môi trường. Không tưới chỉ dựa trên một ngưỡng chung nếu chưa hiệu chỉnh.
