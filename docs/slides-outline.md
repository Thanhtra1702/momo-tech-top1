# Dàn ý slide (tối đa 10 trang, xuất PDF)

> Slide được dùng cho vòng chung kết. Ghi rõ bộ mẫu, ngưỡng cảnh báo và số ca báo nhầm cạnh kết quả Nova.

1. **Tiêu đề.** Trợ lý mua an toàn giúp người mua kiểm tra tin nhắn và giá trước khi xác nhận đơn. Vé, tour và lưu trú là bối cảnh minh họa. Tên nhóm [điền tên nhóm]. [Demo trực tuyến](https://54.242.95.134).
2. **Vấn đề.** Đặt chuyến đi hay buổi giải trí phải mở nhiều app, so giá thủ công, dễ chốt nhầm, dễ gặp người bán lừa đảo, rồi lại tự theo dõi chi tiêu và chia tiền với bạn bè. Mỗi bước một công cụ riêng.
3. **Giải pháp.** Một trợ lý hội thoại đi cùng cả hành trình: tìm và so sánh (mua sắm), lập lịch và nhớ sở thích (cá nhân), kiểm tra người bán (chống lừa đảo), xác nhận và chia tiền (thanh toán), theo dõi ngân sách (tài chính). Người dùng luôn giữ quyền bấm xác nhận.
4. **Demo luồng chính.** Ảnh chụp: câu nhu cầu → thẻ vé → dán tin nhắn người bán → báo cáo rủi ro → tạo đơn nháp kèm tin nhắn → khung "Kiểm tra an toàn trước khi thanh toán" ở trang xác nhận → xác nhận → ngân sách và chia tiền.
5. **Kiến trúc.** React và FastAPI trên EC2, SQLite giữ dữ liệu mô phỏng. AgentCore Runtime gọi Nova Lite trên Bedrock. Gói Runtime lưu trên S3.
6. **AI hiểu yêu cầu và chọn công cụ.** Nova Lite đọc tiếng Việt và ảnh, chọn công cụ và diễn giải kết quả. Khi người dùng yêu cầu kiểm tra tin nhắn người bán bằng lệnh rõ ràng, backend gọi công cụ kiểm tra trực tiếp. Giá, số chỗ, tổng chi phí, ngân sách và chia tiền do code và SQLite tính.
7. **Chống lừa đảo.** Bộ luật tiếng Việt phân tích tin nhắn và link. Nova bổ sung nhận định dựa trên đoạn trích có trong tin nhắn. Thẻ rủi ro hiển thị bằng chứng và nguồn đối chiếu theo tín hiệu, gồm MoMo và Bộ Công an.
8. **An toàn theo thiết kế.** Agent chỉ tạo đơn nháp, không có công cụ thanh toán. Kiểm tra lại giá và chỗ khi xác nhận. Chống chỉ thị độc hại trong dữ liệu và ảnh. Bộ nhớ từ chối dữ liệu nhạy cảm. Từ chối tư vấn đầu tư, vay, thuế. Giới hạn tần suất và trần chi phí.
9. **Kết quả đánh giá.** Một lần chạy `Heldout_Set2` trên EC2 qua AgentCore với Nova Lite, gồm 20 tin được gắn nhãn có dấu hiệu lừa đảo và 20 tin bình thường. Ở ngưỡng nguy cơ cao, luật phát hiện 14/20 và báo nhầm 0/20. Luật + Nova phát hiện 18/20 và báo nhầm 1/20. Ở ngưỡng cảnh báo từ mức trung bình, cả hai phát hiện 20/20 và số báo nhầm lần lượt là 3/20 và 4/20.
10. **Hạn chế và hướng phát triển.** Danh mục, giá, tồn vé và thanh toán là mô phỏng. Thử nghiệm dùng bộ nhỏ do nhóm gắn nhãn. Hướng phát triển ưu tiên đánh giá bằng mẫu độc lập đa dạng hơn, giảm cảnh báo nhầm và thử kết nối dữ liệu từ đối tác được cấp quyền. Thông tin thành viên.
