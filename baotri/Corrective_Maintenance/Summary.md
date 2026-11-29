# Tổng kết bảo trì hiệu chỉnh SoulSpace

Đã sửa và kiểm chứng ba yêu cầu theo thứ tự C03 → C02 → C01. Phạm vi thay đổi gồm ba thành phần React trên luồng đăng bài, tải chi tiết và tải danh sách. Bản bàn giao cục bộ trên nhánh `codex/soulspace-corrective-maintenance`.

## Phiên bản

| Mốc | Commit |
|---|---|
| Baseline trên `master` | `959ceccd1b5cbbe299baeac1a7943a76526bb8c0` |
| C03 | `b60ea214533b53925e416441c89b9bd0b6d91c61` |
| C02 | `da4f67e1c3c1499d02202e13331554093eb49c97` |
| C01 và bản tích hợp sau bảo trì | `f811ccac4673cd351e0cd6b61d5ab94800c665d0` |

## Kết quả từng yêu cầu

| Mã | Hiện trạng và nguyên nhân | Sửa đổi | Trước → sau, trình duyệt với HTTP có kiểm soát |
|---|---|---|---|
| C03 | Mỗi lượt chọn chỉ kiểm tra số tệp mới rồi thay thế danh sách trong bản nháp. Sau hai lượt, multipart chỉ còn tệp cuối. | `PostPage.jsx` kiểm tra tổng số ảnh và nối lượt chọn hợp lệ. Lượt chọn vượt giới hạn hoặc sai định dạng giữ nguyên bản nháp. | 1 PASS, 5 FAIL → 6 PASS. [Báo cáo](C03_Chon_anh/Test_Report.md) · [Patch](C03_Chon_anh/Changes.patch) |
| C02 | Request lỗi mạng hoặc HTTP 500 cũng xóa bài, rơi vào cùng nhánh không tìm thấy với HTTP 404. | `PostDetailPage.jsx` hiển thị lỗi tải và nút thử lại cho lỗi khác 404. Lượt thử lại dùng cùng effect có thể hủy. | 3 PASS, 3 FAIL → 6 PASS. [Báo cáo](C02_Chi_tiet_bai_viet/Test_Report.md) · [Patch](C02_Chi_tiet_bai_viet/Changes.patch) |
| C01 | Phản hồi sai cấu trúc dừng xử lý nhưng không đặt trạng thái lỗi, khiến UI báo danh sách trống hoặc dựng thẻ thiếu dữ liệu. | `ListPost.jsx` kiểm tra mảng và các trường thiết yếu của từng bài, hiển thị trạng thái lỗi và gửi lại GET khi người dùng thử lại. | 3 PASS, 3 FAIL → 6 PASS. [Báo cáo](C01_Danh_sach_bai_viet/Test_Report.md) · [Patch](C01_Danh_sach_bai_viet/Changes.patch) |

## Tích hợp và hồi quy

- **Đối chứng giao diện.** Tổng cộng 7 PASS, 11 FAIL trên baseline, sau bảo trì 18 PASS. Chạy lại toàn bộ 18 ca trên commit tích hợp cũng đạt. [Chỉ mục minh chứng](Evidence_Index.md)
- **Trình duyệt, Spring Boot và PostgreSQL.** C03 lưu một ảnh ở baseline và hai ảnh đúng thứ tự sau bảo trì. Bản tích hợp đọc lại cả hai ảnh. C01 và C02 thử lại thành công với HTTP 200 thật sau lỗi mô phỏng. C02 còn xác nhận HTTP 404 thật. [Báo cáo tích hợp](Integration/Integration_Report.md)
- **Hồi quy và build.** 21 kiểm thử frontend đạt với bộ nạp môi trường Vite. 40 kiểm thử Java đạt với PostgreSQL thử nghiệm, fixture hàng đợi và kho ảnh mô phỏng. Build Vite đạt, có cảnh báo kích thước bundle JavaScript. [Nhật ký build](Integration/frontend-build.log) · [Báo cáo backend](Integration/backend-verification.md)

## Ảnh minh chứng tiêu biểu

| Mã | Trước | Sau |
|---|---|---|
| C03 | [Chi tiết bài chỉ có ảnh B](C03_Chon_anh/Before/Screenshots/TC-C03-05-LIVE_Before_reloaded.png) | [Chi tiết có A và B](C03_Chon_anh/After/Screenshots/TC-C03-05-LIVE_After_reloaded.png) |
| C02 | [Lỗi mạng hiển thị không tìm thấy](C02_Chi_tiet_bai_viet/Before/Screenshots/TC-C02-04_Before_failure.png) | [Thông báo lỗi tải](C02_Chi_tiet_bai_viet/After/Screenshots/TC-C02-04_After_failure.png) · [Bài tải được](C02_Chi_tiet_bai_viet/After/Screenshots/TC-C02-04_After_recovered.png) |
| C01 | [Phản hồi lỗi hiển thị trống](C01_Danh_sach_bai_viet/Before/Screenshots/TC-C01-04_Before_failure.png) | [Thông báo lỗi tải](C01_Danh_sach_bai_viet/After/Screenshots/TC-C01-04_After_failure.png) · [Danh sách tải được](C01_Danh_sach_bai_viet/After/Screenshots/TC-C01-04_After_recovered.png) |

## Giới hạn và bàn giao

Các tiêu chí C01, C02, C03 đạt trong môi trường đối chứng. PostgreSQL sạch chỉ nạp migration ứng dụng V1–V5 gặp thiếu bảng `public.blog_embedding_jobs` khi tạo bài. Ca tích hợp đạt khi nạp fixture cho bảng trong database thử nghiệm. Việc kiểm tra cấu hình triển khai sạch và dịch vụ Cloudinary thật còn ngoài kết quả đã chứng minh. Các phản hồi sai cấu trúc, mất mạng và HTTP 500 được chèn có kiểm soát. [Điều kiện và bằng chứng](Integration/backend-verification.md)

Nhánh bảo trì có ba commit mã nguồn cục bộ. `master` giữ tại baseline. Các thay đổi tài liệu có sẵn được giữ nguyên. Hồ sơ bảo trì và workspace nằm trong `baotri/` dưới dạng tệp cục bộ. [Kế hoạch](Maintenance_Plan.md) · [Ma trận truy vết](Traceability_Matrix.md)
