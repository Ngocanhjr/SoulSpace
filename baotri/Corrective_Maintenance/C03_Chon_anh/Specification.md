# C03 – Đặc tả yêu cầu thay đổi

**Mức ưu tiên** Cao. **Điểm thao tác** Màn hình tạo bài `/post` của người dùng đã đăng nhập.

Trong lúc soạn bài, mỗi lượt chọn ảnh hợp lệ bổ sung ảnh vào cuối danh sách đang có. Phần xem trước thể hiện thứ tự đó. Khi người dùng đăng bài, các ảnh còn trong danh sách được gửi cùng nội dung và lựa chọn công khai hoặc riêng tư.

| Tiêu chí | Hành vi mong đợi | Ca kiểm thử |
|---|---|---|
| Bổ sung ảnh qua nhiều lượt | Chọn A rồi chọn B, phần xem trước có A và B theo thứ tự chọn. | `TC-C03-01` |
| Chấp nhận đến 10 ảnh | Hai lượt 5 + 5 được chấp nhận. Có đủ 10 ảnh và không xuất hiện lỗi giới hạn. | `TC-C03-02` |
| Từ chối vượt giới hạn tổng | Khi có 8 ảnh và chọn thêm 3, ứng dụng báo giới hạn 10 ảnh, giữ đủ 8 ảnh cũ và không thêm ảnh nào của lượt mới. | `TC-C03-03` |
| Từ chối lượt có tệp sai | Ảnh JPEG hoặc PNG có kích thước tối đa 10 MiB mỗi tệp. Một lượt có tệp sai MIME hoặc quá kích thước bị từ chối toàn bộ. Ảnh đã chọn và nội dung đang soạn được giữ nguyên. | `TC-C03-04` kiểm tra lượt hỗn hợp có tệp sai MIME. |
| Gửi đủ ảnh khi đăng | Yêu cầu tạo bài có một phần `files` cho mỗi ảnh còn lại, đúng thứ tự. Khi mọi ảnh được lưu thành công, bài đọc lại có đầy đủ các ảnh đó. | `TC-C03-05` kiểm tra multipart tại trình duyệt và hiển thị với HTTP có kiểm soát. Kiểm thử tích hợp xác minh việc lưu thật. |
| Xóa và chọn lại | Xóa A khỏi `[A, B]` rồi chọn lại tệp A, kết quả là `[B, A]`. Số ảnh dùng để kiểm tra giới hạn phản ánh các ảnh hiện còn trong phần xem trước. | `TC-C03-06` |

Việc đóng hộp chọn tệp không làm mất ảnh đã chọn. Kiểm tra phía trình duyệt dùng MIME và kích thước của `File`. Backend tiếp tục xác minh định dạng thực, nội dung ảnh và giới hạn trước khi lưu. Lỗi tải ảnh sau khi bấm đăng được thể hiện qua phản hồi và thông báo hiện có của luồng tạo bài.
