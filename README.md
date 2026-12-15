# Chạy SoulSpace trên Windows

## 1. Chuẩn bị

Cài **Docker Desktop**, **JDK 21 trở lên** và **Node.js 22.12 trở lên**. Mở Docker Desktop.

Thư mục gốc **SoulSpace** là thư mục có `compose.yaml`. Mỗi khối PowerShell bên dưới bắt đầu từ đó. Nếu đã có `.env.docker` đang dùng được, giữ nguyên và sang bước 2.

**Lần đầu chạy trên máy mới:** tạo file `.env.docker` cạnh `compose.yaml`, chép nội dung dưới đây rồi thay ba giá trị mật khẩu bằng ba mật khẩu khác nhau. Đây là mật khẩu database. Bạn sẽ đặt mật khẩu đăng nhập SoulSpace riêng ở bước 3.

```dotenv
POSTGRES_DB=soulspace
POSTGRES_PASSWORD=THAY_MAT_KHAU_POSTGRES
DB_URL=jdbc:postgresql://127.0.0.1:5432/soulspace
DB_USER=soulspace_runtime
DB_PASSWORD=THAY_MAT_KHAU_RUNTIME
FLYWAY_URL=jdbc:postgresql://127.0.0.1:5432/soulspace
FLYWAY_USER=soulspace_migrator
FLYWAY_PASSWORD=THAY_MAT_KHAU_FLYWAY
```

## 2. Chạy từng dịch vụ

1. **PostgreSQL trong Docker.**

   ```powershell
   docker compose --env-file .env.docker up -d postgres
   ```

