# PR01 – Tái cấu trúc xử lý bài viết và hình ảnh

## 1. Mục tiêu

Người dùng có thể tạo một bài mới hoặc mở bài đã đăng để sửa văn bản và ảnh đính kèm. Hai thao tác cùng chịu các giới hạn về nội dung và ảnh. Mục tiêu bảo trì là giảm số vị trí phải cập nhật khi một giới hạn thay đổi, đồng thời duy trì kết quả mà người dùng đang nhận được.

## 2. Hiện trạng và đặc tả

**Hiện trạng.** Hai biểu mẫu tạo và sửa bài cùng kiểm tra loại JPEG/PNG, dung lượng từng tệp, tổng số ảnh và số mã điểm Unicode. Khi tạo, một lần chọn tệp thay thế danh sách cũ. Khi sửa, số ảnh phải tính cả ảnh giữ lại và ảnh mới đã chọn. Backend lặp kiểm tra độ dài và ký tự NUL ở hai hàm tạo/sửa. Hai nơi còn khai báo độc lập giới hạn 10 ảnh. Việc đổi giới hạn ở riêng một nhánh có thể làm hai thao tác chấp nhận dữ liệu khác nhau.

Bài phải có văn bản sau khi bỏ khoảng trắng ngoài cùng hoặc ít nhất một ảnh. Văn bản tối đa 5.000 mã điểm Unicode. Backend từ chối ký tự NUL. Mỗi bài có tối đa 10 ảnh JPEG/PNG tĩnh, mỗi ảnh tối đa 10 MiB. Frontend kiểm tra loại MIME và kích thước để phản hồi sớm. Backend kiểm thêm đuôi tệp, dữ liệu ảnh giải mã được, số khung hình và giới hạn điểm ảnh. Khi sửa, các ảnh đang giữ tiếp tục được tính vào tổng số ảnh của bài.

## 3. Phân tích tác động và lựa chọn giải pháp

**Phương án A — dùng hàm kiểm tra chung trong từng tầng.** Các biểu mẫu chuyển đúng số ảnh đang giữ vào hàm. Service dùng một hàm chuẩn hóa văn bản và một phép kiểm số lượng ảnh. Ưu điểm là thu hẹp số điểm sửa, giữ được thông báo, trình tự kiểm tra, công cụ hiện dùng và ranh giới giao dịch. Công sức và thời gian dự kiến thấp. Rủi ro chính là làm mất nghĩa “không cập nhật văn bản” của giá trị null hoặc tính sai số ảnh đang giữ.

**Phương án B — đưa cấu hình giới hạn vào API và sinh bộ kiểm tra cho hai tầng.** Thống nhất được thông số giữa Java và JavaScript, nhưng cần thay đổi hợp đồng, quy trình xây dựng và xử lý khi cấu hình chưa tải. Công sức, thời gian triển khai và phạm vi hồi quy lớn hơn A. Việc nhận dạng tệp ảnh thật vẫn thuộc backend.

**Lựa chọn.** Dùng A. Kiểm tra lại thao tác tạo, sửa, nạp lại bài, ảnh thật, tệp sai loại, vượt số lượng/dung lượng, ca biên Unicode, gỡ ảnh và hoàn tác giao dịch.


## 4. Thiết kế và thực hiện

Ở frontend, hai biểu mẫu gọi cùng hàm kiểm tra văn bản và cùng hàm kiểm tra ảnh. Thao tác tạo truyền số ảnh giữ lại bằng 0 vì lần chọn mới thay lựa chọn trước. Thao tác sửa truyền tổng số ảnh cũ còn giữ và ảnh mới đã chọn. Ở backend, BlogService dùng chung bước cắt khoảng trắng và kiểm tra văn bản. Khi yêu cầu sửa bỏ qua trường nội dung, hàm cập nhật tiếp tục sử dụng nội dung đang lưu. ImageValidator kiểm tra số lượng cho cả danh sách tệp gửi lên lẫn tổng số ảnh sau khi thêm, gỡ. Việc tải ảnh, khóa bản ghi, ghi giao dịch và xử lý ảnh tải lỗi vẫn diễn ra theo thứ tự cũ.

[Bản thay đổi mã nguồn](Changes/PR01.patch)

## 5. Kiểm thử và đánh giá

