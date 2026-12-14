# Quy trình thực hiện bảo trì hoàn thiện SoulSpace

Checklist chuẩn bị bằng chứng và viết báo cáo trong hai ngày. Các mục dưới đây là công việc cần làm, chưa phải kết quả đã thực hiện.

## 1. Chốt yêu cầu và lưu phiên bản trước bảo trì

- [ ] Ghi mã yêu cầu: **HT01** tìm/lọc bài cá nhân; **HT02** phân trang bảng tin và tải thêm; **HT03 dự kiến** đánh dấu tất cả thông báo đã đọc, thay cho theo dõi tác giả.
- [ ] Mô tả mỗi yêu cầu bằng ba ý: hiện trạng → bất tiện của người dùng → hành vi mong muốn. Phân loại là hoàn thiện vì cải tiến chức năng/hiệu quả sử dụng.
- [ ] Ghi commit Git, cấu hình chạy không chứa bí mật và dữ liệu demo; lưu riêng các thay đổi chưa commit để có thể quay lại hiện trạng. Sao lưu database demo nếu cần đổi dữ liệu/schema.

**Đưa vào:** tài liệu 1 — Kế hoạch bảo trì. Khi chốt HT03 mới, cập nhật thống nhất mã và nội dung trong cả năm tài liệu.

## 2. Chạy bản hiện tại và thu bằng chứng trước thay đổi

- [ ] Chuẩn bị tài khoản A, B; bài công khai/riêng tư; 23 bài công khai để thử phân trang; nhiều thông báo chưa đọc cho A.
- [ ] Chụp màn hình hiện trạng, kèm các bước thao tác và nhận xét hạn chế. Ghi ngày chụp, phiên bản và dữ liệu đang dùng; che thông tin cá nhân, token và mật khẩu.
- [ ] Với hạn chế nằm ở backend, lưu thêm request/response API hoặc số liệu trong Network. Ảnh giao diện đơn lẻ chưa chứng minh được việc API tải toàn bộ bài.

| Yêu cầu | Bằng chứng trước bảo trì | Bằng chứng sau bảo trì |
| --- | --- | --- |
| HT01 | Trang bài của mình chưa có ô tìm và bộ lọc quyền xem | Cùng dữ liệu, tìm/lọc ra đúng bài; ghi rõ điều kiện đã chọn |
| HT02 | Bảng tin và response API trả toàn bộ bài công khai | Các đợt 10/10/3 bài, nút Tải thêm và response phân trang |
| HT03 | Phải chọn từng thông báo để đánh dấu đã đọc | Một thao tác đánh dấu hàng loạt, tải lại vẫn giữ trạng thái |

**Cách lưu đề nghị:** `sm/minh-chung/HT01/truoc/`, `sau/`, `kiem-thu/`; tương tự HT02 và HT03. Mỗi bằng chứng có chú thích thao tác và kết quả, không chỉ đặt ảnh vào báo cáo.

## 3. Phân tích tác động và chọn cách làm

- [ ] Liệt kê giao diện, API, service, repository và bảng dữ liệu cần tác động; đánh dấu thành phần dùng chung.
- [ ] So sánh ngắn hai phương án, chọn cách ít thay đổi nhưng đáp ứng đủ yêu cầu; ước lượng giờ thực hiện.
- [ ] Ghi rủi ro cụ thể: lọt bài riêng tư; tải trùng bài; đổi response làm hỏng hồ sơ công khai; cập nhật nhầm thông báo người khác.

**Đưa vào:** tài liệu 2 — Phân tích sự tác động.

## 4. Đặc tả, thiết kế và chuẩn bị ca kiểm thử

