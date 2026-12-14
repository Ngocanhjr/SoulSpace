# HT02 Phân trang bảng tin và tải thêm

## 1. Mô tả yêu cầu bảo trì

Chia bảng tin thành các lượt tải để người đọc có thể bắt đầu với một nhóm bài và tải tiếp khi cần.

## 2. Hiện trạng trước bảo trì

Với bộ dữ liệu 23 bài công khai, Home dựng 23 thẻ ở lần đầu. API trả mảng 23 phần tử dù đã gửi limit=10.

![Giao diện Home ở lần tải đầu. API và kết quả đếm thẻ xác nhận trang đã tải 23 bài dù khung nhìn chỉ thấy phần đầu danh sách.](Before/Images/01-tai-toan-bo.png)

*Hình T1. Giao diện Home ở lần tải đầu. API và kết quả đếm thẻ xác nhận trang đã tải 23 bài dù khung nhìn chỉ thấy phần đầu danh sách.*

## 3. Nguyên nhân và hạn chế

BlogService.feed gọi truy vấn lấy toàn bộ bài công khai. ListPost nhận một mảng và hiển thị mọi phần tử, chưa có hợp đồng phân trang hoặc trạng thái tải thêm.

## 4. Phân tích sự tác động

ListPost cũng được hồ sơ công khai dùng để hiển thị bài của tác giả. Thay đổi phải giữ hợp đồng mảng của hồ sơ và thao tác thích, bình luận, đăng lại trên các thẻ đã tải.

## 5. Đặc tả yêu cầu

Home tải 10 bài mỗi lượt. API phân trang nhận giới hạn trong khoảng 1–50 và trả cursor cho trang kế tiếp. Nút tải thêm biến mất khi hết dữ liệu. Khi lỗi ở lượt tiếp theo, trang giữ các thẻ đã có và cho thử lại.

## 6. Thiết kế giải pháp

Truy vấn theo thứ tự giảm dần của thời điểm tạo và UUID. Cursor ghi cặp giá trị của hàng cuối và truy vấn lấy thêm một hàng để xác định còn dữ liệu. Chọn chế độ phân trang khi có tham số limit để duy trì phản hồi dạng mảng cho các lời gọi cũ.

## 7. Thực hiện bảo trì

BlogController bổ sung ánh xạ khi có limit. BlogService dựng FeedPage và cursor. BlogRepository truy vấn giới hạn và tìm trang sau. HomePage bật phân trang trong ListPost. Thành phần này nối các hàng mới và dùng trạng thái yêu cầu để chặn bấm lặp.

- [API trước bảo trì](Before/Logs/API.json) · [API sau bảo trì](After/Logs/API.json)
- [Trích log trước bảo trì](Before/Logs/Chay-he-thong.txt) · [Trích log sau bảo trì](After/Logs/Chay-he-thong.txt)
- [Kịch bản kiểm thử](Before/Tests/Kich-ban.md) · [Thiết kế chi tiết](Changes/Phan-tich.md) · [Phiên bản Git](Changes/Revision.txt) · [Patch HT02](Changes/HT02.patch)

## 8. Kết quả sau bảo trì

Với 23 bài có cùng thời điểm tạo, ba lượt phải trả 10, 10 và 3 bài theo UUID. Kiểm tra thêm với dữ liệu rỗng, đúng hai trang, cursor sai và lỗi tải có chủ đích.

- HT02-01. Số thẻ tích lũy 10, 20, 23. Nút biến mất khi hết bài.
- HT02-02. API trả 10/10/3. Cùng thời điểm tạo, 23 UUID duy nhất theo thứ tự giảm dần. Không thấy bài riêng tư.

![Cuối đợt đầu, nút Load more cho biết bảng tin còn trang tiếp theo. Kết quả đếm ghi nhận 10 thẻ.](After/Images/01-dot-dau.png)

*Hình S1. Cuối đợt đầu, nút Load more cho biết bảng tin còn trang tiếp theo. Kết quả đếm ghi nhận 10 thẻ.*

![Cuối đợt thứ hai, lần bấm đầu đã nối thêm 10 thẻ. Nút Load more vẫn hiện vì còn ba bài.](After/Images/02-dot-hai.png)

*Hình S2. Cuối đợt thứ hai, lần bấm đầu đã nối thêm 10 thẻ. Nút Load more vẫn hiện vì còn ba bài.*

![Sau đợt thứ ba, danh sách có đủ 23 thẻ và điều khiển tải thêm đã biến mất.](After/Images/03-dot-cuoi.png)

*Hình S3. Sau đợt thứ ba, danh sách có đủ 23 thẻ và điều khiển tải thêm đã biến mất.*

![Sau khi chủ động ngắt một yêu cầu tải thêm, danh sách cũ vẫn hiển thị cùng thông báo lỗi và nút thử lại.](After/Images/04-loi-tai-them.png)

*Hình S4. Sau khi chủ động ngắt một yêu cầu tải thêm, danh sách cũ vẫn hiển thị cùng thông báo lỗi và nút thử lại.*

## 9. Kiểm thử và đánh giá

