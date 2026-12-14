# C03 – Báo cáo kiểm thử

## Điều kiện đối chứng

Hai lượt dùng trình duyệt Chromium `156.0.8078.4`, khung nhìn `1440 × 1000`, dữ liệu ảnh tổng hợp và cùng phép kiểm. Bản gốc là commit `959ceccd1b5cbbe299baeac1a7943a76526bb8c0`. Lượt After được kiểm tra trước khi tạo commit C03, với Git blob của `PostPage.jsx` là `b026540c6cff0bd8a91c5fca868316c85292a78a`. Blob ở commit C03 `b60ea214533b53925e416441c89b9bd0b6d91c61` trùng với blob đã chạy. JSON gốc lưu cả commit đang checkout và blob của mã đã chạy.

Sáu ca trình duyệt dùng frontend Vite chạy thực và chặn HTTP tại lớp kiểm thử. `TC-C03-05-LIVE` dùng Spring Boot và PostgreSQL biệt lập. Kho ảnh được mô phỏng và cơ sở dữ liệu thử nghiệm có fixture cho hàng đợi. Hai ca đăng bài đều đọc multipart thực tế của trình duyệt. Ca LIVE dùng thêm HTTP đọc bài và ảnh sau khi tạo, rồi so sánh SHA-256 với từng ảnh đầu vào.

Để tái hiện, mở `/#/post` với phiên thử nghiệm rồi kích hoạt trình chọn tệp cho từng lượt trong bảng. Đếm ảnh xem trước sau mỗi lượt và quan sát thông báo khi vượt giới hạn hoặc chọn tệp sai. Với ca đăng bài, nhập nội dung fixture, nhấn `Post` rồi kiểm tra các phần `files` trong multipart và ảnh của bài vừa tạo. [Ca HTTP có kiểm soát](../../workspace/scripts/c03_browser.py) · [Ca qua backend biệt lập](../../workspace/scripts/live_browser.py)

Trong lần chạy đầu trên baseline, thời gian nạp trang khi Vite khởi động làm TC-C03-01 bị BLOCKED và thời điểm đọc ảnh bảng tin của TC-C03-05 chưa ổn định. Hai ca được chạy lại trước khi sửa mã, với thời gian chờ điều hướng phù hợp và phép chờ ảnh xuất hiện trước khi đo. Tiêu chí nghiệm thu giữ nguyên. [Kết quả lần chạy đầu](../../workspace/temporary/c03-baseline-harness-attempt/)

## Kết quả trước và sau bảo trì

| Mã test | Tình huống | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Đánh giá | Minh chứng |
|---|---|---|---|---|---|---|
| `TC-C03-01` | Chọn A rồi chọn thêm B | Xem trước A và B đúng thứ tự | FAIL – Chỉ còn B | PASS – Có A rồi B | Đạt | [Before](Before/Tests/TC-C03-01_Before.json) · [After](After/Tests/TC-C03-01_After.json) |
| `TC-C03-02` | Chọn 5 rồi chọn thêm 5 | Chấp nhận đủ 10 ảnh | FAIL – Chỉ còn 5 ảnh lượt hai | PASS – Đủ 10 ảnh, không hiện lỗi | Đạt | [Before](Before/Tests/TC-C03-02_Before.json) · [After](After/Tests/TC-C03-02_After.json) |
| `TC-C03-03` | Chọn 8 rồi chọn thêm 3 | Báo giới hạn và giữ 8 ảnh ban đầu | FAIL – Không báo lỗi, chỉ còn 3 ảnh mới | PASS – Có thông báo, giữ đủ 8 ảnh | Đạt | [Before](Before/Tests/TC-C03-03_Before.json) · [After](After/Tests/TC-C03-03_After.json) |
| `TC-C03-04` | Sau A, chọn B cùng `invalid.txt` | Báo lỗi, giữ A | PASS – Giữ A, báo lỗi | PASS – Giữ A, báo lỗi | Đạt hồi quy | [Before](Before/Tests/TC-C03-04_Before.json) · [After](After/Tests/TC-C03-04_After.json) |
| `TC-C03-05` | Đăng bài sau hai lượt chọn | Multipart và bảng tin có A và B đúng thứ tự | FAIL – Chỉ gửi B, bảng tin hiện B | PASS – Gửi đủ tên, thứ tự và byte của A/B, bảng tin hiện cả hai | Đạt trong ca HTTP có kiểm soát | [Before](Before/Tests/TC-C03-05_Before.json) · [After](After/Tests/TC-C03-05_After.json) |
| `TC-C03-06` | Chọn A/B, xóa A rồi chọn lại A | Xem trước B rồi A | FAIL – Xóa A được, chọn lại A làm mất B | PASS – Thấy B sau khi xóa và B/A sau khi chọn lại | Đạt hồi quy | [Before](Before/Tests/TC-C03-06_Before.json) · [After](After/Tests/TC-C03-06_After.json) |
| `TC-C03-05-LIVE` | Đăng, mở lại bài và tải ảnh qua backend thử nghiệm | Bài đã lưu có A và B, byte khớp ảnh đầu vào | FAIL – POST 200, gửi và đọc lại một ảnh B | PASS – POST 200, gửi và đọc lại hai ảnh A/B, hai mã SHA-256 đúng theo thứ tự | Đạt tích hợp trong môi trường biệt lập | [Before](Before/Tests/TC-C03-05-LIVE_Before.json) · [After](After/Tests/TC-C03-05-LIVE_After.json) |

