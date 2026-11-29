# Phân tích tác động và lựa chọn phương án PR02

**Hiện trạng.** Cùng điều kiện “bài công khai hoặc người xem là tác giả” xuất hiện trong đọc chi tiết, lấy bài để sửa/xóa và lấy bài để đọc bình luận/tương tác. Sửa/xóa còn kiểm quyền chủ sở hữu. Việc sửa riêng một trong ba nơi có thể làm hai đường truy cập trả kết quả khác nhau cho cùng người xem.

**Phương án A — một hàm quyết định khả năng đọc bài.** Hàm nhận bài đã tải và người xem. Service giữ quyền lựa chọn truy vấn, khóa và thời điểm kiểm tra. Chỉ sau khi bước đọc thành công mới kiểm quyền chỉnh sửa. Phạm vi nhỏ, công sức và thời gian thấp. Rủi ro là đổi thứ tự trả lỗi 404/403 hoặc vô tình bỏ khóa. Kiểm thử phải bao phủ cả khách, chủ bài và người dùng khác.

**Phương án B — chuyển quyết định sang truy vấn có điều kiện cho mỗi thao tác.** Có thể lọc bản ghi ngay tại cơ sở dữ liệu. Cần thiết kế lại truy vấn đọc/ghi có khóa và phân biệt bài công khai của người khác với bài bị ẩn. Chi phí, thời gian và nguy cơ sai chính sách cao hơn A.

**Lựa chọn.** Dùng A cho ba vị trí đã xác minh. Chức năng danh sách vẫn lọc ở cơ sở dữ liệu. Các quy tắc đọc media hoặc thủ tục tương tác có điều kiện riêng. Chạy lại kiểm thử chi tiết, bình luận, sửa và xóa với cùng ma trận quyền.
