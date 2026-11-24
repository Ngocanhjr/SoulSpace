# Chụp minh chứng kiểm thử SoulSpace

Chạy các lệnh PowerShell từ thư mục gốc dự án khi Docker Desktop đang chạy và dự án đã có `.env.docker`. Các ca tạo dữ
liệu chạy trên database riêng `soulspace_evidence`. Script kiểm thử tương tác tự hoàn tác dữ liệu mẫu. Kịch bản hai
phiên lưu dữ liệu mẫu để đối chiếu sau COMMIT.

## 1. Chuẩn bị database thử

```powershell
docker compose --env-file .env.docker up -d --wait postgres
docker compose --env-file .env.docker exec -T postgres createdb -U postgres -T template0 soulspace_evidence
```

Chỉ chạy `createdb` một lần. Nếu tên đã tồn tại, kiểm tra đó là database thử đã chuẩn bị trước khi chạy tiếp. Khối dưới
đây dùng các role đã được provision khi Compose khởi tạo. Nó áp dụng các tệp SQL V1–V5 trực tiếp bằng psql, phù hợp để
thử nghiệp vụ. Nếu database thử đã được Flyway migrate thì bỏ qua khối này.

```powershell
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
function Invoke-EvidenceSql {
    param([string]$Sql)
    $Sql | docker compose --env-file .env.docker exec -T postgres psql -X -U postgres -d soulspace_evidence -v ON_ERROR_STOP=1 -P pager=off
    if ($LASTEXITCODE -ne 0) { throw 'SQL evidence command failed.' }
}

Invoke-EvidenceSql @'
GRANT CONNECT, CREATE ON DATABASE soulspace_evidence TO soulspace_migrator;
GRANT CONNECT ON DATABASE soulspace_evidence TO soulspace_runtime;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO soulspace_migrator;
GRANT USAGE ON SCHEMA public TO soulspace_runtime;
SET ROLE soulspace_migrator;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO soulspace_runtime;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
'@

Get-ChildItem -LiteralPath soulspace/src/main/resources/db/migration -Filter '*.sql' -File |
    Where-Object { $_.Name -match '^V[1-5]__' } |
    Sort-Object Name |
    ForEach-Object {
        Invoke-EvidenceSql ("SET ROLE soulspace_migrator;`nBEGIN;`n" +
            (Get-Content -LiteralPath $_.FullName -Raw -Encoding utf8) + "`nCOMMIT;")
    }
```

Để chụp Flyway thực tế, dùng một database do ứng dụng migrate và truy vấn bảng lịch sử. Không áp dụng đồng thời cách
chạy SQL thủ công và Flyway lên cùng một database mới.

```sql
SELECT version, description, success
FROM public.flyway_schema_history
WHERE version IN ('1', '2', '3', '4', '5')
ORDER BY installed_rank;
```

## 2. Stored Procedure, Trigger và rollback

```powershell
Invoke-EvidenceSql (Get-Content -LiteralPath infra/postgres/tests/report-interactions.sql -Raw -Encoding utf8)
```

Chụp bảng có các cột `test_case`, `observed`, `expected` và `result`. Với TX02, giữ ba hàng liên tiếp trong một ảnh.
Trước lỗi có quan hệ, bộ đếm và thông báo là `1 / 2 / 1`. Lỗi đăng lại trùng có SQLSTATE `23505`. Sau khi giao dịch con
hoàn tác, ba giá trị là `0 / 1 / 0`. Kết quả `PASS` chỉ xuất hiện sau khi đối chiếu giá trị từng bước.

## 3. COMMIT và hai phiên ghi đồng thời

Nếu dùng SQL Console, có thể giữ nguyên kết nối IntelliJ hiện tại tới database local `soulspace`
bằng `soulspace_runtime`. Mở hai console có kết nối riêng trên cùng database và
chạy [report-concurrent-share.sql](report-concurrent-share.sql) theo từng khối A/B. Khối 1A tạo hai tài khoản và một bài
mẫu. Sau khi chụp xong, khối 6 xóa đúng hai tài khoản mẫu. Khóa ngoại xóa theo bài mẫu và các bản ghi liên quan.

Mở hai cửa sổ PowerShell và chạy lệnh dưới đây ở cả hai cửa sổ. Mục này ghi dữ liệu mẫu vào database thử. Chụp kết quả
chờ khóa, lỗi trùng và trạng thái cuối theo thứ tự.

```powershell
docker compose --env-file .env.docker exec postgres psql -X -U postgres -d soulspace_evidence -P pager=off
```

**Phiên A**. Tạo dữ liệu mẫu một lần, sau đó mở giao dịch đăng lại và giữ giao dịch ở trạng thái chưa commit.

```sql
SELECT current_database() = 'soulspace_evidence' AS evidence_db \gset
\if :evidence_db
\else
  \quit
