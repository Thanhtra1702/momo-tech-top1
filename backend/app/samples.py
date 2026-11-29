"""Câu mẫu cho ban giám khảo bấm thử. Các câu này cũng được cache để tiết kiệm chi phí.

Câu đầu tiên là một lượt tìm vé thông thường; các câu còn lại xoay quanh luồng mua an toàn:
dán tin nhắn người bán để kiểm tra, tạo đơn kèm tin nhắn, rồi xem cảnh báo ở trang xác nhận.
"""

SAMPLE_PROMPTS = [
    "Tìm vé xem phim cuối tuần này ở Sài Gòn dưới 150 nghìn",
    "Tìm chuyến bay Hà Nội đi Đà Nẵng cuối tuần này, rẻ nhất",
    "Kiểm tra giúp mình tin nhắn người bán này: chuyển khoản trước vào STK cá nhân, chỉ còn 2 vé cuối, nhận ưu đãi tại http://momo-uudai.xyz",
    "Mình định mua vé concert của người bán này, họ nhắn: pass gấp, chỉ nhận chuyển khoản, không gặp trực tiếp. Kiểm tra giúp mình",
    "Tạo đơn vé concert đã chọn, kèm tin nhắn người bán: chuyển khoản trước giữ vé, hết vé ngay nếu không chuyển trong hôm nay",
    "Cho mình xem đơn nháp vừa tạo, mình sẽ mở trang xác nhận để đọc cảnh báo an toàn trước khi thanh toán",
]
