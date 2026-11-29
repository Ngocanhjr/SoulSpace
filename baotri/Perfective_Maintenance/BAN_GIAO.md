# Bàn giao Loại 3 – Bảo trì hoàn thiện SoulSpace

Ngày bàn giao 27/11/2026. Nhánh `codex/perfective-integration` tại commit `132d353c1e40b52f6b355d1103dd35075b12b53b`, tích hợp ba yêu cầu từ bản gốc `959cecc`. Kết quả chính thức lấy từ đợt kiểm chứng bổ sung trên môi trường demo cục bộ. [Kết quả theo phiên bản](Kiem-chung-bo-sung/README.md).

Đã push nhánh tích hợp và đọc lại ref trên GitHub. SHA khớp đầy đủ với local. Ba commit chỉ sửa 10 tệp mã nguồn của HT01–HT03. Ref `master` trên GitHub vẫn trỏ đến `959cecc`. [Nhánh GitHub](https://github.com/Ngocanhjr/SoulSpace/tree/codex/perfective-integration) · [Commit bàn giao](https://github.com/Ngocanhjr/SoulSpace/commit/132d353c1e40b52f6b355d1103dd35075b12b53b) · [Danh sách tệp trong Git diff](Kiem-chung-bo-sung/Git-tich-hop.txt).

## Yêu cầu và kết quả

| Mã | Trước bảo trì | Giải pháp | Kết quả trên bản bàn giao |
| --- | --- | --- | --- |
| HT01 | My Space hiển thị cả 23 bài của A. API bỏ qua từ khóa và bộ lọc quyền xem. | Lọc theo nội dung và quyền xem ở máy chủ, sau khi xác minh người gọi là chủ hồ sơ. | Tìm Aurora với quyền “Only me” trả đúng một bài riêng tư. Xóa bộ lọc khôi phục 23 bài. Truy vấn danh sách riêng của người khác trả 403. [Báo cáo HT01](HT01/Report.md). |
| HT02 | Home tải 23 bài công khai ngay ở lượt đầu. | Tải 10 bài mỗi lượt bằng cursor theo thời điểm tạo và UUID. Lần gọi API không có tham số phân trang vẫn trả mảng. | Tải theo các đợt 10/10/3, đủ 23 UUID duy nhất. Khi lần tải thêm lỗi, các bài đã tải vẫn hiển thị và có thể thử lại. [Báo cáo HT02](HT02/Report.md). |
| HT03 | Người dùng đánh dấu từng thông báo. Một thao tác giảm bộ đếm từ 23 xuống 22. | Đánh dấu hàng loạt các thông báo khả kiến của tài khoản hiện tại, kể cả các mục ở trang chưa tải. | Một yêu cầu đánh dấu 23 mục. Tải lại vẫn giữ trạng thái đã đọc. B vẫn có một mục chưa đọc và gọi lại trả 0 mục cập nhật. [Báo cáo HT03](HT03/Report.md). |

Phép đo HT02 ghi 60 yêu cầu cho mỗi phiên bản. Lượt tải đầu giảm từ 23 xuống 10 bài, từ 10.580 xuống 4.715 byte (55,4%). Trung vị giảm từ 41,42 xuống 33,84 ms và P95 từ 63,64 xuống 43,95 ms trên bản tích hợp. [Phương pháp và số đo thô](Kiem-chung-bo-sung/Hieu-nang-HT02.md).

## Kết quả kiểm thử chính thức

- Bản tích hợp đạt 19/19 ca giao diện và API gồm HT01 6/6, HT02 7/7 và HT03 6/6. Ca liên thông IT-01 đạt ở lượt chạy lại sau khi kịch bản chờ nút đánh dấu khả dụng. [Bảng đối chiếu](Bang-doi-chieu.md) · [IT-01 lượt đạt](Kiem-chung-bo-sung/Tich-hop/Lien-thong/Ket-qua.json) · [IT-01 lượt đầu](Kiem-chung-bo-sung/Tich-hop/Lien-thong-luot-1/Ket-qua.json).
- Bản gốc, ba nhánh riêng và bản tích hợp đều đạt 76/76 ca Java trong phạm vi, 21/21 ca frontend và build Vite thành công. Bản gốc có 8 ca giao diện và API đạt, 11 ca liên quan chức năng chưa được hỗ trợ. [Kết quả theo phiên bản](Kiem-chung-bo-sung/README.md#kết-quả-từng-phiên-bản).
- Đợt đầu ghi HTTP 500 khi tạo bài và 20 ca Java không đạt. Đối chứng trên cùng commit gốc xác nhận database demo thiếu bước thiết lập bảng `public.blog_embedding_jobs`. Sau khi chạy SQL có sẵn của dự án, tạo và xóa bài đều trả HTTP 200, cả 20 ca Java đạt. [Đối chứng HTTP](Kiem-chung-bo-sung/Moi-truong/API-doi-chung.json) · [Schema và log SQL](Kiem-chung-bo-sung/Moi-truong/Flyway-va-schema.txt).

## Minh chứng chọn lọc để đưa vào báo cáo

| Nội dung | Ảnh nên dùng | API hoặc kiểm thử đi kèm |
| --- | --- | --- |
| HT01 · Lọc bài riêng tư | [Trước](Kiem-chung-bo-sung/Goc/HT01/Before/Images/01-bai-ca-nhan.png) · [Sau khi lọc](Kiem-chung-bo-sung/Tich-hop/HT01/After/Images/02-tim-loc-rieng-tu.png) | [API](Kiem-chung-bo-sung/Tich-hop/HT01/After/Logs/API.json) · [HT01-01, HT01-02](Kiem-chung-bo-sung/Tich-hop/HT01/After/Tests/Ket-qua.json) |
| HT02 · Tải thêm | [Trang đầu](Kiem-chung-bo-sung/Tich-hop/HT02/After/Images/01-dot-dau.png) · [Hết bài](Kiem-chung-bo-sung/Tich-hop/HT02/After/Images/03-dot-cuoi.png) | [API ba lượt](Kiem-chung-bo-sung/Tich-hop/HT02/After/Logs/API.json) · [HT02-01, HT02-02](Kiem-chung-bo-sung/Tich-hop/HT02/After/Tests/Ket-qua.json) |
| HT03 · Đánh dấu hàng loạt | [Trước thao tác](Kiem-chung-bo-sung/Tich-hop/HT03/After/Images/01-truoc-thao-tac.png) · [Sau khi tải lại](Kiem-chung-bo-sung/Tich-hop/HT03/After/Images/03-sau-tai-lai.png) | [API cập nhật](Kiem-chung-bo-sung/Tich-hop/HT03/After/Logs/API.json) · [HT03-01, HT03-02](Kiem-chung-bo-sung/Tich-hop/HT03/After/Tests/Ket-qua.json) |
| Liên thông ba yêu cầu | [Lọc bài và xem thông báo trong cùng phiên](Kiem-chung-bo-sung/Tich-hop/Lien-thong/01-lien-thong.png) | [API IT-01](Kiem-chung-bo-sung/Tich-hop/Lien-thong/API.json) · [Kết quả IT-01](Kiem-chung-bo-sung/Tich-hop/Lien-thong/Ket-qua.json) |

Khi trình bày HT02, dùng API hoặc số đếm thẻ để minh họa số bài nằm ngoài khung ảnh. Dùng [trích log của bản tích hợp](Kiem-chung-bo-sung/Tich-hop/Trich-log.txt) và [kết quả máy đọc được](Kiem-chung-bo-sung/Tich-hop/Ket-qua-chay.json) cho phần kiểm thử. Hồ sơ có 26 ảnh bổ sung. 44 tệp minh chứng đợt đầu, trong đó có 14 ảnh, khớp SHA-256 đã lưu. [Danh mục đầy đủ](Kiem-chung-bo-sung/Danh-muc-minh-chung.md) · [Mã băm minh chứng lịch sử](Kiem-chung-bo-sung/SHA256-minh-chung-ban-dau.json) · [Kịch bản demo](Demo.md).

## Giới hạn còn lại

- Chưa nghiệm thu trên môi trường triển khai. Số đo HT02 phản ánh API trên máy demo với 23 bài công khai. Chưa đo thời gian hiển thị trang hoặc tải đồng thời.
- Script kiểm thử gốc vẫn thiếu bước thiết lập schema bổ sung. Vite vẫn cảnh báo có chunk trên 500 kB sau khi thu gọn mã. [Chi tiết rà soát](Ra-soat.md).