Một kịch bản theo dõi cùng bài từ khi tạo đến khi xóa. Mỗi lượt có **13 quan sát nghiệp vụ và 1 xác nhận dọn dữ liệu**. Một lần bấm đăng tạo ra cả quan sát HTTP 200 và số URL ảnh trả về. Hai dòng này cùng mô tả một yêu cầu. Các bước 01–06 đi qua Chrome hoặc đọc lại dữ liệu của bài vừa thao tác. Các bước 07–13 gửi yêu cầu trực tiếp tới backend. Bước 14 kiểm tra riêng danh sách bài của tác giả thử.

| Mã | Ca kiểm thử | Kênh | Dữ liệu/điều kiện | Mong đợi | Trước | Sau | Đánh giá |
|---|---|---|---|---|---|---|---|
| PR01-01 | Giao diện từ chối tệp văn bản | Giao diện | Tệp .txt | có cảnh báo | có cảnh báo | có cảnh báo | Đạt |
| PR01-02 | Tạo bài có nội dung từ giao diện | HTTP từ giao diện | Bài có chữ và PNG | 200 | 200 | 200 | Đạt |
| PR01-03 | Lưu ảnh PNG hợp lệ | HTTP từ giao diện | Cùng yêu cầu tạo bài | 1 | 1 | 1 | Đạt |
| PR01-04 | Lưu chỉnh sửa trên giao diện | HTTP từ giao diện | Văn bản mới, giữ ảnh | 200 | 200 | 200 | Đạt |
| PR01-05 | Ảnh hiển thị khi mở lại bài | Giao diện | Mở lại trang chi tiết | Ảnh hiển thị | Ảnh hiển thị | Ảnh hiển thị | Đạt |
| PR01-06 | Mở lại bài thấy nội dung đã sửa | Giao diện + API | Đọc văn bản sau sửa | Đúng văn bản đã sửa | Đúng văn bản đã sửa | Đúng văn bản đã sửa | Đạt |
| PR01-07 | Tạo bài trống | API | Chỉ khoảng trắng | 400 | 400 | 400 | Đạt |
| PR01-08 | Tạo bài đúng 5.000 mã điểm Unicode | API | 5.000 emoji | 200 | 200 | 200 | Đạt |
| PR01-09 | Tạo bài 5.001 mã điểm Unicode | API | 5.001 emoji | 400 | 400 | 400 | Đạt |
| PR01-10 | Sửa bài 5.001 mã điểm Unicode | API | 5.001 emoji | 400 | 400 | 400 | Đạt |
| PR01-11 | API từ chối loại tệp văn bản | API | Tệp .txt | 415 | 415 | 415 | Đạt |
| PR01-12 | API từ chối ảnh quá 10 MiB | API | 10 MiB + 1 byte | 413 | 413 | 413 | Đạt |
| PR01-13 | API từ chối 11 ảnh | API | 11 tệp PNG | 400 | 400 | 400 | Đạt |
| PR01-14 | Tài khoản thử hết bài sau dọn dữ liệu | API · dọn dữ liệu | Danh sách bài của tác giả | 0 | 0 | 0 | Đạt |

Lượt trực tiếp ghi nhận một URL ảnh thành công, danh sách tệp thất bại rỗng và nội dung mới sau khi lưu. Kiểm tra hiển thị dò ảnh media đã tải trong trang; hình trang chi tiết cho thấy đúng ảnh thử. Backend chấp nhận chuỗi 5.000 emoji, từ chối 5.001 ở cả tạo và sửa. API từ chối 11 ảnh với HTTP 400 và tệp vượt 10 MiB một byte với HTTP 413. Phản hồi 413 xác nhận giới hạn trên đường HTTP, chưa xác định tầng đầu tiên từ chối tệp.

Hai ca đơn vị frontend của phiên bản sau kiểm tra ngưỡng đúng 10 ảnh (9 giữ lại + 1 mới), đúng 10 MiB, vượt ngưỡng và điều kiện văn bản. Dữ liệu là đối tượng mô tả tệp. Lượt trực tiếp sử dụng PNG thật. Bộ hồi quy Java có các trường hợp gỡ/thêm ảnh, giữ thứ tự và hoàn tác khi lỗi với dịch vụ lưu ảnh giả lập.

[Quan sát trước](Before/Logs/observations.json) · [Quan sát sau](After/Logs/observations.json) · [Hồi quy trước](Before/Logs/regression.txt) · [Hồi quy sau](After/Logs/regression.txt)

## 6. Minh chứng và so sánh

