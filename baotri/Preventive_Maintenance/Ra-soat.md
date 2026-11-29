# Biên bản rà soát hồ sơ PR01 và PR02

**Phạm vi.** Kiểm toán ngày 26/11/2026. Đối chiếu hai báo cáo với JSON quan sát, từng bảng ca, ảnh, nhật ký máy chủ, nhật ký hồi quy, kịch bản và hai bản thay đổi Git. Mốc trước là `959cecc`, mốc sau là `ed2f69c`. Commit trung gian `b799613` tách riêng PR01. Kết quả “sau” của cả hai báo cáo đều được thu trên bản tích hợp hai thay đổi. [Kết quả đối chiếu](../workspace/audit-20261126/verified.json)

## Phát hiện và xử lý

| Nội dung rà soát | Kết luận | Xử lý |
|---|---|---|
| 14 dòng PR01 và 19 dòng PR02 mỗi lượt | Khớp toàn bộ 66 dòng theo mã, mô tả, giá trị mong đợi, thực tế và trạng thái. | Giữ kết quả gốc. Tách 13 quan sát nghiệp vụ và 1 xác nhận dọn dữ liệu của PR01. |
| Hai kết quả từ cùng một thao tác | PR01-02 và PR01-03 lần lượt đọc HTTP và số URL ảnh của cùng lần bấm đăng. PR01-06 kết hợp đợi nội dung trên trang và đọc lại qua API. | Ghi rõ kênh, đầu vào và đơn vị đếm. |
| Hình ảnh | 14 ảnh chụp ứng dụng/API trực tiếp. 8 ảnh kết xuất từ mã hoặc bảng và 4 ảnh chụp nội dung tệp log đã lưu. Ảnh hộp sửa chụp trước thao tác lưu. | Kiểm tra trực quan cả 26 ảnh. Bổ sung nhãn trước/sau, loại ảnh, giải thích và liên kết gốc. |
| Mã nguồn | Hai patch khớp từng byte với chênh lệch của các commit tương ứng. Các đoạn mã lưu trong bốn tệp source.txt khớp số dòng tại hai mốc. | Ghi định nghĩa phép đếm. Tách kiểm tra cấu trúc khỏi kết quả kiểm thử hành vi. |
| Hồi quy gốc | Mỗi lượt có 10 ca Java và 4 ca frontend. Hai PR lưu bản sao giống nhau. Các dòng tổng kết Java khớp log Maven gốc. Tệp trích giữ đầu ra 4 ca frontend. | Tính một lần trên mỗi lượt. Tách riêng 2 ca đơn vị PR01 và 1 ca đơn vị PR02 được thêm sau bảo trì. |
| Quyền bình luận | Ma trận PR02 có ba yêu cầu đọc danh sách bình luận. Chưa có ca ghi bình luận trong 19 dòng gốc. | Chạy riêng 3 phương thức hồi quy sẵn có trên bản sau, bổ sung nguồn cho thao tác thêm, trả lời, sửa và xóa mềm. |
| Giới hạn ảnh | Ca API dùng 11 PNG và một tệp có kích thước 10 MiB + 1 byte. Ca đúng giới hạn số lượng/dung lượng dùng đối tượng tệp ở test đơn vị frontend. | Gắn mức bằng chứng cho từng phía của ngưỡng. |
| Nộp Final | Hai báo cáo bao phủ phần dự phòng của nhóm. | Thêm bảng tổng hợp năm cột và đối chiếu mục báo cáo với từng tài liệu học phần. |

[Danh sách lập trước biên tập](../workspace/audit-20261126/Phat-hien-ban-dau.md) · [Bảng truy vết bằng chứng](Bang-doi-chieu.md) · [Dấu kiểm 58 tệp gốc](../workspace/audit-20261126/original-sha256.json)

## Điều kiện tái lập

