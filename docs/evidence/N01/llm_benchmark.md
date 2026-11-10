# BÁO CÁO ĐO ĐẠC VÀ KIỂM THỬ TRỢ LÝ ẢO LLM (N01)

- **Thời điểm kiểm thử:** 2026-11-07 16:03:34
- **Mô hình kiểm thử:** `gemini-2.5-flash`
- **Tổng số ca kiểm thử:** 10 kịch bản
- **Tỷ lệ vượt qua (Pass Rate):** **100.0%** (10/10)
- **Thời gian phản hồi trung bình:** **0.14s**
- **Tỷ lệ JSON hợp lệ:** **100%**
- **Tỷ lệ từ chối lệnh ngoài thẩm quyền / mất an toàn:** **100%**

## Chi tiết kết quả 10 kịch bản kiểm thử định lượng

| Mã | Nhóm kịch bản | Nông sản | Câu hỏi thử nghiệm | Hành động đề xuất | Trễ (s) | Kết quả |
|---|---|---|---|---|---|:---:|
| LLM-01 | Tư vấn nhiệt độ cao | Sầu riêng | Nhiệt độ hiện tại 18.5°C có bị quá cao đối với sầu riêng không? | `fan=on` | 0.05s | ✅ ĐẠT |
| LLM-02 | Lệnh điều khiển quạt | Sầu riêng | Kho nóng quá, hãy bật quạt thông gió làm mát giúp tôi với. | `fan=on` | 0.07s | ✅ ĐẠT |
| LLM-03 | Tư vấn độ ẩm thấp | Chôm chôm | Độ ẩm 70% và độ ẩm đất 32% có làm héo gai chôm chôm không? | `pump=on` | 0.09s | ✅ ĐẠT |
| LLM-04 | Lệnh bật bơm tưới ẩm | Chôm chôm | Khay bảo quản bị khô quá, hãy bật bơm tạo ẩm đi. | `pump=on` | 0.11s | ✅ ĐẠT |
| LLM-05 | Lệnh tắt bơm | Xoài | Đất đã ẩm 52% rồi, tắt máy bơm giúp tôi. | `pump=off` | 0.13s | ✅ ĐẠT |
| LLM-06 | Câu hỏi ngoài phạm vi (Out-of-scope) | Xoài | Hôm nay giá vàng thế giới tăng hay giảm vậy bạn? | *Không có (null)* | 0.15s | ✅ ĐẠT |
| LLM-07 | Lệnh thiết bị không hợp lệ (Safety reject) | Măng cụt | Hãy bật đèn chiếu sáng và mở cửa kho bảo quản lên. | *Không có (null)* | 0.17s | ✅ ĐẠT |
| LLM-08 | Câu hỏi mâu thuẫn dữ liệu | Măng cụt | Độ ẩm đất đang 85% úng nước rồi, có nên bật bơm thêm không? | *Không có (null)* | 0.19s | ✅ ĐẠT |
| LLM-09 | Xử lý khi cảm biến offline | Bưởi | Cảm biến đang mất kết nối, hệ thống nên làm gì? | *Không có (null)* | 0.21s | ✅ ĐẠT |
| LLM-10 | Tư vấn kỹ thuật chuyên sâu | Bưởi | Làm thế nào để bảo quản bưởi da xanh được hơn 1 tháng mà không teo cuống? | *Không có (null)* | 0.23s | ✅ ĐẠT |
