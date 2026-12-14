# C01 · Đặc tả thay đổi

Hành vi áp dụng cho bảng tin và danh sách bài của hồ sơ công khai do `ListPost` hiển thị. Phản hồi thành công là một mảng `BlogResponse`. Phần tử cần có ID bài, ID tác giả và nội dung dạng chuỗi. Chuỗi rỗng hợp lệ đối với bài chỉ có ảnh. [Hợp đồng API](../../../soulspace/src/main/java/ctu/soulspace/controller/BlogController.java) · [BlogResponse](../../../soulspace/src/main/java/ctu/soulspace/dto/response/BlogResponse.java)

| Tiêu chí | Điều kiện và hành vi mong đợi | Kiểm thử |
| --- | --- | --- |
| C01.1 | Khi HTTP 200 trả dữ liệu khác mảng hoặc chứa phần tử thiếu dữ liệu bài cốt lõi, hiện `Unable to load posts.` cùng nút `Try again`. | TC-C01-01, TC-C01-05 |
| C01.2 | Khi kết quả tải là mảng rỗng `[]` hợp lệ, hiện `Empty post`. Lượt tải lỗi không đi vào nhánh này. | TC-C01-01, TC-C01-02, TC-C01-05 |
| C01.3 | Khi HTTP 200 trả mảng bài hợp lệ, hiển thị các bài. Hồ sơ công khai nhận số bài từ dữ liệu tải thành công. | TC-C01-03, TC-C01-06 |
| C01.4 | Khi nhấn `Try again`, gọi lại endpoint danh sách hiện tại. Nếu API phục hồi và trả dữ liệu hợp lệ, bỏ trạng thái lỗi và hiển thị kết quả mới. | TC-C01-04 |

Khi nguồn dữ liệu hoặc người xem thay đổi, hủy request cũ để kết quả của nó không ghi đè lên giao diện mới. Với request thất bại qua HTTP hoặc mạng, giữ cách hiển thị lỗi hiện có. Hành vi cập nhật một bài đã tải qua like, bình luận và chia sẻ tiếp tục áp dụng cho dữ liệu hợp lệ.

Các phản hồi sai định dạng và phục hồi trong TC-C01-01 đến TC-C01-06 do Playwright điều khiển tại biên HTTP. Ảnh cho thấy giao diện thật khi nhận những phản hồi đó. Bằng chứng tích hợp API thực được ghi riêng theo lần chạy. [Báo cáo kiểm thử](Test_Report.md)
