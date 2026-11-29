# C01 · Phân tích tác động

## Hiện trạng và nguyên nhân

Bảng tin dùng `ListPost` với `GET /api/v1/soulspaces`. Hồ sơ công khai dùng lại component với `GET /api/v1/blogs/{userId}/blogs`. Cả hai endpoint trả mảng `BlogResponse` trực tiếp. [ListPost](../../../frontend/src/Components/ListPost/ListPost.jsx) · [Hồ sơ công khai](../../../frontend/src/page/PublicProfilePage/PublicProfilePage.jsx) · [BlogController](../../../soulspace/src/main/java/ctu/soulspace/controller/BlogController.java)

Ở baseline `959cecc`, nhánh xử lý `!Array.isArray(rs.data)` ghi console, hiện toast `Invalid API response format` rồi thoát. Nhánh này bỏ qua `setLoadError`, dù màn hình đã có vùng lỗi và nút thử lại cho request bị từ chối. `finally` tắt trạng thái tải. Khi chưa có dữ liệu, `data` vẫn là `[]` và giao diện rẽ sang `Empty post`. Nếu trước đó đã có dữ liệu, màn hình có thể giữ các bài cũ. Một mảng chứa phần tử `{}` cũng vượt qua kiểm tra cấp ngoài và hiện thẻ không có thông tin bài.

Playwright đã tái hiện luồng này trên ứng dụng thật với HTTP 200 và JSON `{ "posts": [] }` hoặc `[{}]` có kiểm soát. Mảng `[]` hợp lệ, danh sách có hai bài và hồ sơ công khai có một bài vẫn hiển thị đúng trên baseline. [Báo cáo kiểm thử](Test_Report.md)

C01 là bảo trì hiệu chỉnh vì sửa cách bảng tin diễn giải phản hồi của tính năng đã có. API vẫn cung cấp mảng bài viết và mảng rỗng hợp lệ cho hai endpoint. Mức ưu tiên trung bình theo kế hoạch. [Kế hoạch bảo trì](../Maintenance_Plan.md)

## Phạm vi tác động

| Thành phần | Tác động |
| --- | --- |
| `ListPost` | Kiểm tra phản hồi trước khi chuẩn hóa bài, chuyển dữ liệu sai định dạng sang `loadError` và cho thử lại qua luồng tải có tín hiệu hủy. |
| Bảng tin | Hiển thị lỗi rõ ràng khi phản hồi không đúng hợp đồng, giữ nhánh mảng rỗng và nhánh hiển thị bài. |
| Hồ sơ công khai | Dùng chung quy tắc đọc với bảng tin. Số bài trên thẻ hồ sơ tiếp tục nhận từ `onPostsLoaded` sau lượt đọc hợp lệ. |
| Like, bình luận, chia sẻ lại | Vẫn cập nhật các hàng đã tải hợp lệ. Cần giữ bước hợp nhất trạng thái like hiện có khi dùng kết quả một lượt đọc mới. |
| Backend và dữ liệu | Hai endpoint dùng cùng cấu trúc bài. C01 sửa việc tiếp nhận ở frontend và không phát sinh thao tác ghi. |

## Phương án

Ước lượng cho một người quen React và SoulSpace, đã có môi trường chạy. Thời gian dự kiến gồm sửa và kiểm thử tập trung. Chi phí thể hiện theo giờ công, chưa quy đổi thành tiền do chưa có đơn giá. Đây là số ước lượng.

| Phương án | Ưu điểm | Nhược điểm và rủi ro | Nhân lực, công cụ | Thời gian và chi phí dự kiến |
| --- | --- | --- | --- | --- |
| A. Kiểm tra hợp đồng trong `ListPost`, dùng lại trạng thái lỗi | Sửa đúng chỗ đang làm sai kết quả và áp dụng cho cả hai nơi dùng component. Giữ nguyên Axios và cơ chế tải. | Cần chọn các trường cốt lõi theo hợp đồng và tránh siết những trường có xử lý mặc định hợp lệ. | 1 người, JavaScript, React, Playwright | 1–2 giờ công, dùng công cụ hiện có. |
| B. Đặt bộ đọc danh sách vào module API dành cho bài viết | Có thể kiểm thử trực tiếp bộ đọc danh sách và tái sử dụng nếu có thêm nơi gọi cùng hợp đồng. | Tăng lớp gọi và phạm vi thay đổi. Cần ghép lại quy tắc nhận lỗi, hủy request và trạng thái like ở màn hình hiện tại. | 1 người, JavaScript, Axios, Playwright | 3–5 giờ công, dùng công cụ hiện có. |

Chọn A vì bảng tin và hồ sơ công khai đã dùng chung một điểm tải. Kiểm tra tại điểm đó giải quyết cả phản hồi sai cấu trúc và đường thử lại với phạm vi kiểm thử rõ ràng. [Đặc tả](Specification.md) · [Thiết kế](Design.md)
