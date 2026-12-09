# Phân loại chủ đề bài đăng SoulSpace

## Luồng đăng bài

```mermaid
sequenceDiagram
    participant U as Người đăng
    participant S as Spring Boot
    participant D as PostgreSQL
    participant W as Classification Worker
    participant M as Python ML Service
    U->>S: Tạo hoặc sửa bài
    S->>D: Lưu bài và tạo job trong cùng transaction
    D-->>S: Commit
    S-->>U: Trả kết quả đăng bài
    W->>D: Nhận job và đọc model đã chọn
    W->>M: Gửi văn bản, model ID và version
    M-->>W: 15 xác suất, threshold và nhãn đạt ngưỡng
    W->>D: Kiểm tra nội dung, generation, lease và chế độ nhãn
    W->>D: Lưu nhãn AUTO và hoàn thành job cùng transaction
```

Trigger V6 áp dụng cả cho bài tạo qua Spring lẫn lệnh ghi trực tiếp vào bảng `blogs`. Khi chỉ đổi ảnh hoặc quyền hiển thị, kết quả vẫn hợp lệ. Sửa văn bản sẽ xóa kết quả AUTO cũ, tăng generation và đưa bài vào hàng đợi. Xóa bài sẽ xóa job theo khóa ngoại. Bài chỉ ảnh hoặc ở chế độ MANUAL được đánh dấu SKIPPED. Bài không có nhãn đạt ngưỡng hoàn thành với tập nhãn AUTO rỗng.

Worker nhận từng job bằng `SKIP LOCKED`. Lượt nhận có lease 4 phút, generation và số lần nhận. Lúc ghi kết quả, worker khóa bài trước, kiểm tra quyền sở hữu job, rồi thay nhãn AUTO. Mất kết nối ML giữ job để thử lại với thời gian chờ tăng dần tới 5 phút. Sau 5 lỗi xử lý không thuộc nhóm tạm thời, job chuyển sang FAILED. Admin có thể đưa các job FAILED vào hàng đợi. Khi chưa có selection, job văn bản chờ ở PENDING.

Bảng tin lọc chủ đề yêu cầu `published=true` và `category_source=category_mode`. Mã nhãn `hoc_tap` tra theo slug `hoc-tap`, tương tự cho 14 nhãn còn lại. API công khai dùng cùng DTO và cơ chế phân trang của bảng tin. Thống kê job chỉ dành cho admin.

## Luồng Apply model

```mermaid
sequenceDiagram
    participant A as Admin
    participant S as Spring Boot
    participant D as PostgreSQL
    participant M as Python ML Service
    A->>S: Apply model và phạm vi
    S->>D: Kiểm tra ADMIN và khóa dòng cấu hình
    S->>M: Yêu cầu kích hoạt
    M->>M: Kiểm tra artifact, nạp và chạy thử
    alt Model sẵn sàng
        M-->>S: ACTIVE, version và threshold
        S->>D: Lưu cấu hình và enqueue nếu chọn phân loại lại
        D-->>S: Commit
        S-->>A: Xác nhận kích hoạt
    else Nạp hoặc chạy thử thất bại
        M-->>S: Báo lỗi, giữ model trước
        S-->>A: Apply thất bại
    end
```

PostgreSQL giữ selection đã commit. Mỗi dự đoán mang ID/version dự kiến. Spring còn kiểm tra threshold, đủ 15 xác suất hữu hạn và tính nhất quán của tập nhãn. Nếu lỗi DB xảy ra sau khi ML đã đổi, Spring yêu cầu đồng bộ lại từ selection đã commit. Một tác vụ nền tiếp tục kiểm tra mỗi 30 giây, gồm trường hợp restart và chưa từng kích hoạt model. Trong khoảng lệch trạng thái, job có thể phải chờ lần retry. Triển khai đúng một instance Python với một Uvicorn worker. Khi Apply có thể cần RAM cho cả model cũ và ứng viên.

## Khởi động local

Chạy các lệnh từ root repository. Giữ cấu hình PostgreSQL và thông tin đăng nhập hiện có trong `.env.docker`. Backend dùng Java 21 trở lên, frontend dùng Node tương thích Vite của dự án.

**PostgreSQL và backend**, trong terminal thứ nhất:

