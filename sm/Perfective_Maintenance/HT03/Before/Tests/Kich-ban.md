# Kịch bản HT03

- Nạp cho A 24 thông báo khả kiến, gồm 23 mục chưa đọc và một mục đã đọc. B có một mục chưa đọc. Một thông báo khác của A trỏ đến bài riêng tư của B và phải bị ẩn.
- Đăng nhập bằng A và mở menu. Ở bản gốc, chọn một thông báo chưa đọc để đo thay đổi badge. Ở bản sau, dùng `Mark all as read`, quan sát menu, tải lại và mở menu lần nữa.
- Đọc cả hai trang API của A và danh sách của B, rồi so sánh số chưa đọc và mốc đã đọc. Kiểm tra trạng thái mục ẩn trong cơ sở dữ liệu demo.
- Gọi lại lệnh hàng loạt. Khôi phục dữ liệu và thử hai yêu cầu song song. Thử khi thiếu CSRF với phiên đang hoạt động và khi khách có CSRF.
- Tạo lỗi mạng bằng cách ngắt một request tại Chromium. Kiểm tra badge và API vẫn ghi nhận 23 mục chưa đọc. Kiểm tra lệnh từng mục tiếp tục hoạt động.
- Kiểm tra đăng nhập, hồ sơ, thích, bình luận và đăng lại trên bài nạp trước. Gọi tạo bài riêng để ghi tình trạng hồi quy.

Xem kết quả [bản gốc](Ket-qua.json) và [sau bảo trì](../../After/Tests/Ket-qua.json).

