# Rà soát hồ sơ bảo trì

## Kiểm chứng bổ sung

Đợt kiểm chứng này là căn cứ của bản bàn giao `132d353`. [Hồ sơ bàn giao](BAN_GIAO.md).

- Lỗi tạo bài được tái hiện trên database sạch có đủ migration V1–V5. Script schema bổ sung thuộc cấu hình cục bộ sẵn có của dự án. Cả 20 tên ca bị lỗi ở đợt đầu xuất hiện lại trong đối chứng thiếu bước thiết lập. Tất cả đạt khi dùng schema đầy đủ trên cùng commit gốc. [Đối chứng môi trường](Kiem-chung-bo-sung/README.md#đối-chứng-môi-trường).
- Cherry-pick theo thứ tự HT01, HT02 rồi HT03. Các thay đổi chung ở controller, repository và service tự hợp nhất. `git diff --check` sạch. Commit tích hợp chứa 10 đường dẫn mã nguồn của ba yêu cầu. [Hồ sơ Git](Kiem-chung-bo-sung/Git-tich-hop.txt).
- Rà đủ 14 ảnh gốc ở kích thước 1440 × 960. HT01 có ảnh lọc đúng một bài và trạng thái rỗng. HT02 có ảnh từng đợt, ảnh thông báo lỗi và nút thử lại. Số lượng ngoài khung nhìn của ảnh lấy từ đếm thẻ và API. HT03 có ảnh trước thao tác, sau thao tác, sau tải lại và khi lỗi mạng. Tổng 44 tệp minh chứng đợt đầu có SHA-256 giữ nguyên. [Danh sách mã băm](Kiem-chung-bo-sung/SHA256-minh-chung-ban-dau.json).
- Ba patch gốc khớp các commit tương ứng và qua kiểm tra áp dụng trên `959cecc`. Liên kết tương đối trỏ đến đúng tệp. Kết quả HTTP và chú thích được đối chiếu theo từng ca. [Kiểm tra patch](Kiem-chung-bo-sung/Kiem-tra-patch.txt) · [Bảng đối chiếu](Bang-doi-chieu.md).

## Phạm vi còn lại

Phép đo hiệu năng dùng loopback trên một máy và bộ dữ liệu 23 bài công khai. Chưa đo tải đồng thời hoặc thời gian vẽ giao diện. Cloudinary thật, xác thực trực tiếp qua Google, tìm kiếm ngữ nghĩa và chạy mô hình nằm ngoài lượt kiểm chứng này. [Số đo HT02](Kiem-chung-bo-sung/Hieu-nang-HT02.md).

Hai điểm cấu hình cần theo dõi riêng. Hướng dẫn PostgreSQL trỏ đến `semantic-search/docs/run-local-embedding.md`, một đường dẫn không có trong commit gốc. Script `infra/postgres/tests/run-blog-api.ps1` hiện provision role rồi chạy Maven trên image PostgreSQL thường, thiếu bước thiết lập schema bổ sung. Lượt đối chứng dùng hướng dẫn triển khai pgvector và file SQL đã có. Mã nguồn hai thành phần trên giữ nguyên.

Vite cảnh báo có chunk trên 500 kB sau khi thu gọn mã trên cả năm phiên bản. Các bản build vẫn thành công. [Log build tích hợp](Kiem-chung-bo-sung/Tich-hop/Trich-log.txt).

## Ghi nhận đợt đầu

Các nhận xét dưới đây mô tả lượt kiểm thử ban đầu, trước khi thiết lập lại môi trường và tích hợp nhánh.

### Tình trạng nghiệm thu

| Hạng mục | Kết quả kiểm chứng |
| --- | --- |
| Trình tự bảo trì | Thu ảnh, API và kết quả khảo sát trên bản gốc trước khi sửa mã nguồn. Mỗi yêu cầu có báo cáo, phân tích, hai bộ minh chứng và một patch. |
| Tìm lọc HT01 | Đạt các ca giao diện, xác thực quyền, kiểu tham số và chuỗi tìm kiếm. Hồ sơ công khai B chỉ có bài công khai. |
| Phân trang HT02 | Đạt các ca 23, 20 và 0 bài, bài cùng thời điểm, tải lặp và lỗi đường truyền. API mảng cũ vẫn chạy và hồ sơ B hiển thị đúng. |
| Thông báo HT03 | Đạt thao tác hàng loạt, đọc lại hai trang, lưu qua tải lại, bảo toàn người nhận khác và mốc cũ. Hai yêu cầu đồng thời trả số cập nhật 0 và 23. |
| Hồi quy qua ứng dụng | Đăng nhập, xem hồ sơ, thích, bình luận và đăng lại đạt ở các lượt chạy. Ca tạo bài trả HTTP 500 ở cả bản gốc và ba nhánh. |
| Bộ kiểm thử frontend | 21/21 ca đạt trên bản gốc và từng nhánh. Vite build thành công ở cả bốn phiên bản. |
| Bộ kiểm thử Java trong phạm vi | Cùng 66 ca chạy trên bản gốc và từng nhánh. Mỗi lượt có 46 đạt, 20 không đạt và không có ca bỏ qua. |
| Git và minh chứng | Ba commit độc lập từ `959cecc`. Mỗi patch được kiểm tra đảo ngược trên đúng commit. Ảnh do Chromium chụp trong khi ứng dụng chạy. Nội dung hồ sơ dùng dữ liệu demo. |

### Giới hạn của kết quả

- PostgreSQL ghi nhận thiếu bảng `public.blog_embedding_jobs` khi API tạo bài trả 500. Đây là lỗi quan sát được từ bản gốc. Trong bộ Java, 14 ca thuộc `BlogApiTests` và 6 ca thuộc `ProfileApiTests` không đạt ở mỗi phiên bản. Các ca tương tác qua HTTP dùng bài demo nạp sẵn để kiểm tra luồng thích, bình luận và đăng lại. Xem từng dòng SQL lỗi trong trích log của báo cáo.
- Đo số bài theo từng lượt và lưu kích thước phản hồi. Tốc độ phân trang chưa được đo. Các nhánh được thử riêng, chưa có lượt kiểm chứng một bản kết hợp.
- Kết quả phản ánh môi trường cục bộ. Biên bản chấp nhận của nhóm và nghiệm thu trên môi trường triển khai vẫn ở trạng thái chưa thực hiện.

Báo cáo đã được biên tập theo hướng diễn đạt trực tiếp và giữ nguyên số liệu. [Hướng dẫn Humanizer](https://github.com/blader/humanizer/blob/main/SKILL.md).

Xem [bảng đối chiếu](Bang-doi-chieu.md) và [tổng hợp hồ sơ](Summary.md).
