# C02 · Phân tích tác động

## Hiện trạng và nguyên nhân

Màn hình `PostDetailPage` phục vụ cả `/post/:postId` và `/search/post/:postId`. Khi mở trang, trình duyệt gọi `GET /api/v1/blogs/{id}`. Ở baseline `959cecc`, mọi lỗi GET đều dẫn đến `setPost(null)` và toast `Unable to load post details`. Khi `loading` trở về `false`, điều kiện `!post` hiển thị `Post not found.`. Sau khi toast biến mất, người dùng chỉ thấy thông báo không tìm thấy và không có cách thử lại tại chỗ. [Màn hình chi tiết](../../../frontend/src/page/PostDetailPage/PostDetailPage.jsx) · [Tuyến giao diện](../../../frontend/src/routes/Routes.jsx)

Backend đã trả HTTP 404 khi bài không tồn tại hoặc bài riêng tư không khả dụng với người xem. Lỗi xảy ra ở bước diễn giải kết quả trên frontend. `null` đang gánh cả hai ý nghĩa bài không khả dụng và request thất bại. [BlogController](../../../soulspace/src/main/java/ctu/soulspace/controller/BlogController.java) · [BlogService](../../../soulspace/src/main/java/ctu/soulspace/service/BlogService.java)

Đối chứng trình duyệt trước bảo trì cho thấy HTTP 404 và HTTP 200 hiển thị đúng trạng thái chính. Khi chặn riêng request chi tiết để mô phỏng mất mạng hoặc trả HTTP 500 có kiểm soát, trang hiển thị `Post not found.` và thiếu nút thử lại. Các mã liên quan là TC-C02-01 đến TC-C02-06. [Kết quả đối chứng](Test_Report.md)

C02 là bảo trì hiệu chỉnh vì sửa cách màn hình chi tiết báo kết quả của chức năng đọc bài đã có. Mức ưu tiên trung bình theo kế hoạch. [Kế hoạch bảo trì](../Maintenance_Plan.md)

## Phạm vi tác động

| Thành phần | Tác động |
| --- | --- |
| `PostDetailPage` | Thêm trạng thái lỗi tải của GET, nhánh hiển thị có nút thử lại và điều kiện gọi lại request. |
| Tuyến bài viết và tuyến tìm kiếm | Cùng dùng một màn hình chi tiết. Cả hai nhận phần xử lý trạng thái mới. |
| Like, bình luận và chia sẻ lại | Luồng đọc thành công vẫn chuẩn hóa bộ đếm và trạng thái like. Chia sẻ lại đang có nhánh xóa bài khỏi màn hình khi bài mất khả dụng. Nhánh đó cần tiếp tục hiển thị `Post not found.`. |
| API và dữ liệu | Tiêu thụ mã trạng thái từ Axios và dữ liệu chi tiết hiện có. Luồng GET không phát sinh ghi dữ liệu. |

## Phương án

Ước lượng cho một người quen React và SoulSpace, đã có môi trường chạy. Thời gian dự kiến gồm sửa, kiểm thử tập trung và kiểm tra các tuyến liên quan. Chi phí dưới đây tính theo công sức, chưa quy đổi thành tiền do chưa có đơn giá. Các ước lượng chưa phải số đo thực tế.

| Phương án | Ưu điểm | Nhược điểm và rủi ro | Nhân lực, công cụ | Thời gian và chi phí dự kiến |
| --- | --- | --- | --- | --- |
| A. Thêm cờ lỗi tải vào màn hình và kích hoạt lại effect hiện có | Bản sửa tập trung tại nơi bỏ mất mã HTTP. Dùng cùng luồng hủy request và giữ hành vi bài mất khả dụng sau chia sẻ. | Các biến `loading`, `post` và cờ lỗi cần đặt lại theo đúng trình tự giữa lần tải cũ và lần thử lại. | 1 người, React, Axios, Playwright | 1–2 giờ công, dùng công cụ hiện có. |
| B. Chuyển trạng thái đọc bài sang một reducer với các trạng thái `loading`, `ready`, `notFound`, `failed` | Mô hình trạng thái rõ, giới hạn tổ hợp trạng thái. | Phải chuyển cả các điểm cập nhật bài từ like, bình luận và chia sẻ. Mỗi nhánh chuyển trạng thái cần thêm kiểm thử hồi quy. | 1 người, React reducer, Axios, Playwright | 3–5 giờ công, dùng công cụ hiện có. |

Chọn A vì nguyên nhân tập trung ở phần nhận lỗi GET của một màn hình. Cờ lỗi tải tách phần lỗi tạm thời khỏi trạng thái bài mất khả dụng và giữ được cách các thao tác bài viết cập nhật dữ liệu hiện tại. [Đặc tả](Specification.md) · [Thiết kế](Design.md)
