# Bàn giao tích hợp Admin và phân loại chủ đề

## Kiến trúc

```mermaid
flowchart LR
    User[Frontend người dùng · 5173] --> Spring[Spring Boot · 8080]
    Admin[Frontend Admin · 5174] --> Spring
    Spring --> DB[(PostgreSQL · 5432)]
    Spring --> ML[Python Topic Classification · 8011]
    Spring --> Search[Luồng Semantic Search hiện có]
```

Hai frontend dùng cùng tài khoản SoulSpace, session `SOULSPACESESSION` và CSRF từ Spring Boot. Quyền `ADMIN` lấy từ `topic_admins` ở mỗi yêu cầu `/api/v1/admin/**`. Cùng hostname cho phép trình duyệt dùng chung session giữa hai frontend. Xem các bước chạy PowerShell và cấp quyền trong [README](../README.md).

## Tích hợp nhánh

- Nền `origin/master` tại `f59da52`. Giữ API, cấu hình mô hình, hàng đợi, worker và luồng Semantic Search hiện có.
- Lấy `frontend-admin` từ bản đã có trong workspace, đối chiếu với `origin/CT244H/final-maintenance-integration` tại `dff1262`. Giữ font K2D, màu và bố cục sidebar, topbar, card, bảng và hộp thoại. Thay dữ liệu mô phỏng và cấu hình Figma Make bằng API và cấu hình Vite chạy được độc lập.
- `ListPost.jsx` ở `dff1262` còn marker xung đột và giả định API luôn trả mảng. Bản tích hợp giữ xử lý mảng lẫn trang `{items,nextCursor}`, kiểm tra dữ liệu sai, nút thử lại, chống kết quả cũ khi đổi truy vấn, phân trang và lọc chủ đề từ master. `PostDetailPage` trên master đã có phân biệt 404 với lỗi tải và nút thử lại. `PostPage` đã nối các lần chọn ảnh và gọi validator dùng chung, nên tiếp tục dùng validator đó.
- Menu avatar của ADMIN mở `/#/dashboard` trên frontend-admin. Đường dẫn quản lý cũ vẫn chuyển sang `/#/models`. Dùng **Về SoulSpace** trong Admin để quay lại bảng tin.

## API và dữ liệu

Giữ các API dưới tiền tố `/api/v1/admin/topic-classification`.

| Phương thức | Đường dẫn | Chức năng |
| --- | --- | --- |
| GET | `/models`, `/models/active` | Danh mục và mô hình đang phục vụ |
| POST | `/models/activate`, `/predict` | Kích hoạt và thử văn bản, dùng hợp đồng hiện có |
| GET, POST | `/jobs`, `/jobs/reclassify` | Trạng thái, thử lại và đưa vào hàng đợi. `ONE` kiểm tra bài công khai như màn hình chi tiết |

API bổ sung dưới `/api/v1/admin`.

| Phương thức | Đường dẫn | Chức năng |
| --- | --- | --- |
| GET | `/dashboard?days=7` | Tổng hiện tại, số phát sinh, chuỗi theo ngày và phân bố chủ đề. Múi giờ Việt Nam |
| GET | `/topics` | Chủ đề từ `categories` và nhóm `unclassified` trong kết quả hiển thị |
| GET | `/posts` | Lọc theo `topic`, `q`, `status`, `sort`, `page`, `size` |
| GET | `/posts/{id}` | Bài, ảnh và bình luận theo quan hệ cha/con |
| PUT | `/posts/{id}/topics` | Gán thủ công danh sách `categoryIds`, chuyển bài sang `MANUAL` |
| GET | `/activity?page=0` | Nhật ký thao tác, người thực hiện, đối tượng, thời điểm và kết quả |
| GET | `/notifications` | Sự kiện kích hoạt, lỗi thử phân loại do dịch vụ không khả dụng và tác vụ thất bại trên bài công khai |