```powershell
docker compose --env-file .env.docker up -d postgres
Set-Location soulspace
.\mvnw.cmd -DskipTests package
java -jar target/soulspace-0.0.1-SNAPSHOT.jar --spring.profiles.active=db-local,web-local
```

Flyway tự chạy V6 và V7. Với database mới, sau Flyway còn cần chạy script tạo bảng embedding của SoulSpace để luồng đăng bài hiện có hoạt động. Với database đã có các bảng embedding, tiếp tục dùng cấu hình đang hoạt động. Lệnh cho database Docker local chạy từ root trong terminal riêng:

```powershell
Get-Content -Raw semantic-search/scripts/setup-embeddings.sql | docker compose --env-file .env.docker exec -T postgres sh -c 'psql -v ON_ERROR_STOP=1 -U postgres -d "$POSTGRES_DB"'
```

**ML Service**, trong terminal riêng:

```powershell
Set-Location ML/topic-classification
docker build -t soulspace-topic-classification:local .
docker run --rm -p 127.0.0.1:8011:8011 --mount "type=bind,source=$((Resolve-Path models).Path),target=/srv/topics/models,readonly" soulspace-topic-classification:local
```

Với môi trường khác, đặt `SOULSPACE_TOPIC_URL` cho Spring trước khi khởi động. Giữ dịch vụ trong mạng nội bộ. Servlet API của Spring xác thực phiên người dùng và CSRF. Hướng dẫn chạy Python trực tiếp, tên file, định dạng đầu vào và manifest mẫu nằm trong [README cài model](../ML/topic-classification/README.md).

**Frontend**, trong terminal riêng:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Mở `http://localhost:5173/#/admin/topic-classification`. Để cấp quyền, dùng database owner hoặc migrator chạy truy vấn dưới đây trong psql. Điền đúng UUID tài khoản hiện có, sau đó tải lại giao diện. Runtime chỉ có quyền SELECT trên bảng cấp quyền. Việc cấp hoặc thu hồi có hiệu lực từ request quản trị tiếp theo.

```sql
\prompt 'UUID tai khoan quan tri: ' admin_id
INSERT INTO topic_admins(user_id) VALUES (:'admin_id'::uuid) ON CONFLICT DO NOTHING;
```

## API Spring Boot

Prefix quản trị `/api/v1/admin/topic-classification`. Các lệnh POST dùng JSON, session cookie và token CSRF lấy từ `GET /api/v1/auth/csrf`. GET `/api/v1/auth/me` trả `user.role` cho giao diện. Mỗi request quản trị đều được Spring kiểm tra quyền phía server.

| Phương thức và đường dẫn | Đầu vào | Kết quả |
|---|---|---|
| GET `/models` | — | Bốn model, trạng thái runtime, phiên bản, threshold, tình trạng artifact và chi tiết lỗi |
| GET `/models/active` | — | Model đang phục vụ đúng selection, gồm `activatedAt`. Body trống nếu chưa có model phù hợp |
| POST `/models/activate` | `{"modelId":"visobert","reclassify":false}` | Model đã sẵn sàng và selection đã commit. Mặc định `reclassify=false` |
| POST `/predict` | `{"text":"Nội dung thử nghiệm"}` | `modelId, modelVersion, threshold, probabilities, selected, inferenceMs`. Giới hạn 5.000 ký tự |
| GET `/jobs` | — | Số lượng theo PENDING, PROCESSING, COMPLETED, FAILED, SKIPPED |
| POST `/jobs/reclassify` | `{"scope":"ONE","blogId":"<uuid>"}` hoặc scope ALL, UNCLASSIFIED, FAILED | `{"queued":n}` đếm bài đủ điều kiện |

GET công khai `/api/v1/soulspaces?topic=hoc_tap&limit=20` trả `items` và `nextCursor`. Truyền lại `cursor` cùng chủ đề cho trang sau. Nếu bỏ `limit`, API giữ kiểu trả về danh sách của bảng tin cũ. Các endpoint quản trị trả 401 cho khách, 403 khi thiếu quyền hoặc sai CSRF, 409 nếu Apply khác đang giữ khóa, 503 khi chưa thể phục vụ, 502 khi model hoặc kết quả bị từ chối. API Python nội bộ có hợp đồng riêng trong README của module.

## Migration và phạm vi thay đổi

