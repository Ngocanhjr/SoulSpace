# Phân tích tác động và lựa chọn phương án PR01

**Hiện trạng.** Hai biểu mẫu tạo và sửa bài cùng kiểm tra loại JPEG/PNG, dung lượng từng tệp, tổng số ảnh và số ký tự Unicode. Khi tạo, một lần chọn tệp thay thế danh sách cũ. Khi sửa, số ảnh phải tính cả ảnh giữ lại và ảnh mới đã chọn. Backend lặp kiểm tra độ dài và ký tự NUL ở hai hàm tạo/sửa. Hai nơi còn khai báo độc lập giới hạn 10 ảnh. Việc đổi giới hạn ở riêng một nhánh có thể làm hai thao tác chấp nhận dữ liệu khác nhau.

**Phương án A — dùng hàm kiểm tra chung trong từng tầng.** Các biểu mẫu chuyển đúng số ảnh đang giữ vào hàm. Service dùng một hàm chuẩn hóa văn bản và một phép kiểm số lượng ảnh. Ưu điểm là thu hẹp số điểm sửa, giữ được thông báo, trình tự kiểm tra, công cụ hiện dùng và ranh giới giao dịch. Công sức và thời gian dự kiến thấp. Rủi ro chính là làm mất nghĩa “không cập nhật văn bản” của giá trị null hoặc tính sai số ảnh đang giữ.

**Phương án B — đưa cấu hình giới hạn vào API và sinh bộ kiểm tra cho hai tầng.** Thống nhất được thông số giữa Java và JavaScript, nhưng cần thay đổi hợp đồng, quy trình xây dựng và xử lý khi cấu hình chưa tải. Công sức, thời gian triển khai và phạm vi hồi quy lớn hơn A. Việc nhận dạng tệp ảnh thật vẫn thuộc backend.

**Lựa chọn.** Dùng A. Kiểm tra lại thao tác tạo, sửa, nạp lại bài, ảnh thật, tệp sai loại, vượt số lượng/dung lượng, ca biên Unicode, gỡ ảnh và hoàn tác giao dịch.
