# Kịch bản HT01

- Đăng nhập bằng tài khoản demo A. Mở My Space và đếm bài trong mục Posts. Nạp 22 bài công khai và một bài riêng của A. B có một bài công khai và một bài riêng.
- Nhập `aURorA`, chọn `Only me` và áp dụng. Kiểm tra nội dung kết quả. Thử chuỗi không tồn tại, sau đó xóa điều kiện. Chụp giao diện ở từng trạng thái có thể quan sát.
- Gọi `GET /api/v1/blogs/{A}/all` với từ khóa có khoảng trắng, ký tự `%` và `_`, kết hợp lần lượt công khai, riêng tư và bỏ quyền xem. Thử quyền xem sai và từ khóa 201 ký tự.
- Kiểm tra quyền của A với danh sách riêng của B và ngược lại. Mở API hồ sơ công khai B. Kiểm tra đăng nhập, hồ sơ và tương tác trên bài nạp trước. Gọi tạo bài riêng để ghi tình trạng hồi quy.

Xem kết quả [bản gốc](Ket-qua.json) và [sau bảo trì](../../After/Tests/Ket-qua.json).

