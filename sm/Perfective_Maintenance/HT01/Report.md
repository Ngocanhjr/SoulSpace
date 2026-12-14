# HT01 Tìm kiếm và lọc bài viết cá nhân

## 1. Mô tả yêu cầu bảo trì

Bổ sung tìm kiếm theo nội dung và lọc theo quyền xem trong mục bài viết của tài khoản đang đăng nhập. Khi số bài tăng, người dùng có thể thu hẹp danh sách để tìm lại một bài cũ.

## 2. Hiện trạng trước bảo trì

Trang cá nhân của A hiển thị 23 bài, trong đó có một bài riêng tư. Gửi từ khóa và quyền xem đến API vẫn trả cả 23 bài. API của hồ sơ công khai B chỉ trả bài công khai đã nạp cho B.

![Trang cá nhân hiển thị danh sách bài của A. Vùng bên dưới thẻ Posts chưa có ô tìm hoặc bộ lọc quyền xem.](Before/Images/01-bai-ca-nhan.png)

*Hình T1. Trang cá nhân hiển thị danh sách bài của A. Vùng bên dưới thẻ Posts chưa có ô tìm hoặc bộ lọc quyền xem.*

## 3. Nguyên nhân và hạn chế

Trang cá nhân gọi API danh sách khi tải hồ sơ. Controller chỉ chuyển mã tác giả và người đang xem. Repository sắp xếp theo thời điểm và UUID, chưa áp dụng điều kiện nội dung hoặc quyền xem.

## 4. Phân tích sự tác động

Thay đổi đi qua trình bày hồ sơ cá nhân, API, service và truy vấn bảng blogs. Quyền chủ sở hữu phải được kiểm trước khi thực hiện truy vấn. Thao tác sửa nội dung và đổi quyền xem cần đồng bộ với điều kiện đang áp dụng.

## 5. Đặc tả yêu cầu

Chấp nhận từ khóa tùy chọn tối đa 200 ký tự sau khi bỏ khoảng trắng hai đầu, đồng thời cho chọn tất cả, công khai hoặc chỉ mình tôi. Cho biết khi không có kết quả và cho xóa điều kiện. Từ chối tham số sai và truy cập ngoài phạm vi.

## 6. Thiết kế giải pháp

Giao diện giữ điều kiện đang nhập cho đến khi bấm áp dụng. Server lọc theo chủ sở hữu, quyền xem và chuỗi con không phân biệt hoa thường. Điều kiện là tham số của truy vấn. Hủy lần tải cũ khi người dùng đổi điều kiện hoặc rời trang.

## 7. Thực hiện bảo trì

UserPage thêm biểu mẫu tìm lọc, quản lý lần tải danh sách riêng và đồng bộ kết quả khi sửa bài hoặc đổi quyền xem. BlogController.own nhận tham số mới, BlogService.own kiểm quyền và dữ liệu, còn BlogRepository.findOwnMatching áp dụng điều kiện. CSS của trang cá nhân bố trí biểu mẫu.

- [API trước bảo trì](Before/Logs/API.json) · [API sau bảo trì](After/Logs/API.json)
- [Trích log trước bảo trì](Before/Logs/Chay-he-thong.txt) · [Trích log sau bảo trì](After/Logs/Chay-he-thong.txt)
- [Kịch bản kiểm thử](Before/Tests/Kich-ban.md) · [Thiết kế chi tiết](Changes/Phan-tich.md) · [Phiên bản Git](Changes/Revision.txt) · [Patch HT01](Changes/HT01.patch)

## 8. Kết quả sau bảo trì

Kịch bản dùng cùng hai bài chứa Aurora 100%_. Khi lọc kèm quyền riêng tư, kết quả mong đợi là một bài của A. API còn được kiểm tra với quyền công khai, ký tự đặc biệt và truy cập chéo giữa A và B.

- HT01-01. Kết hợp từ khóa với quyền riêng tư còn 1 bài. Từ khóa không khớp trả 0. Xóa điều kiện khôi phục 23.
- HT01-02. Từ khóa bỏ khoảng trắng hai đầu, không phân biệt hoa thường, khớp ký tự % và _ theo nghĩa đen. Công khai, riêng tư, tất cả và rỗng đều đúng.

![Trang cá nhân có ô từ khóa, bộ chọn quyền xem và thao tác áp dụng hoặc xóa điều kiện.](After/Images/01-bai-ca-nhan.png)

*Hình S1. Trang cá nhân có ô từ khóa, bộ chọn quyền xem và thao tác áp dụng hoặc xóa điều kiện.*

![Từ khóa aURorA kết hợp với Only me. Kết quả chỉ còn bài Aurora riêng tư của tài khoản A.](After/Images/02-tim-loc-rieng-tu.png)

