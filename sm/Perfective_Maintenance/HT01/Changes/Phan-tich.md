# HT01 — Phân tích tác động và thiết kế

## Phạm vi

Trang cá nhân đang lấy danh sách qua `GET /api/v1/blogs/{author}/all`. `BlogService.byAuthor` kiểm tra chủ sở hữu nhưng truy vấn lấy cả danh sách, không có điều kiện nội dung hoặc quyền xem. Trang hồ sơ công khai dùng API khác và mục đăng lại có nguồn dữ liệu riêng.

## Phương án

Lọc tại trình duyệt cần tải trước toàn bộ bài. Truy vấn server áp dụng điều kiện trước khi dựng dữ liệu tương tác và giữ quyền truy cập ở cùng ranh giới hiện tại. Chọn phương án thứ hai. Truy vấn dùng tham số liên kết, tìm chuỗi con theo nghĩa đen, không phân biệt hoa thường. Tiếp tục sắp xếp theo `createdAt DESC, id DESC`.

## Hợp đồng và nghiệm thu

- `q` là từ khóa tùy chọn, bỏ khoảng trắng hai đầu, tối đa 200 ký tự. `published` có thể bỏ qua hoặc nhận đúng `true`, `false`.
- Chủ sở hữu thấy kết quả tương ứng với tổ hợp điều kiện. Tìm kiếm chỉ áp dụng cho mục Posts. Thao tác xóa điều kiện đưa danh sách về đầy đủ. Không có kết quả khớp có thông báo riêng.
- Từ chối tham số không hợp lệ bằng HTTP 400 và giữ cơ chế 403 cho truy cập khác chủ sở hữu.
- Thành phần tác động gồm `UserPage`, CSS hồ sơ, `BlogController.own`, service và repository. Chạy HT01-01 đến HT01-04 và HT01-RG trước khi chốt commit.

