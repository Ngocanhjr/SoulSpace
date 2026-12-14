# Kiểm chứng backend và PostgreSQL

Backend dùng mã Java và migration của baseline `959ceccd1b5cbbe299baeac1a7943a76526bb8c0`, giữ nguyên trong cả ba thay đổi frontend. Môi trường gồm Java 21.0.10, Spring Boot 4.1.1, PostgreSQL 17.11 với image `postgres:17.11-bookworm`, Tomcat và PostgreSQL cùng bind loopback ở cổng được cấp cho lượt chạy. Database sạch có schema ứng dụng do Flyway tạo và hai role `soulspace_migrator`, `soulspace_runtime`. Dữ liệu người dùng, bài viết và ảnh đều là fixture.

## Điều kiện cập nhật môi trường thử nghiệm

Lần đầu chỉ dùng migration V1–V5. Feed trống trả HTTP 200 với `[]`, bài viết có UUID không tồn tại trả HTTP 404 với mã `BLOG_NOT_FOUND`, còn `POST /api/v1/blogs` trả 500 và backend ghi `BadSqlGrammarException`. Tại bước tạo bài, `BlogService.create` gọi `EmbeddingJobRepository.enqueue` có lệnh `INSERT INTO public.blog_embedding_jobs`. Năm migration của ứng dụng trong lượt chạy chưa tạo quan hệ này. Lượt kiểm thử Java trong điều kiện đó ghi nhận 26 PASS và 14 FAIL. [Log lần chạy HTTP](backend-browser.log) · [Log hồi quy lần đầu](backend-regression.log)

Lượt đối chứng tiếp theo nạp một migration repeatable trong classpath kiểm thử để cấp quan hệ `blog_embedding_jobs` với các cột lệnh enqueue sử dụng. Fixture chỉ được áp dụng vào database Docker của tác vụ. Embedding worker tắt. Cloudinary được thay bằng đối tượng thử nghiệm lưu và trả đúng byte ảnh. Backend, giao dịch ghi bài, phân quyền phiên/CSRF, các endpoint, JDBC và PostgreSQL chạy thật. [Fixture SQL](../../workspace/scripts/integration-queue-fixture.sql)

## Kết quả kiểm thử

| Phép kiểm tra | Loại | Kết quả |
| --- | --- | --- |
| `TC-C01-02` trên database sạch | HTTP thật và PostgreSQL | PASS. Feed trả `[]`. |
| `TC-C02-01` với UUID không tồn tại | HTTP thật và PostgreSQL | PASS. API trả 404 `BLOG_NOT_FOUND`. |
| `TC-C03-05` với request trực tiếp gồm A và B | HTTP multipart thật, PostgreSQL và nhà cung cấp ảnh mô phỏng | PASS. POST trả hai đường dẫn; hai hàng `ATTACHED` ở vị trí 0 và 1; gọi lại GET bài viết và từng ảnh khớp dữ liệu đã tải. |
| `TC-C01-03` và `TC-C02-05` sau khi ghi | HTTP thật và PostgreSQL | PASS. Feed và chi tiết trả ID bài, nội dung và hai URL ảnh đã lưu. |
| `TC-C03-05` trình duyệt phiên bản gốc | Trình duyệt, backend, PostgreSQL và nhà cung cấp ảnh mô phỏng | FAIL. Hai lượt chọn chỉ dẫn đến một hàng `ATTACHED`. [Kết quả truy vấn](backend-C03-Before-db.csv) |
| `TC-C03-05` trình duyệt sau sửa C03 | Trình duyệt, backend, PostgreSQL và nhà cung cấp ảnh mô phỏng | PASS. Hai lượt chọn dẫn đến hai hàng `ATTACHED` theo đúng vị trí 0, 1. [Kết quả truy vấn](backend-C03-After-db.csv) |
| `TC-C03-05` kiểm tra chéo trên bản tích hợp | Trình duyệt, backend, PostgreSQL và nhà cung cấp ảnh mô phỏng | PASS. Hai hàng `ATTACHED` theo thứ tự 0, 1 cho bài `01a21ddf-5ce9-75ca-be31-c5fadf8b7691`. [Log Java](backend-browser-fixture.log) |
| `LocalAuthenticationTests` | Tích hợp MVC và bảo mật với dữ liệu mô phỏng | 17 PASS. |
| `BlogApiTests` | Tích hợp MVC, JPA, JDBC và PostgreSQL với nhà cung cấp ảnh mô phỏng | 18 PASS. |
| `BlogCreationTransactionTests` và `InteractionTransactionTests` | Đơn vị Java với Mockito | 5 PASS. |

[Log kiểm tra HTTP và đối chứng trình duyệt](backend-browser-fixture.log) · [Log 40 phép kiểm thử Java](backend-regression-fixture.log)

Hai file CSV dùng truy vấn chỉ đọc dưới đây, với `$1` là UUID của bài viết trong phản hồi POST tương ứng.

```sql
SELECT b.id AS blog_id, i.position, a.state
FROM blogs b
JOIN blog_images i ON i.blog_id = b.id
JOIN media_assets a ON a.id = i.asset_id
WHERE b.id = $1::uuid
ORDER BY i.position;
```

## Tái chạy

Chạy hai lệnh từ gốc repository với quyền truy cập Docker Linux engine, image PostgreSQL trên có sẵn, JDK 21, Maven và dependency Maven đã cache. Script dùng Maven offline, một container có tên/label riêng và cổng ngẫu nhiên, tự dừng container do chính lượt chạy tạo. Mã Java thử nghiệm đã qua Spotless AOSP.

```powershell
& ./baotri/workspace/scripts/integration-backend.ps1 -Mode Regression -QueueFixture -RunId retry1
& ./baotri/workspace/scripts/integration-backend.ps1 -Mode Browser -QueueFixture -RunId retry1
```

Chế độ `Browser` công bố địa chỉ loopback và người dùng giả trong `ready.json` thuộc thư mục lượt chạy tại `workspace/temporary`. Trình duyệt dùng cùng origin của frontend qua proxy `/api` đến địa chỉ đó để thực hiện đăng nhập, đăng ảnh và kiểm tra feed/chi tiết. Ghi UUID bài được tạo bằng trình duyệt vào file `stop` của lượt chạy để xác nhận hai hàng ảnh trong database rồi giải phóng dịch vụ. Ghi `SKIP_BROWSER` khi chỉ chạy phép kiểm tra HTTP của Java. Log gốc nằm trong thư mục lượt chạy. Các log liên kết phía trên đã qua bước loại mật khẩu thử nghiệm nếu xuất hiện.

Phạm vi tích hợp gồm database riêng và nhà cung cấp ảnh mô phỏng. Bộ Playwright kiểm tra mất mạng, HTTP 500 có kiểm soát và API trả dữ liệu sai định dạng cho C01/C02. Lượt backend thiếu quan hệ enqueue được giữ làm minh chứng về cấu hình môi trường.
