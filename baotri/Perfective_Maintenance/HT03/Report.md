# HT03 Đánh dấu tất cả thông báo đã đọc

## 1. Mô tả yêu cầu bảo trì

Bổ sung thao tác đánh dấu đã đọc toàn bộ thông báo mà tài khoản hiện tại được phép xem.

## 2. Hiện trạng trước bảo trì

Menu của A hiển thị 23 mục chưa đọc. Chọn một thông báo chưa đọc mở bài được liên kết và giảm badge còn 22. Bốn mục chưa tải ở trang hai vẫn chưa đọc.

![Menu thông báo của A có 23 mục chưa đọc, hiển thị dấu chưa đọc trên từng dòng và chưa có lệnh đánh dấu hàng loạt.](Before/Images/01-truoc-thao-tac.png)

*Hình T1. Menu thông báo của A có 23 mục chưa đọc, hiển thị dấu chưa đọc trên từng dòng và chưa có lệnh đánh dấu hàng loạt.*

## 3. Nguyên nhân và hạn chế

NotificationService có truy vấn danh sách và lệnh cập nhật theo UUID của một thông báo. Menu chỉ gọi lệnh này khi người dùng chọn một dòng.

## 4. Phân tích sự tác động

Thao tác chạm đến trạng thái read_at trong PostgreSQL, bộ đếm tại thanh điều hướng và danh sách đang hiển thị. Phạm vi phải dùng cùng điều kiện khả kiến như truy vấn danh sách và tài khoản từ phiên đăng nhập.

## 5. Đặc tả yêu cầu

Một yêu cầu đọc cả các mục khả kiến chưa tải. Giữ mốc đọc cũ, giữ nguyên thông báo của tài khoản khác và mục ẩn. Gọi lại báo số cập nhật bằng 0. Khi mạng lỗi, giữ badge và hiển thị lỗi.

## 6. Thiết kế giải pháp

Dùng một câu UPDATE trong giao dịch, lọc hàng chưa đọc theo người nhận và điều kiện khả kiến hiện có. Giao diện tải lại danh sách từ server sau khi cập nhật thành công để đồng bộ cả số chưa đọc và trạng thái từng mục.

## 7. Thực hiện bảo trì

NotificationController thêm tuyến PATCH read-all. NotificationService.markAllRead thực hiện cập nhật và trả số hàng. Notifications thêm mục thao tác, khóa khi đang gửi, tải trạng thái mới và hiển thị thông báo lỗi.

- [API trước bảo trì](Before/Logs/API.json) · [API sau bảo trì](After/Logs/API.json)
- [Trích log trước bảo trì](Before/Logs/Chay-he-thong.txt) · [Trích log sau bảo trì](After/Logs/Chay-he-thong.txt)
- [Kịch bản kiểm thử](Before/Tests/Kich-ban.md) · [Thiết kế chi tiết](Changes/Phan-tich.md) · [Phiên bản Git](Changes/Revision.txt) · [Patch HT03](Changes/HT03.patch)

## 8. Kết quả sau bảo trì

Thử với 24 thông báo khả kiến của A, trong đó có 23 mục chưa đọc trước khi chạy. B có một mục riêng. Mục ẩn và dấu thời gian cũ được đối chiếu bằng dữ liệu API và truy vấn kiểm tra trên PostgreSQL demo.

- HT03-01. Một PATCH cập nhật 23 mục. Badge và dấu chưa đọc biến mất. Tải lại vẫn giữ trạng thái.
- HT03-02. Đọc cả 4 mục trang hai. B vẫn có 1 chưa đọc. Mục ẩn vẫn chưa đọc và dấu thời gian cũ được giữ.

![Cùng bộ dữ liệu với 23 mục chưa đọc. Menu có lệnh Mark all as read.](After/Images/01-truoc-thao-tac.png)

*Hình S1. Cùng bộ dữ liệu với 23 mục chưa đọc. Menu có lệnh Mark all as read.*

![Ngay sau khi cập nhật, badge và dấu chưa đọc biến mất. Lệnh hàng loạt được vô hiệu hóa vì số mục chưa đọc bằng 0.](After/Images/02-da-doc.png)

*Hình S2. Ngay sau khi cập nhật, badge và dấu chưa đọc biến mất. Lệnh hàng loạt được vô hiệu hóa vì số mục chưa đọc bằng 0.*

![Menu mở lại sau khi làm mới trang. Badge và dấu chưa đọc vẫn vắng mặt, phù hợp với dữ liệu đã lưu.](After/Images/03-sau-tai-lai.png)

*Hình S3. Menu mở lại sau khi làm mới trang. Badge và dấu chưa đọc vẫn vắng mặt, phù hợp với dữ liệu đã lưu.*

