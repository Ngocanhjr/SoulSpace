# PR02 – Tái cấu trúc kiểm soát quyền truy cập bài viết

## 1. Mục tiêu

Quyền đọc một bài chi phối cả màn hình chi tiết, truy cập bình luận và bước kiểm tra trước khi sửa hoặc xóa. Cùng một quy tắc xuất hiện ở ba vị trí làm tăng khả năng các đường truy cập trả về kết quả khác nhau khi chính sách thay đổi. Mục tiêu là tập trung quyết định đó và giữ được sự khác biệt giữa quyền đọc và quyền sửa.

## 2. Hiện trạng và đặc tả

**Hiện trạng.** Cùng điều kiện “bài công khai hoặc người xem là tác giả” xuất hiện trong đọc chi tiết, lấy bài để sửa/xóa và lấy bài để đọc bình luận/tương tác. Sửa/xóa còn kiểm quyền chủ sở hữu. Việc sửa riêng một trong ba nơi có thể làm hai đường truy cập trả kết quả khác nhau cho cùng người xem.

Backend xác định người dùng từ phiên đăng nhập. Khách và người đã đăng nhập đều được đọc bài công khai. Chỉ chủ bài được đọc bài riêng tư. Với bài công khai, thao tác sửa/xóa của khách trả 401, người đã đăng nhập nhưng khác chủ trả 403. Với bài riêng tư, người dùng khác nhận 404 khi đọc, sửa hoặc xóa. Việc trả 404 cho truy cập bị ẩn cũng áp dụng khi đọc danh sách bình luận. Chủ bài có thể đổi phạm vi hiển thị, sửa và xóa bài.

## 3. Phân tích tác động và lựa chọn giải pháp

**Phương án A — một hàm quyết định khả năng đọc bài.** Hàm nhận bài đã tải và người xem. Service giữ quyền lựa chọn truy vấn, khóa và thời điểm kiểm tra. Chỉ sau khi bước đọc thành công mới kiểm quyền chỉnh sửa. Phạm vi nhỏ, công sức và thời gian thấp. Rủi ro là đổi thứ tự trả lỗi 404/403 hoặc vô tình bỏ khóa. Kiểm thử phải bao phủ cả khách, chủ bài và người dùng khác.

**Phương án B — chuyển quyết định sang truy vấn có điều kiện cho mỗi thao tác.** Có thể lọc bản ghi ngay tại cơ sở dữ liệu. Cần thiết kế lại truy vấn đọc/ghi có khóa và phân biệt bài công khai của người khác với bài bị ẩn. Chi phí, thời gian và nguy cơ sai chính sách cao hơn A.

**Lựa chọn.** Dùng A cho ba vị trí đã xác minh. Chức năng danh sách vẫn lọc ở cơ sở dữ liệu. Các quy tắc đọc media hoặc thủ tục tương tác có điều kiện riêng. Chạy lại kiểm thử chi tiết, bình luận, sửa và xóa với cùng ma trận quyền.


## 4. Thiết kế và thực hiện

BlogAccess.requireReadable nhận bài đã tải và định danh người đọc, trả lại bài đủ quyền hoặc phát sinh BLOG_NOT_FOUND khi bài thiếu hay bị ẩn. BlogService dùng hàm này khi đọc chi tiết và trong bước lấy bài thuộc sở hữu. Trường hợp bài đọc được nhưng người thao tác khác tác giả vẫn trả FORBIDDEN. InteractionService sử dụng cùng quyết định khi lấy bài cho luồng đọc, thêm và cập nhật bình luận. Các service vẫn tự chọn cách lấy dữ liệu, dùng khóa ghi khi thao tác yêu cầu. Đối chiếu hai phía của patch cho thấy nhánh đọc bình thường và nhánh khóa ghi bi quan vẫn dùng cách lấy bài cũ. Các điểm mở giao dịch và thứ tự kiểm tra quyền sở hữu cũng được giữ nguyên. Đây là kết quả kiểm tra mã tĩnh. Controller tiếp tục lấy danh tính từ phiên. Danh sách công khai và hồ sơ cá nhân vẫn có điều kiện lọc riêng tại truy vấn.