- V6 bổ sung danh mục còn thiếu theo slug, các bảng `topic_model_config`, `topic_classification_jobs`, index và trigger. Bài cũ được giữ nguyên cho đến khi admin yêu cầu phân loại lại hoặc văn bản được sửa. Bảng job có SHA-256, trạng thái, lịch retry, model/version và thời điểm của lần phân loại thành công.
- V7 tạo `topic_admins`, mặc định rỗng. Mỗi dòng cấp role ADMIN cho quản trị phân loại.
- Mã ML và test nằm dưới `ML/topic-classification`. Spring bổ sung package `ctu.soulspace.classification`, mở rộng kiểm tra role, thông tin session và truy vấn feed. React bổ sung route quản trị, lựa chọn model và bộ lọc chủ đề. Hai sơ đồ ở trên được lưu cùng tài liệu này.
- Để lấy danh sách file đầy đủ từ Git sau bàn giao, chạy `git diff --name-status master...feature/topic-classification`.

## Kiểm tra với checkpoint của nhóm

Sau khi cài đủ bundle theo README, chọn model trong trang quản trị, giữ phạm vi mặc định rồi Apply. Chạy Predict trên các câu đã có vector xác suất tham chiếu từ lần train. Đối chiếu từng mã nhãn, threshold và các nhãn được chọn. Với BiLSTM cần đối chiếu thêm token ID và đầu ra trước/sau khi xuất ONNX. PhoBERT-large cần threshold và mapping của chính lần train. Chỉ chạy phân loại lại hàng loạt sau khi đã xác nhận bundle tương ứng.

## Kết quả kiểm thử ngày 09/12/2026

| Phạm vi | Kết quả |
|---|---|
| Spring Boot, PostgreSQL thật, session, Flyway và job | Maven 101/101 đạt, 0 bỏ qua. Kiểm tra riêng phân trang theo chủ đề đạt ở cả hai trang. |
| ML Service | 11/11 đạt trên Windows và trong image Docker CPU. Test thành công/thất bại khi đổi model dùng predictor trong test. Spring đã gọi container ML thật với thư mục model trống. |
| React | 24/24 unit test, 1/1 Chromium E2E dùng API fixture, production build đạt. Bundle JS lớn nhất 531 kB trước gzip. |
| Smoke toàn hệ thống | Chromium thật qua Vite, Spring, PostgreSQL riêng và Python. Admin thấy bốn model chưa cài. Đăng bài thành công, job PENDING. Bộ lọc phản ánh nhãn thủ công sau reload và ẩn bài private. |
| Database | Bốn suite SQL đạt trên PostgreSQL 17. Bộ kiểm tra WASM đạt với PGlite 0.3.15 (PostgreSQL 17.5). Enqueue 100.000 bài và ba trường hợp tranh chấp với sửa văn bản, đổi MANUAL, xóa bài đã được kiểm tra trên DB riêng. |
| Regression Python | 9/9 test cấu hình semantic embedding và 40/40 test offline của bộ thu thập dữ liệu đạt. Demo seed đạt 15/16, gồm tạo mới với catalog và nâng cấp từ V5. |

Test demo seed `test_semantic_assignment_keeps_original_40_authors` cũng lỗi trên `master`. Test tách câu lệnh SQL bằng chuỗi cố định và gặp `ValueError: substring not found`. Lint toàn frontend còn bốn lỗi có sẵn trong `button.jsx` và `vite.config.js`. ESLint các file frontend của tính năng đạt. Kiểm tra WASM với PostgreSQL 19 khác kết quả ở SQLSTATE của khóa ngoại RESTRICT. Dự án sử dụng PostgreSQL 17.

**Chạy lại.** Dùng database PostgreSQL 17 dùng riêng cho test, đã provision các role theo `infra/postgres/provision.sql`. Các test backend có ghi fixture. Cấu hình `DB_URL, DB_USER, DB_PASSWORD, FLYWAY_URL, FLYWAY_USER, FLYWAY_PASSWORD` cho database test. Bật `SOULSPACE_BLOG_TEST_DB=true` và cấp `BLOG_TEST_DB_URL, BLOG_TEST_RUNTIME_PASSWORD, BLOG_TEST_MIGRATOR_PASSWORD` của chính database đó. Chạy Flyway, sau đó chạy `semantic-search/scripts/setup-embeddings.sql` bằng owner trên DB test trước suite đăng bài. Đặt `TOPIC_TEST_JDBC_URL` tới **database test riêng thứ hai**, sạch, đã migrate V1–V7, với thông tin đăng nhập runtime trong JDBC URL. Bộ test chuyển model có thay đổi selection của database này. Đặt `TOPIC_TEST_EMPTY_ML_URL` tới instance Python chạy với bốn thư mục model trống. Từ `soulspace/` chạy `.\mvnw.cmd test`. Hướng dẫn test Python nằm trong README của module.

