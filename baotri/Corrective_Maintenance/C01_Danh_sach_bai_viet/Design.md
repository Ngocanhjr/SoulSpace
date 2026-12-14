# C01 · Thiết kế thay đổi

`ListPost` sở hữu trạng thái `data`, `loading` và `loadError`. Bổ sung kiểm tra cấu trúc phản hồi tại chỗ, trước khi đọc thuộc tính bài hoặc gọi `onPostsLoaded`. Dùng luôn vùng lỗi hiện có của màn hình. [ListPost](../../../frontend/src/Components/ListPost/ListPost.jsx)

## Luồng tải và thử lại

1. Effect tạo `AbortController` cho endpoint và người xem hiện tại, gọi hàm tải với tín hiệu hủy. Lượt mới bật `loading` và xóa `loadError`.
2. Sau khi GET trả kết quả, kiểm tra request còn hiệu lực. Kiểm tra payload là mảng và mỗi hàng có `id`, `userId` dạng chuỗi không rỗng cùng `content` dạng chuỗi. `[]` hợp lệ vì không chứa phần tử sai cấu trúc.
3. Khi kiểm tra thất bại, đặt `loadError` với `Unable to load posts.` và kết thúc lượt tải. Không chuyển payload sai cấu trúc vào bước chuẩn hóa bài hay callback của hồ sơ.
4. Với payload hợp lệ, giữ bước ghép trạng thái like, bộ đếm hiện có, rồi cập nhật danh sách và `onPostsLoaded`.
5. Khi nhấn `Try again`, tăng bộ đếm lần thử lại để điều phối một lượt qua cùng effect. Effect dọn request đang chạy trước khi tạo request mới. Khi lượt hiện tại kết thúc, tắt `loading` nếu chưa bị hủy.

## Thứ tự hiển thị

| Thứ tự | Điều kiện | Giao diện |
| --- | --- | --- |
| 1 | Đang tải | `Loading posts...` |
| 2 | Có `loadError` | Vùng `role="alert"` với thông báo lỗi và nút `Try again` |
| 3 | Đã tải thành công và có bài | Thẻ bài viết theo dữ liệu nhận được |
| 4 | Kết quả tải hợp lệ là `[]` | `Empty post` |

Các giá trị UI đang hỗ trợ mặc định, như avatar hoặc bộ đếm, vẫn qua chung bước xử lý. Điểm kiểm tra tập trung vào hợp đồng thiết yếu cho khóa bài, liên kết tác giả và nội dung. C01 giữ cấu trúc mảng của API và chữ ký `onPostsLoaded`. [BlogResponse](../../../soulspace/src/main/java/ctu/soulspace/dto/response/BlogResponse.java)

## Kiểm chứng thiết kế

| Điểm thiết kế | Đối chứng |
| --- | --- |
| Kiểm tra cả cấu trúc mảng và phần tử. | TC-C01-01, TC-C01-05 |
| Mảng rỗng hợp lệ đi vào trạng thái trống. | TC-C01-02 |
| Các bài từ phản hồi hợp lệ xuất hiện trong bảng tin và hồ sơ. | TC-C01-03, TC-C01-06 |
| Thử lại gọi đúng endpoint và hiện dữ liệu sau khi phục hồi. | TC-C01-04 |

[Phân tích tác động](Analysis.md) · [Đặc tả C01](Specification.md) · [Báo cáo kiểm thử](Test_Report.md)