[Bản thay đổi mã nguồn](Changes/PR02.patch)

## 5. Kiểm thử và đánh giá

Ma trận gốc gồm **19 yêu cầu HTTP trực tiếp tới backend trong mỗi lượt**, dùng hai tài khoản riêng và một phiên khách. Bài ban đầu công khai. Chủ bài đổi sang riêng tư tại bước 08 rồi xóa tại bước 18. Các yêu cầu ghi dùng cơ chế CSRF của ứng dụng. Trong bảng, “người khác” là người đã đăng nhập nhưng không sở hữu bài. Ba dòng về bình luận (10, 12, 14) đều đọc danh sách.

| Mã | Ca kiểm thử | Mong đợi | Trước | Sau | Đánh giá |
|---|---|---|---|---|---|
| PR02-01 | Khách xem bài công khai | 200 | 200 | 200 | Đạt |
| PR02-02 | Chủ bài xem bài công khai | 200 | 200 | 200 | Đạt |
| PR02-03 | Người khác xem bài công khai | 200 | 200 | 200 | Đạt |
| PR02-04 | Khách sửa bài công khai | 401 | 401 | 401 | Đạt |
| PR02-05 | Khách xóa bài công khai | 401 | 401 | 401 | Đạt |
| PR02-06 | Người khác sửa bài công khai | 403 | 403 | 403 | Đạt |
| PR02-07 | Người khác xóa bài công khai | 403 | 403 | 403 | Đạt |
| PR02-08 | Chủ bài chuyển sang riêng tư | 200 | 200 | 200 | Đạt |
| PR02-09 | Chủ bài xem bài riêng tư | 200 | 200 | 200 | Đạt |
| PR02-10 | Chủ bài đọc bình luận bài riêng tư | 200 | 200 | 200 | Đạt |
| PR02-11 | Người khác xem bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-12 | Người khác đọc bình luận bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-13 | Khách xem bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-14 | Khách đọc bình luận bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-15 | Người khác sửa bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-16 | Người khác xóa bài riêng tư | 404 | 404 | 404 | Đạt |
| PR02-17 | Chủ bài sửa bài riêng tư | 200 | 200 | 200 | Đạt |
| PR02-18 | Chủ bài xóa bài riêng tư | 200 | 200 | 200 | Đạt |
| PR02-19 | Đọc lại sau khi xóa | 404 | 404 | 404 | Đạt |

Trường trạng thái và mã lỗi trong nhật ký phân biệt khách cần đăng nhập (401), người đã đăng nhập bị từ chối sửa/xóa bài công khai (403), và bài bị ẩn hoặc đã xóa (404). Cùng một bài được đối chiếu giữa ba vai trò trong từng lượt. Hai lượt sử dụng hai bài và hai cặp tài khoản độc lập.

**Hồi quy bổ sung khi kiểm toán.** Ba phương thức kiểm thử tích hợp có sẵn chạy trên bản sau bảo trì và PostgreSQL thử riêng, đều đạt. Chúng kiểm tra thêm/trả lời bình luận công khai, sửa và xóa mềm bình luận, bảo toàn phản hồi và bộ đếm, cùng việc chấp nhận bình luận của chủ bài riêng tư và từ chối người đọc khác. Spring MockMvc thực thi bộ điều khiển và dịch vụ với phiên thử. Kết quả này có ngày chạy, phiên bản và danh sách phương thức riêng. [Biên bản kiểm thử bổ sung](Bo-sung/binh-luan-20261126234405.json)

[Quan sát trước](Before/Logs/observations.json) · [Quan sát sau](After/Logs/observations.json) · [Hồi quy trước](Before/Logs/regression.txt) · [Hồi quy sau](After/Logs/regression.txt)

## 6. Minh chứng và so sánh