- [ ] Viết điều kiện đầu vào, luồng thao tác, kết quả mong đợi, trường hợp rỗng và lỗi cho từng HT.
- [ ] Chốt tham số/response API, truy vấn, quyền truy cập và vị trí điều khiển mới trên giao diện. Phác thảo giao diện được ghi là **thiết kế đề nghị**.
- [ ] Lập ca kiểm thử trước khi sửa: mã ca, dữ liệu, bước chạy, kết quả mong đợi; để trạng thái **Chưa chạy**.

**Đưa vào:** tài liệu 3 — Đặc tả; tài liệu 4 — Thiết kế; phần kế hoạch của tài liệu 5 — Kiểm thử.

## 5. Thực hiện từng yêu cầu

- [ ] Làm lần lượt HT01 → HT02 → HT03; chạy kiểm tra ngay sau từng phần và ghi lại file đã đổi.
- [ ] Kiểm tra xử lý phía server, không chỉ thêm nút/lọc dữ liệu ở giao diện. Tận dụng cơ chế đăng nhập và CSRF hiện có.
- [ ] Ghi commit hoặc bản thay đổi theo mã HT; cập nhật tài liệu song song nếu cách làm thực tế khác thiết kế.

**Đưa vào:** mô tả cài đặt trong tài liệu 4 và tiến độ thực tế trong tài liệu 1.

## 6. Kiểm thử, sửa vấn đề và chụp bằng chứng sau bảo trì

- [ ] HT01: tìm kết hợp từng bộ lọc, không có kết quả, xóa điều kiện, A không lấy được bài riêng tư của B.
- [ ] HT02: 23 bài cho 10/10/3; thử 0/20 bài, cùng thời điểm tạo, bấm tải liên tục và lỗi tải thêm; không trùng bài hoặc mất danh sách đã xem.
- [ ] HT03: cập nhật cả các trang thông báo chưa tải của A trong phạm vi được phép xem; không ảnh hưởng B; bấm lặp không đổi thời điểm đã đọc cũ; request lỗi không báo thành công.
- [ ] Kiểm thử hồi quy: đăng nhập, đăng bài, xem hồ sơ, thích, bình luận và đăng lại vẫn hoạt động. Vấn đề phát hiện phải được sửa rồi chạy lại ca liên quan.
- [ ] Chụp sau thay đổi bằng cùng kịch bản/dữ liệu ban đầu; ghi **Đạt / Không đạt / Chưa chạy**, kết quả thực tế và đường dẫn bằng chứng cho từng ca.

**Đưa vào:** tài liệu 5 — Kiểm thử. Với HT02, nếu báo cáo cải thiện tốc độ/dung lượng thì đo trước–sau cùng điều kiện và ghi số thật.

## 7. Đối chiếu nghiệm thu và hoàn tất báo cáo/demo

- [ ] Đối chiếu từng yêu cầu với tiêu chí và kết quả kiểm thử; ghi rõ phần chưa đạt/chưa kiểm cùng người rà soát thực tế.
- [ ] Tổng hợp bảng: mã HT → hạn chế ban đầu → thay đổi → bằng chứng trước/sau → kết quả kiểm thử. Cập nhật công sức thực tế và thống nhất cả năm tài liệu.
- [ ] Lưu bản bàn giao, dữ liệu demo và cách khôi phục bản trước; chuẩn bị kịch bản demo ngắn theo thứ tự trước → sau → kiểm chứng.

**Phân bổ gợi ý:** ngày 1 hoàn thành bước 1–4 và triển khai HT01/HT02; ngày 2 hoàn thành HT03, kiểm thử, thu bằng chứng và chốt báo cáo. Thời gian này là kế hoạch, không phải xác nhận đã hoàn thành.

**Cơ sở lý thuyết:** [Slide phần II](slide/Phan_II_In.pdf), trang PDF 4–6, trình bày chuỗi nhận dạng → phân tích → thiết kế → cài đặt → kiểm thử hệ thống → kiểm thử chấp nhận → triển khai; [yêu cầu Project 2](<Project 2/docs/Yeucau_Project2.pdf>) quy định năm tài liệu, slide và demo.
