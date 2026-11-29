# Kết quả kiểm chứng bổ sung

## Đối chứng môi trường

Bản `959cecc` gọi `EmbeddingJobRepository.enqueue` trong giao dịch tạo bài. Trước bước bổ sung schema, PostgreSQL đã áp dụng đủ năm migration Flyway và báo `public.blog_embedding_jobs` không tồn tại khi nhận POST. API trả 500. Truy vấn sau lỗi tìm thấy 0 bài khớp nội dung thử.

Trên cùng database và tiến trình backend, áp dụng nguyên file `semantic-search/scripts/setup-embeddings.sql` từ commit gốc. Lịch sử Flyway vẫn có cùng năm phiên bản. Role runtime có quyền ghi job, còn quyền tạo đối tượng schema thuộc migrator. POST sau đó trả 200, database ghi một bài mới với job `PENDING`. Xóa bài qua API trả 200 và xóa luôn job theo khóa ngoại. [Schema và log](Moi-truong/Flyway-va-schema.txt) · [Hai phản hồi](Moi-truong/API-doi-chung.json).

Cả 20 tên ca bị lỗi ở đợt đầu xuất hiện lại trong đối chứng thiếu bước thiết lập. Tất cả đạt khi dùng schema đầy đủ trên cùng commit gốc. Đối chứng Java có 76 ca, 20 thất bại và 0 lỗi thực thi. Bộ 76 ca gồm 66 ca của đợt trước và 10 ca GoogleServiceTests. Tìm kiếm ngữ nghĩa và worker embedding nằm ngoài phạm vi. Worker được tắt khi chạy ứng dụng demo. [Mẫu database Java](Moi-truong/Template-Java.txt) · [Danh sách ca lỗi ở đối chứng](Moi-truong/Java-thieu-bootstrap.json).

## Kết quả từng phiên bản

| Phiên bản | Commit | Giao diện và API | Java đạt | Java không đạt hoặc bỏ qua | Node đạt | Vite build | Minh chứng |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Bản gốc | `959cecc` | 11 chưa hỗ trợ, 8 đạt | 76/76 | 0 lỗi, 0 ngoại lệ, 0 bỏ qua | 21/21 | Đạt | [Chi tiết](Goc/Ket-qua-chay.json) · [Log](Goc/Trich-log.txt) |
| HT01 | `d5a447d` | 6 đạt | 76/76 | 0 lỗi, 0 ngoại lệ, 0 bỏ qua | 21/21 | Đạt | [Chi tiết](HT01/Ket-qua-chay.json) · [Log](HT01/Trich-log.txt) |
| HT02 | `64a49d1` | 7 đạt | 76/76 | 0 lỗi, 0 ngoại lệ, 0 bỏ qua | 21/21 | Đạt | [Chi tiết](HT02/Ket-qua-chay.json) · [Log](HT02/Trich-log.txt) |
| HT03 | `9e9e90d` | 6 đạt | 76/76 | 0 lỗi, 0 ngoại lệ, 0 bỏ qua | 21/21 | Đạt | [Chi tiết](HT03/Ket-qua-chay.json) · [Log](HT03/Trich-log.txt) |
| Tích hợp | `132d353` | 19 đạt | 76/76 | 0 lỗi, 0 ngoại lệ, 0 bỏ qua | 21/21 | Đạt | [Chi tiết](Tich-hop/Ket-qua-chay.json) · [Log](Tich-hop/Trich-log.txt) |

Ảnh, API và kết quả chức năng được phân theo yêu cầu trong từng phiên bản. Đợt bổ sung có 26 ảnh, tách khỏi 14 ảnh của đợt đầu.

- HT01 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT01/After/Tests/Ket-qua.json) · [API](Tich-hop/HT01/After/Logs/API.json) · [Ảnh lọc bài riêng tư](Tich-hop/HT01/After/Images/02-tim-loc-rieng-tu.png).
- HT02 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT02/After/Tests/Ket-qua.json) · [API](Tich-hop/HT02/After/Logs/API.json) · [Ảnh lượt đầu](Tich-hop/HT02/After/Images/01-dot-dau.png).
- HT03 trên bản tích hợp. [Ca kiểm thử](Tich-hop/HT03/After/Tests/Ket-qua.json) · [API](Tich-hop/HT03/After/Logs/API.json) · [Ảnh sau khi tải lại](Tich-hop/HT03/After/Images/03-sau-tai-lai.png).
- Ca liên thông và nhánh tích hợp. [Kết quả](Tich-hop/Lien-thong/Ket-qua.json) · [API](Tich-hop/Lien-thong/API.json) · [Ảnh giao diện](Tich-hop/Lien-thong/01-lien-thong.png) · [Lịch sử cherry-pick](Git-tich-hop.txt).
- [Phép đo HT02](Hieu-nang-HT02.md) · [Kiểm tra ba patch trên commit gốc](Kiem-tra-patch.txt) · [Mã băm minh chứng ban đầu](SHA256-minh-chung-ban-dau.json).
- [Danh mục ảnh, chú thích và kết quả theo từng yêu cầu](Danh-muc-minh-chung.md).

[Bảng đối chiếu theo ca](../Bang-doi-chieu.md) · [Kịch bản demo](../Demo.md).
