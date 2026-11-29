# HT03 — Phân tích tác động và thiết kế

## Phạm vi

Danh sách thông báo hiện có phân trang và đếm tất cả mục chưa đọc khả kiến. `NotificationService.markRead` chỉ cập nhật một mục và giao diện điều hướng đến bài khi chọn mục đó.

## Phương án

Gửi một yêu cầu cho từng mục đòi tải hết danh sách và có thể thành công một phần. Chọn một cập nhật SQL giao dịch dùng cùng điều kiện khả kiến của danh sách. Giới hạn bằng người nhận lấy từ phiên và chỉ cập nhật hàng có `read_at IS NULL`; tận dụng quyền cập nhật cột hiện có.

## Hợp đồng và nghiệm thu

- `PATCH /api/v1/notifications/read-all` nhận phiên và CSRF hiện hành. Trả `{updatedCount}` với số hàng thực tế. Gọi lặp sau khi xử lý xong trả 0 và giữ mốc cũ.
- Menu có lệnh Mark all as read. Sau phản hồi thành công, đồng bộ danh sách và số chưa đọc từ server. Khi yêu cầu lỗi, giữ badge và báo lỗi trong menu.
- Cập nhật cả mục khả kiến ở trang chưa tải. Giữ nguyên thông báo của B và mục A không được phép xem. Xác minh lại sau khi tải trang.
- Thành phần tác động gồm `Notifications`, `NotificationController` và `NotificationService`. Chạy HT03-01 đến HT03-04 và HT03-RG trước khi chốt commit.