### Minh chứng đợt đầu

Các kết quả trong bảng này được ghi trước khi áp dụng bước thiết lập schema bổ sung. Kết quả sau khi phục hồi nằm ở phần kiểm chứng bên dưới.

Các lượt kiểm thử dùng cùng máy cục bộ, PostgreSQL 17.12, Java 21.0.10, Vite 7.2.6 và Chromium ở kích thước 1440 × 960. Hai tài khoản và các bài viết đều thuộc dữ liệu demo. Script gửi yêu cầu đến ứng dụng đang chạy và lấy ảnh trực tiếp từ trình duyệt.

| Mã test | Nội dung kiểm thử | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Minh chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| HT02-01 | Tải các đợt trên trang Home | Hiển thị 10, rồi 20, rồi 23 bài. Nút tải thêm biến mất khi hết dữ liệu. | Chưa hỗ trợ. Trang Home dựng 23 thẻ trong lần đầu và không có nút Load more. | Số thẻ tích lũy 10, 20, 23. Nút biến mất khi hết bài. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-02 | Các trang API và thứ tự bài cùng thời điểm | API trả 10/10/3 bài công khai, đúng thứ tự và không lặp UUID. | Chưa hỗ trợ. HTTP 200 trả một mảng 23 bài dù gửi limit=10. | API trả 10/10/3. Cùng thời điểm tạo, 23 UUID duy nhất theo thứ tự giảm dần. Không thấy bài riêng tư. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-03 | Tương thích API mảng và hồ sơ công khai | Feed bỏ tham số và API hồ sơ công khai giữ dạng mảng. Hồ sơ B hiển thị đúng bài. | Feed không truyền limit và hồ sơ công khai tiếp tục nhận mảng. Hồ sơ B hiển thị 1 bài. | Feed không truyền limit và hồ sơ công khai tiếp tục nhận mảng. Hồ sơ B hiển thị 1 bài. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-04 | Dữ liệu 0 và 20 bài, đầu vào sai | Danh sách rỗng và trang cuối có cursor null. Đầu vào sai trả HTTP 400. | Chưa hỗ trợ. Bản gốc chưa có cursor, giới hạn trang hoặc chỉ báo hết trang. | 0 bài trả mảng rỗng. 20 bài trả 10/10 và dừng. Giới hạn 0, 51, chuỗi không phải số và cursor lỗi trả 400. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-05 | Bấm liên tiếp, mất kết nối và thử lại | Mỗi lượt chỉ gửi một yêu cầu. Lỗi giữ bài cũ. Thử lại nối đúng trang tiếp theo. | Chưa hỗ trợ. Giao diện bản gốc không có thao tác tải thêm. | Ngắt một request tải thêm tại trình duyệt. Hai lần bấm liên tiếp chỉ bắt đầu một lượt. 10 bài cũ vẫn còn. Thử lại nhận đúng 10 bài mới. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-RG | Đăng nhập, hồ sơ và thao tác tương tác | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại bài demo qua API thật. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT02-CREATE | Tạo bài mới | Tạo bài qua API trả HTTP 200 và có thể dọn bài đã tạo. | POST /api/v1/blogs: HTTP 500, expected 200 | POST /api/v1/blogs: HTTP 500, expected 200 | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Không đạt từ bản gốc |

### Kiểm chứng bổ sung trên database đã phục hồi

API tạo và xóa bài văn bản đều trả HTTP 200 ở cả ba lượt sau khi bổ sung schema theo dự án.

- Bản gốc với schema đã phục hồi. 4 chưa hỗ trợ, 3 đạt. [Kết quả](../Kiem-chung-bo-sung/Goc/HT02/Before/Tests/Ket-qua.json).
- Nhánh riêng. 7 đạt. [Kết quả](../Kiem-chung-bo-sung/HT02/HT02/After/Tests/Ket-qua.json).
- Bản tích hợp. 7 đạt. [Kết quả](../Kiem-chung-bo-sung/Tich-hop/HT02/After/Tests/Ket-qua.json).

## 10. So sánh trước và sau bảo trì

Lượt đầu của Home giảm từ 23 xuống 10 bài. Hai lượt sau bổ sung 13 bài còn lại khi người đọc yêu cầu. Log ghi kích thước thân HTTP của từng phản hồi. Đợt đầu chưa ghi thời gian phản hồi. Cùng request `?limit=10`, thân phản hồi HTTP có 10580 byte ở bản gốc và 4715 byte sau bảo trì.

Phép đo bổ sung dùng 60 mẫu mỗi bản. Lượt đầu giảm từ 23 xuống 10 bài và từ 10580 xuống 4715 byte. Trung vị từ 41.42 xuống 23.30 ms trên máy demo. [Phương pháp, P95 và số đo thô](../Kiem-chung-bo-sung/Hieu-nang-HT02.md).

## 11. Kết luận

HT02 đạt các ca riêng và trên nhánh tích hợp. Java của bản tích hợp đạt 76/76 ca trong phạm vi. [Kết quả và giới hạn](../Ra-soat.md).