![Khi yêu cầu bị ngắt tại trình duyệt, menu báo lỗi và giữ nguyên badge 23.](After/Images/04-loi-cap-nhat.png)

*Hình S4. Khi yêu cầu bị ngắt tại trình duyệt, menu báo lỗi và giữ nguyên badge 23.*

## 9. Kiểm thử và đánh giá

### Minh chứng đợt đầu

Các kết quả trong bảng này được ghi trước khi áp dụng bước thiết lập schema bổ sung. Kết quả sau khi phục hồi nằm ở phần kiểm chứng bên dưới.

Các lượt kiểm thử dùng cùng máy cục bộ, PostgreSQL 17.12, Java 21.0.10, Vite 7.2.6 và Chromium ở kích thước 1440 × 960. Hai tài khoản và các bài viết đều thuộc dữ liệu demo. Script gửi yêu cầu đến ứng dụng đang chạy và lấy ảnh trực tiếp từ trình duyệt.

| Mã test | Nội dung kiểm thử | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Minh chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| HT03-01 | Thao tác trong menu và tải lại trang | Một lệnh đọc 23 thông báo. Badge biến mất và trạng thái được lưu sau khi tải lại. | Chưa hỗ trợ. Menu không có lệnh hàng loạt. Chọn một thông báo chưa đọc làm badge 23 giảm còn 22 và mở bài. | Một PATCH cập nhật 23 mục. Badge và dấu chưa đọc biến mất. Tải lại vẫn giữ trạng thái. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT03-02 | Mục ngoài trang đầu, người nhận khác và mục ẩn | Bốn mục trang hai cũng thành đã đọc. Thông báo của B, mục ẩn và mốc đã đọc cũ giữ nguyên. | Chưa hỗ trợ. Sau lệnh từng mục, còn 22 chưa đọc, gồm cả 4 mục chưa tải. B có 1. | Đọc cả 4 mục trang hai. B vẫn có 1 chưa đọc. Mục ẩn vẫn chưa đọc và dấu thời gian cũ được giữ. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT03-03 | Tính lặp an toàn, phiên và CSRF | Gọi lại trả 0 mục đổi. Thiếu CSRF nhận 403 và khách có CSRF nhận 401. | Chưa hỗ trợ. Bản gốc chưa có lệnh hàng loạt. | Gọi lại đổi 0 mục và giữ readAt. Hai yêu cầu đồng thời trả 0 và 23. Thiếu CSRF nhận 403. Khách có CSRF nhận 401. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT03-04 | Lỗi đường truyền khi đánh dấu hàng loạt | Hiển thị lỗi và giữ 23 mục chưa đọc cả trên giao diện lẫn server. | Chưa hỗ trợ. Bản gốc chưa có thao tác để thử lỗi truyền tải. | Ngắt PATCH tại trình duyệt. Menu báo lỗi, badge và server vẫn 23. API đánh dấu từng mục tiếp tục giảm còn 22. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT03-RG | Đăng nhập, hồ sơ và thao tác tương tác | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại bài demo qua API thật. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT03-CREATE | Tạo bài mới | Tạo bài qua API trả HTTP 200 và có thể dọn bài đã tạo. | POST /api/v1/blogs: HTTP 500, expected 200 | POST /api/v1/blogs: HTTP 500, expected 200 | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Không đạt từ bản gốc |

### Kiểm chứng bổ sung trên database đã phục hồi

API tạo và xóa bài văn bản đều trả HTTP 200 ở cả ba lượt sau khi bổ sung schema theo dự án.

- Bản gốc với schema đã phục hồi. 4 chưa hỗ trợ, 2 đạt. [Kết quả](../Kiem-chung-bo-sung/Goc/HT03/Before/Tests/Ket-qua.json).
- Nhánh riêng. 6 đạt. [Kết quả](../Kiem-chung-bo-sung/HT03/HT03/After/Tests/Ket-qua.json).
- Bản tích hợp. 6 đạt. [Kết quả](../Kiem-chung-bo-sung/Tich-hop/HT03/After/Tests/Ket-qua.json).

## 10. So sánh trước và sau bảo trì

Cùng 23 mục chưa đọc ban đầu, thao tác đơn lẻ của bản gốc giảm bộ đếm còn 22. Một lần thao tác hàng loạt giảm bộ đếm về 0. Kết quả đọc lại cả hai trang xác nhận các hàng ngoài trang đầu cũng đã được cập nhật.

## 11. Kết luận

HT03 đạt các ca riêng và trên nhánh tích hợp. Java của bản tích hợp đạt 76/76 ca trong phạm vi. [Kết quả và giới hạn](../Ra-soat.md).
