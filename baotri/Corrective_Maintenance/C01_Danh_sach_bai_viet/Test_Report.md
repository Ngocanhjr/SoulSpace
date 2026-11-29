# C01 · Báo cáo kiểm thử

Kiểm thử tự động bằng Chromium trên bảng tin và hồ sơ công khai của ứng dụng React đang chạy. Playwright cấp phản hồi có kiểm soát cho tuyến danh sách. Hai lượt dùng cùng fixture, khung nhìn 1440 × 1000 và tiêu chí. HTTP 200 với `{ "posts": [] }` mô phỏng sai hợp đồng mảng. `[{}]` mô phỏng một phần tử thiếu thuộc tính thiết yếu.

Để tái hiện, mở `/#/` với phiên thử nghiệm và trả một payload trong bảng dưới đây cho GET `/api/v1/soulspaces`. Quan sát vùng danh sách sau khi GET hoàn tất. Trong ca phục hồi, chuyển sang mảng hợp lệ rồi nhấn `Try again` nếu nút xuất hiện. Với ca hồ sơ, mở `/#/user/{id}` và trả một bài từ endpoint danh sách của người đó. [Mã kiểm thử](../../workspace/scripts/read_browser.py)

| Mã test | Tình huống | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Đánh giá | Minh chứng |
|---|---|---|---|---|---|---|
| TC-C01-01 | HTTP 200 với `{ "posts": [] }` | Hiện lỗi tải và `Try again` | FAIL · hiện `Empty post` sau toast | PASS · hiện `Unable to load posts.` và nút thử lại | Đạt | [Trước](Before/Tests/TC-C01-01_Before.json) · [Sau](After/Tests/TC-C01-01_After.json) |
| TC-C01-02 | HTTP 200 với `[]` | Hiện `Empty post` | PASS | PASS | Hồi quy đạt | [Trước](Before/Tests/TC-C01-02_Before.json) · [Sau](After/Tests/TC-C01-02_After.json) |
| TC-C01-03 | Mảng có hai bài hợp lệ | Hiện đủ nội dung hai bài | PASS | PASS | Hồi quy đạt | [Trước](Before/Tests/TC-C01-03_Before.json) · [Sau](After/Tests/TC-C01-03_After.json) |
| TC-C01-04 | Thử lại khi API trả đúng mảng | Gửi lại GET và hiện hai bài | FAIL · thiếu nút thử lại | PASS · nhấn nút, GET nhận mảng và hiện đủ hai bài | Đạt | [Trước](Before/Tests/TC-C01-04_Before.json) · [Sau](After/Tests/TC-C01-04_After.json) |
| TC-C01-05 | HTTP 200 với `[{}]` | Hiện lỗi tải và `Try again` | FAIL · dựng thẻ bài với `Unknown user` | PASS · hiện lỗi tải và nút thử lại | Đạt | [Trước](Before/Tests/TC-C01-05_Before.json) · [Sau](After/Tests/TC-C01-05_After.json) |
| TC-C01-06 | Danh sách bài trên hồ sơ công khai | Hiện đúng một bài và bộ đếm | PASS | PASS | Hồi quy đạt | [Trước](Before/Tests/TC-C01-06_Before.json) · [Sau](After/Tests/TC-C01-06_After.json) |

Bộ đối chứng chuyển từ **3 PASS, 3 FAIL** sang **6 PASS**. JSONL của TC-C01-04 sau bảo trì ghi hai lượt GET. Ảnh cho thấy giao diện chuyển từ lỗi tải sang danh sách có dữ liệu. [Ảnh lỗi](After/Screenshots/TC-C01-04_After_failure.png) · [Ảnh phục hồi](After/Screenshots/TC-C01-04_After_recovered.png)

Ca tích hợp còn kiểm tra bảng tin nhận dữ liệu thật khi nhấn `Try again` sau một phản hồi sai cấu trúc được chèn có kiểm soát. [Kiểm chứng tích hợp](../Integration/Integration_Report.md) · [Chỉ mục minh chứng](../Evidence_Index.md)