2. **Backend trên Windows.** Dừng backend hiện có trước khi đóng gói. Mở PowerShell mới, chạy lệnh đóng gói ở lần đầu hoặc sau khi đổi code. Giữ terminal mở sau khi chạy JAR.

   ```powershell
   cd soulspace
   .\mvnw.cmd -DskipTests "-Dmaven.jar.forceCreation=true" package
   java -jar target/soulspace-0.0.1-SNAPSHOT.jar --spring.profiles.active=db-local,web-local
   ```

   Chờ trang [kiểm tra backend](http://127.0.0.1:8080/actuator/health) trả `UP`. Nếu cần đóng gói lại, dừng backend đang dùng JAR bằng **Ctrl+C** trước.

3. **Nếu database vừa tạo hoặc chưa có các bảng embedding**, mở PowerShell mới ở thư mục gốc và chạy script chuẩn bị trước khi đăng bài. Script giữ nguyên các bảng và dữ liệu embedding đã có.

   ```powershell
   Get-Content -Raw semantic-search/scripts/setup-embeddings.sql | docker compose --env-file .env.docker exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U postgres -d "$POSTGRES_DB"'
   ```

4. **Frontend trên Windows.** Mở PowerShell mới. Chạy `npm ci` ở lần đầu. Giữ terminal mở và vào [SoulSpace](http://localhost:5173/).

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

5. **ML Services trong Docker**, cổng `8011` (phân loại chủ đề) và `8012` (kiểm duyệt HATE/OFFENSIVE). Cả hai dịch vụ khởi động được khi thư mục mô hình còn trống.

   ```powershell
   docker compose --env-file .env.docker --profile ml up -d topic-classification content-moderation
   ```

6. **Frontend Admin trên Windows**, cổng `5174`. Mở PowerShell mới ở thư mục gốc.

   ```powershell
   cd frontend-admin
   npm ci
   npm run dev
   ```

   Mở [SoulSpace Admin](http://localhost:5174/). Dùng cùng hostname `localhost` cho cả hai giao diện để chia sẻ cookie đăng nhập. Vite chuyển `/api` của Admin đến Spring Boot tại `127.0.0.1:8080`. Nếu backend chạy ở địa chỉ khác, đặt `$env:SOULSPACE_BACKEND_URL` trước khi chạy Vite.

   Khi triển khai, build từng frontend bằng `npm ci` và `npm run build`. Phục vụ `dist/` qua HTTPS và chuyển `/api` trên từng origin đến Spring Boot. Đặt `VITE_API_BASE_URL=` trong `frontend/.env.production.local` để frontend người dùng gọi `/api` cùng origin. Cấu hình `VITE_ADMIN_APP_URL` trên frontend và `VITE_USER_APP_URL` trên frontend-admin lúc build. Dùng cùng hostname, cổng hoặc đường dẫn riêng để chia sẻ phiên, kể cả khi đăng nhập Google. Với hai hostname, tài khoản chỉ dùng Google cần đặt mật khẩu SoulSpace trong frontend người dùng trước để đăng nhập trực tiếp vào Admin.

## 3. Đăng ký và vào trang admin

1. Mở [Sign Up](http://localhost:5173/#/signup). Điền **Full Name**, **Username** và tự đặt **Password**. **Birthday** có thể để trống. Bấm **Sign Up**, rồi [đăng nhập](http://localhost:5173/#/signin). Nếu đã có tài khoản, đăng nhập bằng mật khẩu hiện tại.
2. Để vào **SoulSpace Admin**, người vận hành PostgreSQL cấp quyền cho tài khoản cần quản trị. Đổi `nhan1` ở dòng `\set username nhan1` thành username đã đăng ký, bỏ dấu `@` nếu có. Dán cả khối tại dấu nhắc `PS ...>` trong thư mục gốc.

   ```powershell
   @'
   \set username nhan1
   INSERT INTO public.topic_admins (user_id)
   SELECT id FROM public.users WHERE username = :'username'
   ON CONFLICT DO NOTHING;

   SELECT u.username, (a.user_id IS NOT NULL) AS is_admin
   FROM public.users u
   LEFT JOIN public.topic_admins a ON a.user_id = u.id
   WHERE u.username = :'username';
   '@ | docker compose --env-file .env.docker exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U postgres -d "$POSTGRES_DB"'
   ```

   Cột `is_admin` hiện **`t`** là đã có quyền. Nếu thấy `(0 rows)`, kiểm tra lại username đã đăng ký.

3. Nhấn **F5**, bấm avatar trong thanh điều hướng SoulSpace rồi chọn **Chuyển sang quản trị** để mở [Dashboard Admin](http://localhost:5174/#/dashboard). Nút **Về SoulSpace** ở sidebar Admin mở lại trang người dùng. Hai giao diện dùng chung phiên khi mở cùng hostname.

## 4. Thử đăng bài và phân loại

- **Đăng bài.** Bấm nút **+** ở thanh bên, nhập nội dung rồi bấm **Post**. Khi chưa có mô hình hoạt động, vào **Quản lý mô hình → Làm mới** để thấy tác vụ ở **Đang chờ**.
- **Cài và chọn mô hình.** Khi danh sách báo **Chưa có mô hình nào**, đặt bộ mô hình đã train vào đúng thư mục trong `ML/topic-classification/models/`. Xem [tên tệp và mẫu manifest](ML/topic-classification/README.md#cài-artifact). Bấm **Làm mới → Áp dụng**. Hộp xác nhận mặc định chỉ áp dụng cho các lượt phân loại mới.
- **Xem kết quả.** Khi có mô hình hoạt động, nhập câu thử trong mục **Thử phân loại** rồi bấm **Dự đoán**. Với bài đăng thật, vào **Quản lý nội dung** trong Admin để xem chủ đề và kết quả phân loại.
- Xem [kiến trúc, API và phạm vi quản trị](docs/admin-ml-integration.md).

## 5. Dừng SoulSpace

Nhấn **Ctrl+C** trong terminal backend, frontend và frontend-admin. Từ thư mục gốc, dừng PostgreSQL và ML Service bằng lệnh dưới đây. Dữ liệu database được giữ lại.

```powershell
docker compose --env-file .env.docker --profile ml stop
```