Browser test dùng `frontend/tests/modelManagement.browser.mjs`. Từ `frontend/`, đặt `PLAYWRIGHT_MODULE` trỏ tới package playwright-core đã cài và `CHROMIUM_EXECUTABLE` trỏ tới Chromium, rồi chạy `node --test tests/modelManagement.browser.mjs`. Các unit test cũ khi chạy trực tiếp bằng Node cần preload cung cấp môi trường Vite cho `import.meta.env`.

**Giới hạn xác minh.** Chưa có checkpoint, tokenizer/vocabulary và metadata huấn luyện để đo inference thực tế. Độ chính xác, latency, RAM khi chuyển hai model thật, thứ tự nhãn BiLSTM/PhoBERT-large và threshold PhoBERT-large cần được đối chiếu sau khi cài bundle.

## Danh sách file bàn giao

`A` là file tạo mới, `M` là file chỉnh sửa. Các đường dẫn tính từ root repository.

~~~text
A	ML/topic-classification/.dockerignore
A	ML/topic-classification/.gitignore
A	ML/topic-classification/Dockerfile
A	ML/topic-classification/README.md
A	ML/topic-classification/app/adapters.py
A	ML/topic-classification/app/main.py
A	ML/topic-classification/app/manager.py
A	ML/topic-classification/app/registry.py
A	ML/topic-classification/config/model_registry.json
A	ML/topic-classification/models/bilstm/.gitkeep
A	ML/topic-classification/models/phobert_large/.gitkeep
A	ML/topic-classification/models/visobert/.gitkeep
A	ML/topic-classification/models/xlm_roberta/.gitkeep
A	ML/topic-classification/requirements.txt
A	ML/topic-classification/tests/test_adapters.py
A	ML/topic-classification/tests/test_service.py
M	data/demo-seed/seed.py
M	data/demo-seed/test_integration.py
A	docs/topic-classification.md
M	frontend/src/App.jsx
M	frontend/src/Components/ListPost/ListPost.jsx
M	frontend/src/Components/Navigation/Navigation.jsx
M	frontend/src/config/pageAccess.js
M	frontend/src/config/pageAccess.test.js
A	frontend/src/config/topics.js
M	frontend/src/page/HomePage/HomePage.jsx
A	frontend/src/page/ModelManagement/ModelManagement.jsx
A	frontend/src/page/ModelManagement/ModelManagement.module.css
M	frontend/src/routes/Routes.jsx
A	frontend/tests/modelManagement.browser.mjs
M	infra/postgres/tests/blog_categories.sql
A	soulspace/src/main/java/ctu/soulspace/classification/TopicAdminController.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicClassificationWorker.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicClient.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicJobs.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicModel.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicModels.java
A	soulspace/src/main/java/ctu/soulspace/classification/TopicPrediction.java
M	soulspace/src/main/java/ctu/soulspace/configuration/SecurityConfig.java
M	soulspace/src/main/java/ctu/soulspace/constants/ErrorCode.java
M	soulspace/src/main/java/ctu/soulspace/controller/BlogController.java
M	soulspace/src/main/java/ctu/soulspace/dto/response/LoginUserResponse.java
M	soulspace/src/main/java/ctu/soulspace/repositories/BlogRepository.java
M	soulspace/src/main/java/ctu/soulspace/repositories/UserRepository.java
M	soulspace/src/main/java/ctu/soulspace/service/BlogService.java
M	soulspace/src/main/java/ctu/soulspace/service/UserService.java
A	soulspace/src/main/resources/db/migration/V6__topic_classification.sql
A	soulspace/src/main/resources/db/migration/V7__topic_admins.sql
M	soulspace/src/test/java/ctu/soulspace/blog/BlogApiTests.java
A	soulspace/src/test/java/ctu/soulspace/classification/TopicClientTests.java
A	soulspace/src/test/java/ctu/soulspace/classification/TopicJobsIntegrationTests.java
A	soulspace/src/test/java/ctu/soulspace/classification/TopicModelIntegrationTests.java
~~~
