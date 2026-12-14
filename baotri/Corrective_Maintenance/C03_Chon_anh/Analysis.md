# C03 – Phân tích tác động

## Hiện trạng và nguyên nhân

Trên màn hình tạo bài `/post`, chọn `A.png` rồi mở bộ chọn lần nữa để chọn `B.png` làm ảnh A biến mất khỏi phần xem trước. Khi bấm đăng, trình duyệt chỉ gửi ảnh còn lại trong bản soạn. Tình huống được tạo bằng hai lượt chọn tại cùng màn hình với ảnh kiểm thử tổng hợp. Kết quả chạy chính thức và ảnh đối chứng nằm trong [báo cáo kiểm thử](Test_Report.md).

Trong `PostPage.handleFileChange`, `selectedFiles` chỉ chứa các tệp của lượt chọn vừa thực hiện. Code bản gốc kiểm tra `selectedFiles.length` và gọi `setFiles(selectedFiles)`. Hai thao tác này lần lượt tính giới hạn theo từng lượt và thay thế danh sách đang có. Phần xem trước và hàm tạo multipart đều lấy ảnh từ `files`, nên cùng mất ảnh A trước khi yêu cầu tới backend. Kiểm tra MIME và kích thước của lượt mới vốn đã trả về trước khi cập nhật nếu gặp tệp lỗi. C03 là bảo trì hiệu chỉnh vì khôi phục thao tác bổ sung ảnh vào bản soạn và thực thi giới hạn 10 ảnh đã có.

## Thành phần chịu tác động

| Mức tác động | Thành phần | Ảnh hưởng cần kiểm tra |
|---|---|---|
| Trực tiếp | [PostPage](../../../frontend/src/page/PostPage/PostPage.jsx) | Xử lý lượt chọn, tổng số ảnh, thứ tự ảnh và thông báo khi từ chối. |
| Gián tiếp | Xem trước, xóa ảnh và tạo bài trong `PostPage` | Xem trước và multipart cùng dùng danh sách `files`. Sau khi xóa, lượt chọn mới lấy danh sách còn lại làm cơ sở. |
| Gián tiếp | [BlogController](../../../soulspace/src/main/java/ctu/soulspace/controller/BlogController.java), [BlogService](../../../soulspace/src/main/java/ctu/soulspace/service/BlogService.java), [ImageValidator](../../../soulspace/src/main/java/ctu/soulspace/service/ImageValidator.java) | `POST /api/v1/blogs` nhận nhiều phần `files`. Dịch vụ kiểm tra nội dung và giới hạn của ảnh rồi liên kết ảnh tải thành công với bài trong giao dịch ghi. Cần đối chiếu multipart gửi đi và kết quả đọc lại. |
| Lân cận | `PostEditor` trong [UserPage](../../../frontend/src/page/UserPage/UserPage.jsx) | Luồng chỉnh sửa bài đã có kiểm tra tổng của ảnh đã lưu, tệp đang chờ và lượt chọn mới. Khi lưu, trình chỉnh sửa dùng `PATCH /api/v1/blogs-details` với `newImages` và `removeImagesUrl`. |

## So sánh phương án

Các khoảng dưới đây là ước lượng lập kế hoạch cho sửa code và chạy kiểm thử tập trung. Chi phí nhân công được tính theo giờ công dự kiến và chưa quy đổi thành tiền. Hai phương án đều dùng công cụ đã có, nên dự kiến không phát sinh phí công cụ.

| Phương án | Ưu điểm | Nhược điểm và rủi ro | Nhân lực, công cụ và thời gian dự kiến |
|---|---|---|---|
| A. Sửa xử lý chọn ảnh tại `PostPage` | Tính tổng và nối ảnh ngay tại nơi làm mất dữ liệu. Phạm vi kiểm chứng tập trung vào tạo bài và ảnh đã chọn. | Các màn hình vẫn duy trì kiểm tra riêng. Nếu chính sách ảnh về sau thay đổi, các màn hình có thể lệch nhau. | Một người phụ trách frontend và một lượt kiểm tra bằng Git, Vite và Playwright. Ước lượng 2–3 giờ công. |
| B. Dùng hàm kiểm tra chung cho tạo và chỉnh sửa bài | Có một chỗ để diễn giải tổng ảnh và điều kiện về tệp. Có thể kiểm tra quy tắc riêng bằng test đơn vị. | Phải truyền số ảnh đã lưu ở luồng chỉnh sửa, giữ cách báo lỗi riêng của hai màn hình và kiểm tra lại cả multipart tạo lẫn cập nhật. Thay đổi chạm tới luồng hiện đã cộng dồn đúng. | Một người phụ trách frontend và thêm lượt kiểm tra màn hình hồ sơ bằng bộ công cụ tương tự. Ước lượng 3–5 giờ công. |

Chọn phương án A. `PostPage` có đủ dữ liệu để quyết định chấp nhận lượt chọn. Sửa tại đây xử lý được giới hạn tổng và giữ thứ tự mà vẫn sử dụng luồng tạo bài hiện có. [Đặc tả](Specification.md) và [thiết kế](Design.md) ghi rõ hành vi cùng các ca kiểm thử đối ứng.
