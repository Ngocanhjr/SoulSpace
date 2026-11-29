# Ma trận truy vết bảo trì hiệu chỉnh

Mỗi liên kết kết quả mở JSON gốc của ca kiểm thử. Tên ảnh được liệt kê trong trường `screenshots` và tra được trong thư mục `Screenshots` cùng lượt chạy. Log có tên `<mã test>_<lượt chạy>.jsonl` trong thư mục `Logs`. [Chỉ mục minh chứng](Evidence_Index.md) ghi nội dung các ảnh và liên kết tới log.

## C03 – Giữ ảnh đã chọn

Giải pháp A cập nhật `PostPage.handleFileChange`. Lượt hợp lệ nối ảnh vào cuối danh sách và giới hạn tính trên tổng. Lượt bị từ chối giữ nguyên ảnh đã chọn. [Phân tích](C03_Chon_anh/Analysis.md) · [Đặc tả](C03_Chon_anh/Specification.md) · [Thiết kế](C03_Chon_anh/Design.md) · [Bản vá](C03_Chon_anh/Changes.patch) · [Kiểm thử](C03_Chon_anh/Test_Report.md)

| Tiêu chí | Ca kiểm thử | Kết quả gốc |
|---|---|---|
| Giữ ảnh qua các lượt chọn | `TC-C03-01` chọn A rồi B, xem trước A và B đúng thứ tự | [Before](C03_Chon_anh/Before/Tests/TC-C03-01_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-01_After.json) |
| Chấp nhận đúng giới hạn | `TC-C03-02` xem trước đủ 10 ảnh qua 5 + 5 | [Before](C03_Chon_anh/Before/Tests/TC-C03-02_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-02_After.json) |
| Tính giới hạn trên tổng | `TC-C03-03` báo lỗi ở lượt 8 + 3 và giữ 8 ảnh cũ | [Before](C03_Chon_anh/Before/Tests/TC-C03-03_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-03_After.json) |
| Giữ ảnh cũ khi chọn tệp sai | `TC-C03-04` báo lỗi và giữ A khi chọn thêm B cùng tệp văn bản | [Before](C03_Chon_anh/Before/Tests/TC-C03-04_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-04_After.json) |
| Đăng bài với đủ ảnh | `TC-C03-05` đối chiếu multipart của trình duyệt và bảng tin trong ca HTTP có kiểm soát | [Before](C03_Chon_anh/Before/Tests/TC-C03-05_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-05_After.json) |
| Lưu và đọc lại đủ ảnh | `TC-C03-05-LIVE` gửi, lưu và đọc lại bài qua Spring Boot và PostgreSQL biệt lập, với kho ảnh mô phỏng | [Before](C03_Chon_anh/Before/Tests/TC-C03-05-LIVE_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-05-LIVE_After.json) |
| Hồi quy xóa ảnh và chọn lại | `TC-C03-06` xóa A khỏi A/B rồi chọn lại A, còn B/A | [Before](C03_Chon_anh/Before/Tests/TC-C03-06_Before.json) · [After](C03_Chon_anh/After/Tests/TC-C03-06_After.json) |

Truy vấn đối chứng `TC-C03-05-LIVE` ghi nhận một hàng ảnh `ATTACHED` ở bản gốc và hai hàng theo vị trí 0, 1 ở bản sửa. [Dữ liệu Before](Integration/backend-C03-Before-db.csv) · [Dữ liệu After](Integration/backend-C03-After-db.csv) · [Điều kiện kiểm thử backend](Integration/backend-verification.md)

## C02 – Phân biệt không tìm thấy với lỗi tải chi tiết

Giải pháp cập nhật trạng thái tải tại `PostDetailPage`. HTTP 404 vào trạng thái không tìm thấy. Lỗi tải tạm thời có thao tác thử lại gọi lại API chi tiết. [Phân tích](C02_Chi_tiet_bai_viet/Analysis.md) · [Đặc tả](C02_Chi_tiet_bai_viet/Specification.md) · [Thiết kế](C02_Chi_tiet_bai_viet/Design.md) · [Bản vá](C02_Chi_tiet_bai_viet/Changes.patch) · [Kiểm thử](C02_Chi_tiet_bai_viet/Test_Report.md)