Dashboard đếm bài duy nhất từ dòng bài viết. Một bài đa nhãn xuất hiện trong từng chủ đề tương ứng. Bài chưa có nhãn hiệu lực thuộc nhóm “Chưa phân loại”, kể cả khi mô hình đã xử lý và mọi xác suất đều dưới ngưỡng. Biểu đồ tác vụ dùng **trạng thái hiện tại của các bài công khai đăng trong khoảng đã chọn**. Tab Quản lý mô hình hiển thị số tác vụ toàn hệ thống. Bulk job tiếp tục dùng quy tắc AUTO hiện có, kể cả với bài riêng tư, và chỉ trả số lượng. Màn hình nội dung, và thao tác theo ID, chỉ mở bài công khai. Bình luận đã xóa chỉ hiện phần giữ chỗ cần thiết cho cây trả lời.

`V8__admin_activity.sql` thêm bảng nhật ký và `failed_at` cho tác vụ. Thời điểm thất bại trước V8 hiện trống khi không có dữ liệu. V6 và V7 dùng nguyên bản. Quyền ghi nhật ký của runtime giới hạn ở thêm dòng. Nhật ký không lưu văn bản thử, mật khẩu hay checkpoint. Khi lưu nhật ký lỗi sau thao tác, backend giữ kết quả gốc và ghi `admin_audit_write_failed` vào log vận hành.

## Phạm vi kiểm duyệt

Trung tâm kiểm duyệt hiện chưa có API báo cáo, cảnh báo, ẩn nội dung hay ghi nhận phán quyết quản trị. Giao diện báo chưa khả dụng. Hệ thống dùng chức năng chỉnh sửa/xóa bài và bình luận hiện có theo quyền chủ sở hữu. Admin quản lý chủ đề, xem hội thoại công khai và xếp hàng phân loại. Thông báo tải khi mở hoặc bấm làm mới. Chưa có định danh batch để phát sự kiện hoàn tất chính xác.

## Bổ sung mô hình đã huấn luyện

Đặt bundle đúng thư mục `ML/topic-classification/models/{bilstm,phobert_large,visobert,xlm_roberta}`. BiLSTM cần `model.onnx`, `tokenizer.json` và `manifest.json`. Ba mô hình Transformer cần `manifest.json`, cấu hình và tokenizer xuất từ checkpoint huấn luyện tương ứng, Safetensors đơn hoặc đủ shard và index. Xem [hợp đồng artifact, thứ tự 15 nhãn và chỉ dẫn xuất](../ML/topic-classification/README.md#cài-artifact).

Nếu chỉ có `.pt`, cần đúng lớp và mã từ lúc train để nạp trọng số, xác nhận preprocessing, vocabulary/tokenizer, thứ tự nhãn và ngưỡng, sau đó xuất bằng runtime phù hợp. Đối chiếu cả 15 xác suất với mẫu dự đoán gốc. Thư mục hiện chỉ có `.gitkeep`, danh sách mô hình trả `NOT_INSTALLED`. Trọng số để ngoài Git.

## Kiểm thử bàn giao

- Spring Boot đạt 97 ca ứng dụng và 10 ca Topic Classification. Chạy ca job/model trên PostgreSQL riêng đã migrate, với hàng đợi trống. Các bài kiểm tra gồm phân quyền, CSRF, lọc chủ đề, bình luận cha/con, MANUAL, riêng tư, thao tác bài viết và Semantic Search với embedding mock.
- Frontend người dùng đạt 24 ca, frontend-admin đạt 3 ca và kiểm tra TypeScript. Cả hai production build đạt. Bản nguồn nhánh bảo trì lỗi build frontend người dùng tại marker `<<<<<<< HEAD` trong `ListPost.jsx`; frontend-admin nguồn build được. Baseline backend của nhánh bảo trì đạt 89 ca. Master đạt 93 ca ứng dụng và 10 ca Topic Classification. Baseline JS master và bảo trì lần lượt đạt 24 và 23 ca.
- Python Topic Classification đạt 11 ca. Headless Chromium xác minh Admin ở 1280, 1440 và 1920 px với backend và PostgreSQL riêng, cùng ML Service thật chưa có artifact. Luồng qua link cũ, đăng nhập/đăng xuất và viết/sửa/xóa bài khi backend cấu hình ML không khả dụng đã chạy. Chromium với API mock kiểm tra Apply thành công và thất bại, Predict 15 nhãn, cùng C01, C02 và C03 trên frontend người dùng. Inference bằng checkpoint huấn luyện và truy vấn embedding qua dịch vụ bên ngoài chưa được xác minh.