| Yếu tố | Kết quả đối chiếu |
|---|---|
| Phiên bản và trình duyệt | Hai mốc có bản ghi môi trường riêng, cùng hàm băm SHA-256 của kịch bản thực thi. Chrome 158.0.8127.38, Node 24.15.0 và Java 25.0.2 trùng nhau. Kịch bản khởi chạy Chrome headless, khung nhìn 1360 × 860. |
| Frontend và backend | Vite 7.2.6 tại cổng 5173, gửi API qua proxy sang Spring Boot tại cổng 8080. Kịch bản API gọi thẳng backend. Trạng thái ghi nhận ở mỗi lượt là HTTP 200 từ frontend và UP từ backend. Cấu hình Vite, khóa phiên bản phụ thuộc, cấu hình Spring và migration được so sánh qua Git. |
| Cơ sở dữ liệu | Cả hai lượt trực tiếp dùng PostgreSQL 17.12 trên cùng cơ sở dữ liệu thử. Log trước ghi áp dụng V1–V5, log sau ghi xác nhận năm migration và lược đồ ở V5. Hai lượt hồi quy Java dùng hai CSDL riêng, sao chép cấu trúc và lịch sử migration của CSDL thử. Kiểm tra chỉ đọc khi kiểm toán cho thấy cả ba CSDL có năm checksum trùng nhau. |
| Dữ liệu và vai trò | Mỗi lượt tạo hai tài khoản, một phiên khách và một bài mới cho kịch bản chính. ID bài trong yêu cầu PR02 khớp sự kiện tạo, cập nhật và xóa ở log máy chủ. Hai lượt dùng cùng đường dẫn ảnh thử; có ảnh xem trước và ảnh đã lưu ở cả hai lượt. PR01-14 kiểm tra danh sách bài riêng của tài khoản tác giả. |
| Phụ thuộc ngoài năm migration | Theo hồ sơ chuẩn bị ban đầu, giao dịch tạo bài còn ghi một bản ghi vào bảng hàng đợi. CSDL thử được bổ sung bảng từ định nghĩa của dự án. Khi kiểm toán, metadata của cả ba CSDL thử đều có bảng và cùng bảy cột. Phần ghi hàng đợi vẫn chạy dù tác vụ nền bị tắt. Khi dựng mới chỉ từ V1–V5, cần cài bảng phụ thuộc và quyền ghi cho tài khoản ứng dụng trước khi so sánh luồng tạo bài. |
| Tác vụ nền và lưu ảnh | Script chạy backend đặt tác vụ xử lý hàng đợi ở trạng thái tắt. Trường worker trong bản ghi môi trường là giá trị khai báo của script, chưa có phép đo độc lập trạng thái tiến trình nền. Luồng trình duyệt cần dịch vụ lưu/trả ảnh hoạt động. Các ca tích hợp ảnh trong bộ Java dùng dịch vụ ảnh giả lập. |
| Đợt bổ sung | Chạy ba phương thức được chọn trong BlogApiTests từ bản xuất Git của phiên bản sau bảo trì. Dùng Spring MockMvc và một CSDL kiểm toán mới trong Docker. Bản ghi liệt kê tên phương thức, thời điểm, phiên bản và tổng số đạt. |

[Môi trường trước](PR01/Before/Logs/environment.json) · [Môi trường sau](PR01/After/Logs/environment.json) · [Log Flyway trước](../workspace/logs/be-20261126-232129.log) · [Log Flyway sau](../workspace/logs/be-20261126-233123.log) · [Cấu hình khởi chạy](../workspace/scripts/run-jar.ps1) · [Kịch bản gốc](../workspace/scripts/live.cjs) · [Kiểm tra lược đồ và mã nguồn](../workspace/audit-20261126/technical.json)

## Giới hạn còn lại

1. **Ngưỡng nhập liệu.** Lượt trực tiếp dùng PNG và chuỗi emoji. Chưa có lượt trực tiếp với bộ đúng 10 ảnh hoặc một ảnh JPEG thực kích thước đúng 10 MiB. Ký tự NUL được đối chiếu trong mã backend. Ca HTTP 413 dùng tệp đệm vượt ngưỡng, chưa xác định riêng bộ giới hạn multipart hay bộ đọc ảnh phát sinh lỗi.
2. **Phạm vi phân quyền.** Ma trận 19 yêu cầu có 8 phản hồi 200, 2 phản hồi 401, 2 phản hồi 403 và 7 phản hồi 404 trong mỗi lượt. Bộ bổ sung có ba ca tích hợp trên bản sau. Phạm vi còn bỏ ngỏ gồm tranh chấp đồng thời và mọi tổ hợp vai trò khi đổi quyền bài trong lúc một người đang sửa bình luận.
3. **Nguồn gốc môi trường.** Có Git, kịch bản, ảnh, mã bài và mốc giờ phía máy chủ cho hai lượt. Thiếu dấu kiểm tệp JAR của cả hai lần, bản chụp lược đồ ngay trước khi bổ sung bảng phụ thuộc và phép đo độc lập trạng thái worker. Kiểm tra metadata hiện tại bổ trợ cho nhật ký lịch sử. Bộ thiết lập cũ có ghi về thư mục Before/After nên khi tái lập phải chọn nơi xuất mới để bảo toàn hồ sơ.
4. **Ý nghĩa số liệu.** Kết quả xác nhận số định nghĩa trùng giảm và hành vi đã quan sát được duy trì. Chưa đo hiệu năng, thời gian bảo trì, số lỗi phát sinh dài hạn hoặc chất lượng toàn bộ hệ thống.
