# C02 · Thiết kế thay đổi

`PostDetailPage` tiếp tục quản lý dữ liệu bài và thực hiện GET trong effect có `AbortController`. Bổ sung cờ `loadFailed` cho kết quả tải tạm thời và bộ đếm lần thử lại để gọi lại cùng effect. `Try again` dùng nút chuẩn của giao diện. [Màn hình chi tiết](../../../frontend/src/page/PostDetailPage/PostDetailPage.jsx) · [Nút chuẩn](../../../frontend/src/Components/ui/button.jsx)

## Xử lý lượt đọc chi tiết

1. Bắt đầu lượt đọc khi ID, người xem hoặc lần thử lại thay đổi. Bật `loading`, đặt lại `loadFailed` và tạo request với tín hiệu hủy của effect.
2. Khi GET thành công, cập nhật bài và chạy bước chuẩn hóa bộ đếm, trạng thái like như luồng hiện có.
3. Khi GET ném lỗi và request chưa bị hủy, bỏ bài hiện tại. Kiểm tra `error.response?.status`. HTTP 404 đi vào nhánh bài không khả dụng. Các lỗi GET còn lại bật `loadFailed`.
4. Kết thúc lượt đọc nếu request còn hiệu lực. Khi effect bị dọn, hủy request cũ để tránh cập nhật kết quả đã lỗi thời.
5. Khi người dùng nhấn `Try again`, tăng bộ đếm bằng hàm cập nhật state. Effect thực hiện lại bước 1 cho ID hiện tại.

## Thứ tự hiển thị

| Thứ tự | Điều kiện | Giao diện |
| --- | --- | --- |
| 1 | Đang tải | `Loading posts...` |
| 2 | Tải thất bại | `Unable to load post details.` trong vùng `role="alert"`, nút `Try again` |
| 3 | Không có bài khả dụng | `Post not found.` |
| 4 | Có bài | Nội dung, tác giả, ảnh và điều khiển tương tác hiện có |

Giữ riêng phần xử lý GET với phần xử lý thao tác. Ví dụ, chia sẻ lại có thể nhận kết quả bài đã mất khả dụng sau một lượt đọc thành công. Phần này tiếp tục xóa dữ liệu bài và sử dụng nhánh thứ 3. C02 không cần sửa DTO, mô hình dữ liệu hoặc hợp đồng HTTP. [Phân tích tác động](Analysis.md)

## Kiểm chứng thiết kế

| Điểm thiết kế | Đối chứng |
| --- | --- |
| Mã HTTP quyết định nhánh báo không tìm thấy. | TC-C02-01, TC-C02-03 |
| Request bị chặn không bị diễn giải thành bài không tồn tại. | TC-C02-02 |
| Nút thử lại gọi cùng endpoint và đưa trang về nội dung khi nhận HTTP 200. | TC-C02-04 |
| Dữ liệu bài tiếp tục hiển thị qua hai tuyến dùng chung. | TC-C02-05, TC-C02-06 |

[Đặc tả C02](Specification.md) · [Báo cáo kiểm thử](Test_Report.md)
