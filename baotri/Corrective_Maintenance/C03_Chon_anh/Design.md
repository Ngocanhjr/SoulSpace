# C03 – Thiết kế thay đổi

## Điểm thay đổi

Sửa `handleFileChange` trong [PostPage](../../../frontend/src/page/PostPage/PostPage.jsx). `files` là danh sách tệp đã được chấp nhận cho bản soạn. Một lượt chọn được xử lý theo thứ tự sau.

1. Sao chép `FileList` của lượt chọn thành mảng và đặt lại `input.value`. Sau thao tác xóa, người dùng có thể chọn lại cùng tệp và trình duyệt sẽ phát sự kiện `change`.
2. Kiểm tra tổng `files.length + selectedFiles.length` với `MAX_IMAGES`. Duyệt tệp mới để kiểm tra MIME JPEG/PNG và kích thước theo `MAX_IMAGE_BYTES`.
3. Nếu không đạt một trong hai điều kiện, hiển thị thông báo và kết thúc trước khi cập nhật `files`. Cả lượt bị từ chối, kể cả các ảnh hợp lệ trong lượt đó.
4. Nếu đạt, nối các `File` của lượt mới sau các `File` đã có. Hàm cập nhật chỉ thay đổi danh sách ảnh trong bản soạn.

Effect xem trước tạo URL đối tượng từ danh sách mới và thu hồi nhóm URL trước khi thay thế hoặc khi rời màn hình. Nút xóa cập nhật danh sách theo vị trí. `postNews` tạo `FormData`, gồm `content`, `published` và một phần `files` cho mỗi phần tử trong danh sách. Cách gửi này phù hợp với `request.getFiles("files")` của API tạo bài.

## Thiết kế đối chứng

| Nhánh hoặc điểm nối | Điều kiện đối chứng | Ca kiểm thử |
|---|---|---|
| Nối ảnh hợp lệ | Ảnh A và B có nội dung và kích thước khác nhau. Kiểm tra danh tính, số lượng và thứ tự ảnh xem trước. | `TC-C03-01` |
| Tổng bằng 10 | Dùng 10 ảnh hợp lệ qua hai lượt, kiểm tra không có lỗi và xem trước đủ. | `TC-C03-02` |
| Tổng lớn hơn 10 | Lượt 8 + 3 bị từ chối ở lượt thứ hai. Xác nhận ảnh cũ còn nguyên theo thứ tự. | `TC-C03-03` |
| Tệp sai trong lượt mới | Sau A, chọn B cùng tệp văn bản. Xác nhận có báo lỗi và phần xem trước chỉ còn A. | `TC-C03-04` |
| Yêu cầu tạo bài và đọc lại | Kiểm tra tên, thứ tự và byte của từng phần ảnh trong multipart của trình duyệt. Đọc lại trên bảng tin qua phản hồi kiểm soát. Khi có môi trường tích hợp riêng, đối chiếu thêm phản hồi API thật và dữ liệu lưu. | `TC-C03-05` |
| Xóa và chọn lại | Chọn A và B, xóa A, chọn A lần nữa và kiểm tra thứ tự B, A. | `TC-C03-06` |

[Bộ ca trình duyệt](../../workspace/scripts/c03_browser.py) phát ảnh PNG tổng hợp có chiều rộng khác nhau để nhận diện từng ảnh khi đối chứng. [Báo cáo kiểm thử](Test_Report.md) ghi kết quả và giới hạn kiểm chứng. [Bản vá](Changes.patch) xác định phạm vi thay đổi trong mã nguồn.