| Tiêu chí | Ca kiểm thử | Kết quả gốc |
|---|---|---|
| Thông báo đúng với HTTP 404 | `TC-C02-01` hiện `Post not found.` | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-01_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-01_After.json) |
| Phản hồi khi mất kết nối | `TC-C02-02` hiện lỗi tải và `Try again` | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-02_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-02_After.json) |
| Phản hồi khi API lỗi | `TC-C02-03` hiện lỗi tải và `Try again` với HTTP 500 | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-03_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-03_After.json) |
| Phục hồi khi thử lại | `TC-C02-04` khôi phục kết nối rồi bấm `Try again` và thấy bài | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-04_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-04_After.json) |
| Giữ hành vi tải bình thường | `TC-C02-05` hiện nội dung và tác giả với HTTP 200 | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-05_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-05_After.json) |
| Hồi quy tuyến chi tiết từ tìm kiếm | `TC-C02-06` hiện cùng bài qua `/search/post/:postId` | [Before](C02_Chi_tiet_bai_viet/Before/Tests/TC-C02-06_Before.json) · [After](C02_Chi_tiet_bai_viet/After/Tests/TC-C02-06_After.json) |

## C01 – Hiển thị đúng trạng thái tải danh sách

Giải pháp kiểm tra cấu trúc mảng và phần tử tại `ListPost` trước khi cập nhật dữ liệu. Phản hồi sai vào trạng thái lỗi có thao tác thử lại. [Phân tích](C01_Danh_sach_bai_viet/Analysis.md) · [Đặc tả](C01_Danh_sach_bai_viet/Specification.md) · [Thiết kế](C01_Danh_sach_bai_viet/Design.md) · [Bản vá](C01_Danh_sach_bai_viet/Changes.patch) · [Kiểm thử](C01_Danh_sach_bai_viet/Test_Report.md)

| Tiêu chí | Ca kiểm thử | Kết quả gốc |
|---|---|---|
| Báo lỗi cấu trúc phản hồi | `TC-C01-01` hiện lỗi và `Try again` khi dữ liệu là đối tượng thay vì mảng | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-01_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-01_After.json) |
| Hiện trống với mảng rỗng hợp lệ | `TC-C01-02` hiện `Empty post` khi API trả `[]` | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-02_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-02_After.json) |
| Hiện đầy đủ bài với mảng hợp lệ | `TC-C01-03` hiện cả hai bài trong phản hồi thành công | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-03_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-03_After.json) |
| Phục hồi khi thử lại | `TC-C01-04` bấm `Try again` sau khi API trả lại mảng hợp lệ, thấy hai bài | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-04_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-04_After.json) |
| Báo lỗi phần tử sai trong mảng | `TC-C01-05` từ chối `[{}]` và cho phép thử lại | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-05_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-05_After.json) |
| Hồi quy danh sách ở hồ sơ công khai | `TC-C01-06` hiện bài và số bài công khai trên hồ sơ | [Before](C01_Danh_sach_bai_viet/Before/Tests/TC-C01-06_Before.json) · [After](C01_Danh_sach_bai_viet/After/Tests/TC-C01-06_After.json) |

## Đối chứng tích hợp

`TC-C03-05-LIVE` ở phiên bản tích hợp tạo bài có hai ảnh, mở lại bài đó và dùng cùng ID để kiểm tra C01 và C02. Playwright chèn một lần phản hồi sai cấu trúc vào bảng tin và một lần gián đoạn vào chi tiết. Các lần thử lại gọi backend kiểm thử. Ca còn kiểm tra HTTP 404 thực và thông báo tương ứng. [Kết quả ca tích hợp](Integration/Browser/C03/Tests/TC-C03-05-LIVE_Integration.json) · [Ảnh, log và kiểm thử tích hợp](Integration/)
