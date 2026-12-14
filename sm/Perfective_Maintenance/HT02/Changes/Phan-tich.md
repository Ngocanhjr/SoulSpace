# HT02 — Phân tích tác động và thiết kế

## Phạm vi

`ListPost` lấy toàn bộ feed qua `GET /api/v1/soulspaces` và đồng thời được hồ sơ công khai sử dụng với URL riêng. `BlogService.feed` tạo phản hồi cho toàn bộ bài công khai. Chỉ mục hiện có sắp theo thời điểm tạo và UUID.

## Phương án

Phân trang bằng số trang đơn giản nhưng dễ lệch vị trí khi có bài mới. Chọn cursor dựa trên `createdAt` và `id`, truy vấn thêm một hàng để biết còn dữ liệu. Dùng giao diện phân trang khi có tham số `limit` để tương thích với API mảng hiện hành và các hồ sơ công khai.

## Hợp đồng và nghiệm thu

- Bảng tin gọi API với `limit=10`. Giới hạn hợp lệ 1–50. Dùng `{items, nextCursor}` và truyền cursor ở lần sau. Cursor sai và giới hạn sai trả HTTP 400. Hết dữ liệu trả cursor null.
- Nối trang vào dữ liệu đang xem, tuần tự hóa yêu cầu tải thêm và giữ danh sách nếu lần tải thêm lỗi.
- Kiểm tra 23 bài đạt 10/10/3, 20 bài đạt 10/10 và bộ dữ liệu rỗng. Thứ tự phân giải bằng UUID khi thời điểm trùng. Danh sách hồ sơ công khai và API mảng tương thích, cùng các thao tác tương tác đã có.
- Thành phần tác động gồm `ListPost`, route Home, `BlogController`, service và repository. Chạy HT02-01 đến HT02-05 và HT02-RG trước khi chốt commit.