| Tiêu chí | Trước bảo trì | Sau bảo trì | Đánh giá |
|---|---|---|---|
| Điều kiện ẩn bài trong ba đường xử lý | 3 bản sao | 1 định nghĩa, 3 điểm gọi | Thay đổi điều kiện đọc được áp dụng cùng lúc tại ba điểm. |
| Quyền sửa/xóa bài công khai của người khác | 403 | 403 | Bước kiểm tra chủ bài vẫn chạy sau bước kiểm tra quyền đọc. |
| Đọc bài riêng tư của người khác | 404 | 404 | Đường đọc chi tiết và đường đọc bình luận nhất quán. |
| Kiểm thử trực tiếp | 19/19 đạt | 19/19 đạt | Cùng vai trò, loại bài và thao tác. |

[Các nguồn và cách đối chiếu](../Bang-doi-chieu.md) · [Điều kiện và giới hạn kiểm thử](../Ra-soat.md)

![Quyền đọc trước bảo trì. Điều kiện ẩn bài riêng tư xuất hiện trong ba đoạn trích.](Before/Images/05-ma-nguon.png)

*Hình 1. Trước bảo trì. Quyền đọc trước bảo trì. Điều kiện ẩn bài riêng tư xuất hiện trong ba đoạn trích. Kết xuất từ đoạn mã có số dòng.* [Tệp gốc](Before/Images/05-ma-nguon.png)

![Quyền đọc sau bảo trì. Một định nghĩa phục vụ ba điểm gọi trong hai service.](After/Images/05-ma-nguon.png)

*Hình 2. Sau bảo trì. Quyền đọc sau bảo trì. Một định nghĩa phục vụ ba điểm gọi trong hai service. Kết xuất từ đoạn mã có số dòng.* [Tệp gốc](After/Images/05-ma-nguon.png)

![Trang của chủ bài. Bài thử còn hiển thị ở hồ sơ tác giả sau khi API đổi bài sang riêng tư.](After/Images/01-chu-bai.png)

*Hình 3. Sau bảo trì. Trang của chủ bài. Bài thử còn hiển thị ở hồ sơ tác giả sau khi API đổi bài sang riêng tư. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](After/Images/01-chu-bai.png)

![Trang của người đọc khác. Mở cùng mã bài hiển thị thông báo không tìm thấy.](After/Images/02-nguoi-doc.png)

*Hình 4. Sau bảo trì. Trang của người đọc khác. Mở cùng mã bài hiển thị thông báo không tìm thấy. Chụp trực tiếp giao diện SoulSpace.* [Tệp gốc](After/Images/02-nguoi-doc.png)

![Phản hồi khi bài bị ẩn. Trình duyệt hiển thị JSON trả về cho người đọc khác, gồm trạng thái 404 và mã BLOG_NOT_FOUND.](After/Images/03-api-404.png)

*Hình 5. Sau bảo trì. Phản hồi khi bài bị ẩn. Trình duyệt hiển thị JSON trả về cho người đọc khác, gồm trạng thái 404 và mã BLOG_NOT_FOUND. Chụp trực tiếp phản hồi API trong Chrome.* [Tệp gốc](After/Images/03-api-404.png)

![Bảng kết quả. Bảng trình bày lại các dòng quan sát được lưu ở lượt tương ứng.](After/Images/06-ket-qua.png)

*Hình 6. Sau bảo trì. Bảng kết quả. Bảng trình bày lại các dòng quan sát được lưu ở lượt tương ứng. Kết xuất từ nhật ký JSON.* [Tệp gốc](After/Images/06-ket-qua.png)

## 7. Kết luận

Ba vị trí từng tự quyết định bài có được đọc nay dùng chung một điều kiện. Do cả 19 yêu cầu đã cho kết quả đúng ở mốc ban đầu, giá trị dự phòng nằm ở việc giảm nguy cơ áp dụng lệch chính sách khi sửa mã sau này. Việc giữ nguyên mã HTTP xác nhận hành vi trong ma trận đã chạy. Đợt bổ sung chỉ kiểm trên phiên bản sau. Chưa kiểm thử tải, tranh chấp khóa giữa hai phiên hoặc mọi tổ hợp vai trò và thao tác.
