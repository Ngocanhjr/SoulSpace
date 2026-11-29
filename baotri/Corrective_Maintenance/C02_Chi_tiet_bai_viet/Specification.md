# C02 · Đặc tả thay đổi

Màn hình chi tiết phân biệt bài không khả dụng với lỗi tải tạm thời. Thay đổi áp dụng cho `/post/:postId` và `/search/post/:postId`. Nội dung hiển thị dùng tiếng Anh theo giao diện hiện tại. [Tuyến giao diện](../../../frontend/src/routes/Routes.jsx)

| Tiêu chí | Điều kiện và hành vi mong đợi | Kiểm thử |
| --- | --- | --- |
| C02.1 | GET chi tiết nhận HTTP 404. Hiển thị `Post not found.` và không cung cấp nút thử lại dành cho lỗi tạm thời. | TC-C02-01 |
| C02.2 | GET thất bại do mất kết nối hoặc nhận lỗi máy chủ. Hiển thị `Unable to load post details.` và nút `Try again`. | TC-C02-02, TC-C02-03 |
| C02.3 | Khi nhấn `Try again`, gửi một lượt GET mới cho ID đang mở và hiển thị trạng thái tải cho đến khi có kết quả. | TC-C02-04 |
| C02.4 | Khi kết nối phục hồi và lượt GET mới trả bài hợp lệ, bỏ trạng thái lỗi và hiển thị nội dung bài. | TC-C02-04 |
| C02.5 | Khi lượt đọc đầu tiên trả HTTP 200 và bài hợp lệ, hiển thị nội dung và tác giả như trước. Cả hai tuyến chi tiết có thể hiện bài. | TC-C02-05, TC-C02-06 |

Sau một lượt thử lại, áp dụng cùng quy tắc phân loại kết quả. Nếu một lượt đọc bị hủy vì người dùng rời trang hoặc chuyển ID, kết quả của lượt đọc đó không cập nhật giao diện. Nếu thao tác chia sẻ lại báo bài đã mất khả dụng, tiếp tục dùng trạng thái không tìm thấy của màn hình.

TC-C02-01 đến TC-C02-06 dùng trình duyệt chạy giao diện thật và chặn request bằng Playwright. Trường hợp mất mạng chỉ chặn request chi tiết để kiểm tra màn hình sau khi trang đã được tải. HTTP 404, HTTP 500 và dữ liệu phục hồi là phản hồi có kiểm soát. Bằng chứng tích hợp API thực được ghi riêng theo lần chạy. [Báo cáo kiểm thử](Test_Report.md)