\endif
SET ROLE soulspace_runtime;
BEGIN;
INSERT INTO users (id, username, password_hash, fullname) VALUES
    ('e4000000-0000-0000-0000-000000000001', 'reporttxauthor', 'TEST_ONLY', 'Author'),
    ('e4000000-0000-0000-0000-000000000002', 'reporttxreader', 'TEST_ONLY', 'Reader');
INSERT INTO blogs (id, author_id, content, published) VALUES
    ('e4100000-0000-0000-0000-000000000001', 'e4000000-0000-0000-0000-000000000001',
     'Concurrent share fixture', true);
COMMIT;

SET application_name = 'evidence_share_a';
BEGIN;
CALL sp_share_blog('e4000000-0000-0000-0000-000000000002',
                   'e4100000-0000-0000-0000-000000000001');
```

**Phiên B**. Gửi cùng yêu cầu trong khi phiên A chưa commit. Hai timeout được nới trong giao dịch thử để đủ thời gian
chụp.

```sql
SELECT current_database() = 'soulspace_evidence' AS evidence_db \gset
\if :evidence_db
\else
  \quit
\endif
SET ROLE soulspace_runtime;
SET application_name = 'evidence_share_b';
\set VERBOSITY verbose
BEGIN;
SET LOCAL lock_timeout = '60s';
SET LOCAL statement_timeout = '65s';
CALL sp_share_blog('e4000000-0000-0000-0000-000000000002',
                   'e4100000-0000-0000-0000-000000000001');
```

**Phiên A**. Trong khi phiên B đang chờ, chạy SELECT, chụp kết quả có `wait_event_type = Lock`, rồi commit trong vòng 60
giây.

```sql
RESET ROLE;
SELECT application_name, wait_event_type, wait_event, pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE application_name = 'evidence_share_b';
COMMIT;
```

**Phiên B**. Sau khi nhận `23505 ALREADY_SHARED`, hoàn tác giao dịch lỗi rồi đối chiếu trạng thái đã commit. Kết quả
mong đợi là `1 / 1 / 1`.

```sql
ROLLBACK;
SELECT (SELECT count(*) FROM blog_shares WHERE blog_id = b.id) AS share_rows,
       b.shares_count,
       (SELECT count(*) FROM notifications
        WHERE blog_id = b.id AND type = 'BLOG_SHARE') AS share_notifications
