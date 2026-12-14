# Kiểm chứng tích hợp và hồi quy

Phiên bản tích hợp là `f811ccac4673cd351e0cd6b61d5ab94800c665d0`. Ba thay đổi nằm trong cùng bản chạy React/Vite. Tất cả phép kiểm trong bảng là tự động. Ảnh đại diện được mở kiểm tra trực quan sau khi chạy.

| Kiểm tra | Môi trường | Kết quả | Minh chứng |
|---|---|---|---|
| C03 → C02 → C01, 18 ca đối chứng | Chromium 156.0.8078.4, 1440 × 1000. Giao diện Vite chạy thực, Playwright kiểm soát HTTP. | 18 PASS, gồm 14 ca tối thiểu và 4 ca bổ sung. | [Kết quả C03](Browser/C03/Tests/) · [C02](Browser/C02/Tests/) · [C01](Browser/C01/Tests/) |
| Đăng, lưu và mở lại bài C03 | Chromium → Vite cùng origin → Spring Boot → JDBC/PostgreSQL. Kho ảnh mô phỏng lưu byte ảnh. | PASS. POST gửi `A.png`, `B.png`. GET đọc lại đủ hai ảnh theo thứ tự. SHA-256 của hai phản hồi ảnh khớp ảnh đầu vào. | [Kết quả](Browser/C03/Tests/TC-C03-05-LIVE_Integration.json) · [Ảnh](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_reloaded.png) |
| Thử lại danh sách C01 | Cùng bài vừa tạo. Playwright chèn một phản hồi HTTP 200 sai cấu trúc. Request thử lại đi tới Spring Boot. | PASS. Ứng dụng hiển thị lỗi và gửi lại GET, HTTP 200 trả danh sách chứa bài vừa tạo. | [Ảnh lỗi](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_C01_feed_error.png) · [Ảnh phục hồi](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_C01_feed_retry.png) |
| Thử lại chi tiết C02 và kiểm tra 404 | Cùng bài vừa tạo. Playwright chặn một request chi tiết. Hai request sau đi tới Spring Boot. | PASS. Thử lại nhận HTTP 200 và hiện bài. Mở UUID không tồn tại nhận HTTP 404 và hiện `Post not found.`. | [Ảnh lỗi](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_C02_detail_error.png) · [Ảnh phục hồi](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_C02_detail_retry.png) · [Ảnh 404](Browser/C03/Screenshots/TC-C03-05-LIVE_Integration_C02_real_404.png) |
| Đơn vị frontend hiện có | Node 22.18.0. Bộ nạp thử nghiệm cung cấp `import.meta.env.DEV` như Vite cho module API. | 21 PASS ở baseline và 21 PASS sau bảo trì. Phủ auth/CSRF, like, repost, bình luận, quyền mở trang và thời gian. | [Trước](frontend-unit-vite-env-before.log) · [Sau](frontend-unit-vite-env-after.log) |
| Java đơn vị và tích hợp | Java 21.0.10, Spring Boot, PostgreSQL riêng, fixture hàng đợi và kho ảnh mô phỏng. Backend cùng revision ở cả hai bản frontend. | 40 PASS, gồm 5 ca đơn vị giao dịch, 17 ca xác thực cục bộ và 18 ca API bài viết. | [Báo cáo backend](backend-verification.md) · [Log Maven](backend-regression-fixture.log) |
| Build frontend | Vite 7.2.6, cấu hình của ứng dụng, đầu ra tại workspace. | PASS. Có cảnh báo bundle JS vượt 500 kB sau minify. | [Log build](frontend-build.log) |

Log trình duyệt của ca tích hợp lưu chuỗi POST, GET bảng tin, GET chi tiết, lỗi được chèn, các lần thử lại và 404. C03 tạo dữ liệu mà C01 và C02 đọc, nên ca này kiểm tra ba bản sửa sử dụng cùng một bài trong một phiên đăng nhập. [Log HTTP](Browser/C03/Logs/TC-C03-05-LIVE_Integration.jsonl)

## Giới hạn kiểm chứng

- Lần chạy backend chỉ với V1–V5 cho thấy `POST /api/v1/blogs` trả 500 do thiếu bảng `public.blog_embedding_jobs`, với 14 ca Java FAIL và 26 PASS. Lượt đạt nạp fixture cho bảng trong database thử nghiệm và tắt worker. [Chi tiết và log gốc](backend-verification.md)
- Kiểm tra `node --test` trực tiếp ghi 9 PASS và 4 FAIL ở cả hai phiên bản. Các lỗi xuất phát từ `import.meta.env` khi chạy ngoài Vite. Lượt 21 PASS dùng bộ nạp tại workspace, không thay đổi module ứng dụng. [Trước](frontend-unit-before.log) · [Sau](frontend-unit-after.log)
- Các ảnh dùng một kích thước desktop. Kiểm thử không đi ra mạng ngoài, vì vậy avatar từ nguồn ngoài có thể hiển thị ảnh lỗi. Cloudinary thật, dữ liệu vận hành, trình duyệt khác và thiết bị di động chưa được kiểm chứng.

## Tái chạy cục bộ

Chạy từ gốc repo với Node 22 và dependency frontend đã cài, cùng Python 3.12, Playwright 1.58.0 và Chromium tương thích. Trong lệnh dưới đây, `python` là trình thông dịch đã cài Playwright. Tạo môi trường backend theo báo cáo backend trước khi chạy chế độ `--live` và dùng `ready.json` của đúng lượt. Có thể dùng `--browser` để chỉ định executable Chromium có sẵn và `--port` để chọn cổng loopback trống. Dùng `--scratch` để tái chạy mà vẫn giữ bộ hồ sơ chính thức.

```powershell
python -B baotri/workspace/scripts/run-browser.py Integration C03 C02 C01 --scratch
python -B baotri/workspace/scripts/run-browser.py Integration C03 C02 C01 --live baotri/workspace/temporary/backend-browser-fixture/ready.json --scratch
node baotri/workspace/scripts/build-frontend.mjs
```

Chọn đúng commit baseline hoặc commit sau bảo trì khi tái chạy đối chứng. Script lưu commit HEAD và Git blob của ba file ứng dụng để nhận diện chính xác bản đang chạy. Kết quả `After` theo từng yêu cầu được thu trước khi tạo commit riêng, vì vậy cột `git_head` có thể là commit cha. Blob tệp được thử khớp với commit bàn giao tương ứng. [Chỉ mục minh chứng](../Evidence_Index.md)