| Tiêu chí trong hai luồng tạo/sửa | Trước | Sau |
|---|---|---|
| Nơi khai báo ba giới hạn tại frontend (độ dài, số ảnh, dung lượng) | 6 khai báo | 3 khai báo |
| Khối kiểm loại và dung lượng tệp tại frontend | 2 | 1 |
| Khối đếm độ dài văn bản tại frontend | 2 | 1 |
| Khối kiểm độ dài và NUL tại backend | 2 | 1 |
| Hằng giới hạn số ảnh tại backend | 2 | 1 |
| Hàm dùng chung cho bốn phép kiểm được tách trong PR01 | 0 | 4, gồm 2 frontend và 2 backend |
| Quan sát nghiệp vụ đạt | 13/13 | 13/13 |
| Xác nhận dọn dữ liệu đạt | 1/1 | 1/1 |

Phép đếm dựa trên định nghĩa thực thi và khai báo trong phần mã chịu tác động. Hai biểu mẫu vẫn gọi kiểm tra ở hai thời điểm riêng. Chuỗi thông báo, thuộc tính gợi ý chọn tệp, các lớp xác thực ở ranh giới HTTP và số dòng mã nằm ngoài phép đếm.

[Các nguồn và cách đối chiếu](../Bang-doi-chieu.md) · [Điều kiện và giới hạn kiểm thử](../Ra-soat.md)

![Quy tắc kiểm dữ liệu. Hai biểu mẫu lặp kiểm tra ảnh, hai đường backend lặp kiểm tra văn bản.](Before/Images/05-ma-nguon.png)

*Hình 1. Trước bảo trì. Quy tắc kiểm dữ liệu. Hai biểu mẫu lặp kiểm tra ảnh, hai đường backend lặp kiểm tra văn bản. Kết xuất từ đoạn mã có số dòng.* [Tệp gốc](Before/Images/05-ma-nguon.png)

![Hàm kiểm tra dùng chung. Hai biểu mẫu gọi cùng phép kiểm ảnh và backend gom chuẩn hóa văn bản.](After/Images/05-ma-nguon.png)

*Hình 2. Sau bảo trì. Hàm kiểm tra dùng chung. Hai biểu mẫu gọi cùng phép kiểm ảnh và backend gom chuẩn hóa văn bản. Kết xuất từ đoạn mã có số dòng.* [Tệp gốc](After/Images/05-ma-nguon.png)

![Xem trước ảnh PNG. Ảnh đã chọn xuất hiện trong biểu mẫu tạo bài, trước bước lưu.](Before/Images/02-xem-truoc-anh.png)

*Hình 3. Trước bảo trì. Xem trước ảnh PNG. Ảnh đã chọn xuất hiện trong biểu mẫu tạo bài, trước bước lưu. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](Before/Images/02-xem-truoc-anh.png)

![Cảnh báo khi chọn tệp văn bản. Cảnh báo xuất hiện trước khi gửi bài.](After/Images/01-tu-choi-tep.png)

*Hình 4. Sau bảo trì. Cảnh báo khi chọn tệp văn bản. Cảnh báo xuất hiện trước khi gửi bài. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](After/Images/01-tu-choi-tep.png)

![Chỉnh sửa bài. Hộp thoại hiển thị văn bản mới và tùy chọn quản lý ảnh trước khi bấm lưu.](After/Images/03-chinh-sua.png)

*Hình 5. Sau bảo trì. Chỉnh sửa bài. Hộp thoại hiển thị văn bản mới và tùy chọn quản lý ảnh trước khi bấm lưu. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](After/Images/03-chinh-sua.png)

![Chi tiết bài sau khi lưu. Văn bản mới và ảnh thử cùng xuất hiện trên trang chi tiết.](After/Images/04-bai-sau-luu.png)

*Hình 6. Sau bảo trì. Chi tiết bài sau khi lưu. Văn bản mới và ảnh thử cùng xuất hiện trên trang chi tiết. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](After/Images/04-bai-sau-luu.png)

## 7. Kết luận

Các ca ban đầu đã đạt. Lý do bảo trì dự phòng là mỗi lần đổi quy tắc có thể buộc người bảo trì sửa nhiều thân hàm tương tự. Sau thay đổi, việc sửa quy tắc trong từng tầng tập trung ở ít vị trí hơn. Kết quả trước/sau xác nhận các hành vi đã quan sát được duy trì. Chưa thử truyền trực tiếp đúng 10 ảnh, tệp thật đúng 10 MiB hoặc JPEG đúng ngưỡng qua toàn bộ hệ thống. Chưa đo số lỗi tương lai hay thời gian bảo trì.