Trước bảo trì, nhóm HTTP có kiểm soát có 1 PASS và 5 FAIL, ca LIVE có 1 FAIL. Sau bảo trì, cả 6 ca HTTP có kiểm soát và ca LIVE đều PASS.

## Ảnh và log đối chứng

- Chọn A rồi B. Bản gốc chỉ có ảnh đỏ B. Bản sửa giữ ảnh xanh A và ảnh đỏ B. [Ảnh Before](Before/Screenshots/TC-C03-01_Before.png) · [Ảnh After](After/Screenshots/TC-C03-01_After.png)
- Chọn 8 rồi chọn thêm 3. Bản gốc chỉ hiện 3 ảnh cuối. Bản sửa hiện thông báo và giữ 8 ảnh ban đầu. [Ảnh Before](Before/Screenshots/TC-C03-03_Before.png) · [Ảnh After](After/Screenshots/TC-C03-03_After.png)
- Mở lại bài đã lưu trên môi trường biệt lập. Bản gốc tải một ảnh, bản sửa tải hai ảnh đúng thứ tự. [Ảnh Before](Before/Screenshots/TC-C03-05-LIVE_Before_reloaded.png) · [Ảnh After](After/Screenshots/TC-C03-05-LIVE_After_reloaded.png) · [Log HTTP Before](Before/Logs/TC-C03-05-LIVE_Before.jsonl) · [Log HTTP After](After/Logs/TC-C03-05-LIVE_After.jsonl)
- Truy vấn cùng bài do trình duyệt tạo ghi nhận một hàng ảnh `ATTACHED` trước bảo trì và hai hàng `ATTACHED` ở vị trí 0, 1 sau bảo trì. [Kết quả truy vấn Before](../Integration/backend-C03-Before-db.csv) · [Kết quả truy vấn After](../Integration/backend-C03-After-db.csv)

## Phạm vi nghiệm thu

C03 đạt các tiêu chí bổ sung ảnh qua nhiều lượt, giới hạn tổng 10, giữ ảnh cũ khi chọn sai và lưu đủ ảnh trên luồng đăng công khai đã kiểm thử. Ca kiểm tra tệp sai dùng tệp văn bản trong một lượt hỗn hợp. Ca xóa và chọn lại đi qua bản soạn bài mới. [Kết quả tích hợp](../Integration/) ghi các hồi quy liên quan ở cấp hệ thống.

Database sạch chỉ dùng migration ứng dụng gặp lỗi thiếu bảng hàng đợi khi tạo bài. Ca LIVE dùng fixture riêng để cấp bảng này. Kho ảnh thật và dữ liệu vận hành nằm ngoài môi trường kiểm thử. [Điều kiện kiểm thử backend](../Integration/backend-verification.md)
