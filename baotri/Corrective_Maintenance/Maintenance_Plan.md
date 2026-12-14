# Kế hoạch bảo trì hiệu chỉnh SoulSpace

## Mục tiêu và phạm vi

Xử lý theo thứ tự C03 (cao), C02 (trung bình), C01 (trung bình). C03 liên quan đến bản nháp và luồng gửi ảnh, C02 đến trạng thái tải chi tiết, C01 đến kiểm tra phản hồi danh sách. Phạm vi chức năng gồm màn hình đăng bài, chi tiết, bảng tin và nơi dùng chung danh sách bài viết. Giới hạn khảo sát backend và dữ liệu ở các hợp đồng HTTP và luồng lưu bài có liên quan.

## Mốc đối chứng và quản lý thay đổi

Baseline là commit `959ceccd1b5cbbe299baeac1a7943a76526bb8c0` trên `master`. Lúc khảo sát, index sạch và các thay đổi cục bộ nằm ở tài liệu ngoài phạm vi. Mã ứng dụng liên quan trùng với baseline. Sử dụng nhánh `codex/soulspace-corrective-maintenance`, một commit mã nguồn cho mỗi yêu cầu sau khi kiểm chứng và một patch tương ứng. Giữ nguyên thay đổi có sẵn của người dùng. Chuẩn bị bản bàn giao cục bộ.

## Quy trình và điều kiện chuyển bước

| Bước | Việc thực hiện | Đầu ra |
|---|---|---|
| Nhận dạng, phân loại và ưu tiên | Khảo sát Git, công nghệ, tuyến giao diện và hợp đồng API. Chốt thứ tự C03 → C02 → C01. | Mốc baseline và kế hoạch. |
| Đối chứng baseline | Chốt bộ ca, chạy trên mã baseline, lưu ảnh và kết quả theo mã test. | Thư mục `Before` của từng yêu cầu. |
| Phân tích và thiết kế | Đối chiếu lỗi quan sát được với mã, so sánh phương án và xác định hành vi, ảnh hưởng, ca kiểm thử. | `Analysis.md`, `Specification.md`, `Design.md`. |
| Cài đặt | Sửa theo thứ tự ưu tiên trên nhánh riêng, tách phạm vi từng yêu cầu. | Thay đổi mã nguồn riêng theo mã yêu cầu. |
| Kiểm thử hệ thống và hồi quy | Chạy lại các ca tương ứng và toàn bộ nhóm liên quan ở phiên bản tích hợp. Ghi mức kiểm chứng từ giao diện đến dữ liệu. | Thư mục `After`, `Integration`, báo cáo PASS/FAIL/BLOCKED/NOT RUN. |
| Kiểm thử chấp nhận | Đối chiếu từng tiêu chí với kết quả quan sát, chỉ xác nhận phần đã chạy đạt. | `Test_Report.md` và ma trận truy vết. |
| Chuẩn bị bàn giao | Ghi phiên bản, patch, ảnh, log, giới hạn và rủi ro còn lại. | `Summary.md`, `Evidence_Index.md` và nhánh cục bộ. |

Tham chiếu quy trình học phần. [IEEE Std 1219-1998](https://standards.ieee.org/ieee/1219/1842/)

## Môi trường và thu thập bằng chứng

Frontend React/Vite, Axios và HashRouter được chạy tại loopback. Backend Spring Boot dùng PostgreSQL. Ảnh trước và sau dùng cùng trình duyệt, khung nhìn và fixture. Các phản hồi bất thường dùng mô phỏng có kiểm soát ngoài mã ứng dụng. Trường hợp gửi và đọc lại bài ưu tiên API, PostgreSQL và kho ảnh thử nghiệm biệt lập. Chỉ dùng tài khoản và dữ liệu tổng hợp. Các script và tệp làm việc được đặt trong `../workspace/`.

Giữ nguyên điều kiện và phép kiểm trước/sau. Mỗi lần chạy gắn với commit và chế độ HTTP tương ứng. Ghi nhận riêng kết quả trình duyệt với HTTP mô phỏng và kết quả frontend → backend → dữ liệu. Dùng trạng thái BLOCKED khi có phụ thuộc môi trường ngăn ca chạy và NOT RUN khi ca chưa được thực thi. Hồ sơ chính thức nằm trong thư mục này, với đường dẫn tương đối từ chỉ mục và ma trận truy vết.