*Hình S2. Từ khóa aURorA kết hợp với Only me. Kết quả chỉ còn bài Aurora riêng tư của tài khoản A.*

![Sau khi áp dụng từ khóa không có trong dữ liệu, trang hiển thị trạng thái không có bài khớp.](After/Images/03-khong-khop.png)

*Hình S3. Sau khi áp dụng từ khóa không có trong dữ liệu, trang hiển thị trạng thái không có bài khớp.*

## 9. Kiểm thử và đánh giá

### Minh chứng đợt đầu

Các kết quả trong bảng này được ghi trước khi áp dụng bước thiết lập schema bổ sung. Kết quả sau khi phục hồi nằm ở phần kiểm chứng bên dưới.

Các lượt kiểm thử dùng cùng máy cục bộ, PostgreSQL 17.12, Java 21.0.10, Vite 7.2.6 và Chromium ở kích thước 1440 × 960. Hai tài khoản và các bài viết đều thuộc dữ liệu demo. Script gửi yêu cầu đến ứng dụng đang chạy và lấy ảnh trực tiếp từ trình duyệt.

| Mã test | Nội dung kiểm thử | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Minh chứng | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| HT01-01 | Tìm và lọc trên trang cá nhân | Kết hợp từ khóa với quyền riêng tư trả đúng một bài. Không khớp hiển thị trạng thái rỗng. Xóa điều kiện khôi phục 23 bài. | Chưa hỗ trợ. 23 bài của A. Giao diện không có ô tìm và bộ lọc quyền xem. | Kết hợp từ khóa với quyền riêng tư còn 1 bài. Từ khóa không khớp trả 0. Xóa điều kiện khôi phục 23. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT01-02 | Truy vấn API theo từ khóa và quyền xem | Tìm chuỗi con không phân biệt hoa thường. Điều kiện công khai và riêng tư được áp dụng ở server. Ký tự % và _ được xử lý theo nghĩa đen. | Chưa hỗ trợ. API trả đủ 23 bài khi gửi q và published. | Từ khóa bỏ khoảng trắng hai đầu, không phân biệt hoa thường, khớp ký tự % và _ theo nghĩa đen. Công khai, riêng tư, tất cả và rỗng đều đúng. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT01-03 | Quyền truy cập và hồ sơ công khai | A hoặc B truy vấn danh sách riêng của người kia nhận 403. Hồ sơ công khai B chỉ hiển thị bài công khai. | Truy vấn danh sách riêng khác chủ sở hữu trả 403, hồ sơ công khai B chỉ có bài 23. | Truy vấn danh sách riêng khác chủ sở hữu trả 403, hồ sơ công khai B chỉ có bài 23. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT01-04 | Kiểm tra đầu vào không hợp lệ | Quyền xem ngoài tập hợp cho phép và từ khóa dài hơn 200 ký tự trả HTTP 400. | Chưa hỗ trợ. Bản gốc chưa xử lý tham số tìm lọc. | Trạng thái ngoài true/false và từ khóa dài 201 ký tự trả HTTP 400. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT01-RG | Đăng nhập, hồ sơ và thao tác tương tác | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại bài demo qua API thật. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đều chạy trên API thật với bài demo được nạp trước. | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Đạt |
| HT01-CREATE | Tạo bài mới | Tạo bài qua API trả HTTP 200 và có thể dọn bài đã tạo. | POST /api/v1/blogs: HTTP 500, expected 200 | POST /api/v1/blogs: HTTP 500, expected 200 | [Trước](Before/Tests/Ket-qua.json), [Sau](After/Tests/Ket-qua.json) | Không đạt từ bản gốc |

### Kiểm chứng bổ sung trên database đã phục hồi

API tạo và xóa bài văn bản đều trả HTTP 200 ở cả ba lượt sau khi bổ sung schema theo dự án.

- Bản gốc với schema đã phục hồi. 3 chưa hỗ trợ, 3 đạt. [Kết quả](../Kiem-chung-bo-sung/Goc/HT01/Before/Tests/Ket-qua.json).
- Nhánh riêng. 6 đạt. [Kết quả](../Kiem-chung-bo-sung/HT01/HT01/After/Tests/Ket-qua.json).
- Bản tích hợp. 6 đạt. [Kết quả](../Kiem-chung-bo-sung/Tich-hop/HT01/After/Tests/Ket-qua.json).

## 10. So sánh trước và sau bảo trì

Cùng request tìm bài Aurora riêng tư, số kết quả giảm từ 23 xuống 1. Ở cả hai phiên bản, A nhận 403 khi yêu cầu danh sách riêng của B và vẫn xem được bài công khai trên hồ sơ B.

## 11. Kết luận

HT01 đạt các ca riêng và trên nhánh tích hợp. Java của bản tích hợp đạt 76/76 ca trong phạm vi. [Kết quả và giới hạn](../Ra-soat.md).