FROM blogs b WHERE b.id = 'e4100000-0000-0000-0000-000000000001';
```

Để lặp lại phần hai phiên, dùng database thử mới hoặc đổi đồng bộ tên hai tài khoản và ba UUID trong các đoạn trên. Ghi
ca này là phép thử SQL hai phiên. Ca trình duyệt cần thực hiện riêng trên giao diện.

## 4. Chỉ mục

Trên hai database benchmark đã chuẩn bị, dùng [verify-benchmark.sql](../../../docs/index/verify-benchmark.sql) để đối
chiếu dữ liệu và chỉ mục, sau đó chạy [compare-index.sql](../../../docs/index/compare-index.sql) trên từng bản. Giữ cùng
tham số và đảo thứ tự bản có V2 và bản đối chứng giữa hai đợt như trong báo cáo.

```powershell
$with = 'soulspace_benchmark_with_index'
$without = 'soulspace_benchmark_without_index'
foreach ($db in @($with, $without)) {
    Get-Content -LiteralPath docs/index/verify-benchmark.sql -Raw -Encoding utf8 |
        docker compose --env-file .env.docker exec -T postgres psql -X -U postgres -d $db -v ON_ERROR_STOP=1 -P pager=off
    if ($LASTEXITCODE -ne 0) { throw "Verification failed for $db" }
}
foreach ($db in @($with, $without, $without, $with)) {
    ("SET ROLE soulspace_runtime;`n" + (Get-Content -LiteralPath docs/index/compare-index.sql -Raw -Encoding utf8)) |
        docker compose --env-file .env.docker exec -T postgres psql -X -U postgres -d $db -v ON_ERROR_STOP=1 -P pager=off
    if ($LASTEXITCODE -ne 0) { throw "Benchmark failed for $db" }
}
```

Chụp tên database, số chỉ mục, cùng UUID truy vấn, số hàng và bảng p50/p95. Kết quả chạy mới cần ghi là lần đo mới nếu
khác hai đợt đã ghi trong V9.

## 5. Đối chiếu lượt thích từ trình duyệt đến PostgreSQL

Dùng IntelliJ với kết nối `soulspace | soulspace_runtime` nếu đó là database backend đang dùng. Chọn một bài công khai
của tài khoản A và đăng nhập web bằng tài khoản B khác A. Lấy UUID bài ở cuối đường dẫn `/post/<UUID>`.
Mở [report-browser-blog-like.sql](report-browser-blog-like.sql) rồi thay hai giá trị trong `VALUES` bằng UUID bài và
username của B.

1. Chạy câu SELECT ở IntelliJ và chụp **ảnh trước thao tác**. Kết quả cần có một dòng đúng bài, `author` là A, `actor`
   là B, `actor_like_rows = 0` và `blog_like_notifications = 0`. Ghi lại `likes_count`. Nếu không có dòng, kiểm tra
   UUID, username, quyền công khai hoặc database đang kết nối. Nếu thông báo đã có, chọn bài hoặc tài khoản khác để đo
   lượt thích đầu tiên.
2. Trên web, mở DevTools → **Network**, bấm **Like đúng một lần**, rồi chọn yêu cầu `POST /api/v1/blogs/<UUID>/like`.
   Chụp **ảnh thao tác** có trạng thái HTTP 200 và tab **Response** hiển thị `blogId`, `liked: true` và `likesCount`.
   Nếu muốn thấy cả nút thích, đặt Network cạnh giao diện. Tránh chụp tab chứa cookie hoặc token xác thực.
3. Chạy lại **cùng câu SELECT** trong IntelliJ, giữ nguyên UUID và username. Chụp **ảnh sau thao tác**
   khi `actor_like_rows = 1`, `likes_count` tăng 1 và khớp `likesCount` của API, `blog_like_notifications = 1`. Cột
   thông báo chỉ đếm thông báo `BLOG_LIKE` do B thực hiện và gửi tới tác giả A.

Đưa ba ảnh theo thứ tự trước thao tác, kết quả API và sau thao tác vào mục 4.3.1. Câu SELECT chỉ đọc dữ liệu. Thao tác
bấm thích trên web ghi một lượt thích thật vào bài đã chọn.

Nếu chỉ lấy minh chứng tầng PostgreSQL, chạy toàn bộ [report-sql-blog-like.sql](report-sql-blog-like.sql) trong IntelliJ
bằng `soulspace_runtime` trên database local `soulspace`. Script tạo bài công khai mới của `rhnane` trong giao dịch rồi
dùng `ngocanh` để thử thích. Chụp cả hai dòng `BEFORE` và `AFTER CALL`. Ba giá trị lần lượt là số bản ghi thích, bộ đếm
và số thông báo, từ `0 / 0 / 0` thành `1 / 1 / 1`. Script rollback cả bài mẫu và tương tác sau khi in kết quả. Phép thử
gọi thủ tục trực tiếp nên minh chứng ở tầng PostgreSQL.


