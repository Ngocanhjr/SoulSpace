# Hồ sơ bảo trì dự phòng SoulSpace

Các ca kiểm thử đã đạt ngay ở phiên bản trước bảo trì. Vấn đề nằm ở cách tổ chức mã nguồn. Khi cùng một quy tắc được viết ở nhiều nơi, người bảo trì có thể cập nhật chức năng tạo bài nhưng bỏ sót chức năng sửa, hoặc thay đổi quyền đọc chi tiết nhưng bỏ sót đường đọc bình luận. PR01 và PR02 giảm số nơi phải sửa cho cùng một quyết định.

| Mã | Mục tiêu | Thay đổi chính | Kết quả kiểm thử | Kết luận |
|---|---|---|---|---|
| [PR01](PR01/Report.md) | Thống nhất kiểm tra văn bản và ảnh khi tạo, sửa bài | Hai biểu mẫu gọi chung hàm kiểm văn bản và ảnh. Backend gom bước chuẩn hóa văn bản và kiểm số lượng ảnh. | Mỗi lượt trước/sau có 13/13 quan sát nghiệp vụ đạt và 1/1 xác nhận dọn dữ liệu đạt. | Ba giới hạn ở hai biểu mẫu giảm từ 6 khai báo xuống 3. Quy tắc độ dài và NUL ở backend giảm từ 2 thân kiểm tra xuống 1. |
| [PR02](PR02/Report.md) | Áp dụng nhất quán quyền đọc bài | Ba vị trí dùng chung một định nghĩa quyền đọc. Sửa/xóa tiếp tục kiểm tra chủ sở hữu sau bước đọc. | 19/19 yêu cầu API đạt ở mỗi lượt trước/sau. Đợt kiểm toán bổ sung 3/3 ca tích hợp bình luận trên phiên bản sau. | Bài riêng tư tiếp tục trả 404 cho người khác. Người khác sửa/xóa bài công khai vẫn nhận 403. |

Bộ hồi quy dùng chung đạt **10/10 ca Java và 4/4 ca frontend** ở mỗi lượt. Sau bảo trì, hai ca đơn vị frontend cho PR01 và một ca đơn vị backend cho PR02 cũng đạt. Bảng trên dùng số liệu kiểm thử gốc; ba ca bình luận được ghi riêng theo đợt chạy. [Hồi quy trước](PR01/Before/Logs/regression.txt) · [Hồi quy sau](PR01/After/Logs/regression.txt) · [Hồi quy bình luận bổ sung](PR02/Bo-sung/binh-luan-20261126234405.json)

## Minh chứng dùng khi trình bày

- **PR01.** Theo dõi cùng bài từ lúc chọn ảnh, sửa nội dung đến khi xem lại. [Xem trước PNG](PR01/Before/Images/02-xem-truoc-anh.png) · [Hộp sửa bài](PR01/After/Images/03-chinh-sua.png) · [Chi tiết bài đã lưu](PR01/After/Images/04-bai-sau-luu.png)
- **PR02.** Đối chiếu hai phiên cùng mở một bài riêng tư và phản hồi từ backend. [Trang chủ bài](PR02/After/Images/01-chu-bai.png) · [Trang của người đọc khác](PR02/After/Images/02-nguoi-doc.png) · [Phản hồi API](PR02/After/Images/03-api-404.png)
- Toàn bộ 26 ảnh có mã, loại nguồn và trạng thái xác minh. Hai patch đã được đối chiếu từng byte với từng thay đổi trong Git. [Bảng bằng chứng](Bang-doi-chieu.md) · [Patch PR01](PR01/Changes/PR01.patch) · [Patch PR02](PR02/Changes/PR02.patch)

## Điều kiện chạy và phạm vi dữ liệu

Hai lượt dùng cùng kịch bản, cùng phiên bản Chrome, Java, Node và PostgreSQL, với tài khoản và bài thử mới cho từng lượt. Bản sau chứa cả hai thay đổi. CSDL thử dùng năm migration của dự án và bảng hàng đợi mà giao dịch tạo bài cần ghi. Tác vụ xử lý hàng đợi được cấu hình tắt. Điều kiện tái lập, bằng chứng lịch sử, phép kiểm bổ sung và các giới hạn được ghi trong [biên bản rà soát](Ra-soat.md).

## Phạm vi nộp bài

Đối chiếu đề bài tập nhóm số 2 và các mẫu phân tích tác động, đặc tả, thiết kế, kiểm thử của học phần. Hai hạng mục cung cấp nội dung cho phần bảo trì dự phòng trong báo cáo nhóm.

| Tài liệu Final | Nội dung nhóm có thể trích |
|---|---|
| Phân tích sự tác động | Mục 2–3 của hai báo cáo mô tả các điểm lặp, thành phần bị ảnh hưởng, hai phương án, rủi ro và lý do lựa chọn. |
| Đặc tả yêu cầu thay đổi | Mục 1–2 xác định mục tiêu, vai trò, dữ liệu hợp lệ, giới hạn và kết quả mong đợi. Mục 5 cung cấp tiêu chí đối chiếu cụ thể. |
| Thiết kế phần mềm bảo trì | Mục 4 mô tả nơi đặt quy tắc chung, trách nhiệm của từng tầng, luồng giao dịch và kiểm tra chủ sở hữu. Mục 6 dẫn đến mã trước/sau. |
| Tài liệu kiểm thử | Mục 5–6 cung cấp dữ liệu/điều kiện, kỳ vọng, kết quả thực tế và hình. Biên bản rà soát bổ sung môi trường, phương pháp và giới hạn. |
| Báo cáo tổng hợp | Dùng bảng năm cột ở đầu tài liệu và hình đã chọn. Nhóm tự tổng hợp phần phân công, kế hoạch toàn dự án, slide và kịch bản demo theo đề bài. |
