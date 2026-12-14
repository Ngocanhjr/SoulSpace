# C02 · Báo cáo kiểm thử

Kiểm thử tự động bằng Chromium trên tuyến chi tiết của ứng dụng React đang chạy. Playwright kiểm soát phản hồi của `GET /api/v1/blogs/{id}` hoặc làm request phát sinh lỗi mất mạng. Cùng fixture, khung nhìn 1440 × 1000 và tiêu chí được dùng cho hai lượt. JSON lưu trạng thái và quan sát của phép kiểm. Log JSONL lưu sự kiện request, response và console.

Để tái hiện, đăng nhập bằng phiên thử nghiệm và mở `/#/post/{id}` với UUID của fixture. Lần lượt chặn GET, trả 404, trả 500 hoặc trả bài hợp lệ. Với ca phục hồi, đổi kết quả GET sang HTTP 200 ngay sau khi quan sát trạng thái lỗi rồi nhấn `Try again` nếu nút xuất hiện. Ca tuyến tìm kiếm mở `/#/search/post/{id}` với cùng bài. [Mã kiểm thử](../../workspace/scripts/read_browser.py)

| Mã test | Tình huống | Kết quả mong đợi | Trước bảo trì | Sau bảo trì | Đánh giá | Minh chứng |
|---|---|---|---|---|---|---|
| TC-C02-01 | HTTP 404 | Hiện `Post not found.` | PASS · thông báo chính đúng, kèm toast lỗi tải chung | PASS · hiện `Post not found.` | Đạt | [Trước](Before/Tests/TC-C02-01_Before.json) · [Sau](After/Tests/TC-C02-01_After.json) |
| TC-C02-02 | Lỗi mất mạng mô phỏng | Hiện lỗi tải, có `Try again` | FAIL · hiện `Post not found.` | PASS · hiện `Unable to load post details.` và nút thử lại | Đạt | [Trước](Before/Tests/TC-C02-02_Before.json) · [Sau](After/Tests/TC-C02-02_After.json) |
| TC-C02-03 | HTTP 500 | Hiện lỗi tải, có `Try again` | FAIL · hiện `Post not found.` | PASS · hiện lỗi tải và nút thử lại | Đạt | [Trước](Before/Tests/TC-C02-03_Before.json) · [Sau](After/Tests/TC-C02-03_After.json) |
| TC-C02-04 | Thử lại sau khi kết nối phục hồi | Gửi lại GET và hiện nội dung | FAIL · thiếu nút thử lại | PASS · GET kế tiếp nhận 200 và hiện bài | Đạt | [Trước](Before/Tests/TC-C02-04_Before.json) · [Sau](After/Tests/TC-C02-04_After.json) |
| TC-C02-05 | Chi tiết nhận HTTP 200 | Hiện đúng tác giả và nội dung | PASS | PASS | Hồi quy đạt | [Trước](Before/Tests/TC-C02-05_Before.json) · [Sau](After/Tests/TC-C02-05_After.json) |
| TC-C02-06 | Chi tiết mở qua tuyến tìm kiếm | Hiện đúng bài | PASS | PASS | Hồi quy đạt | [Trước](Before/Tests/TC-C02-06_Before.json) · [Sau](After/Tests/TC-C02-06_After.json) |

Bộ đối chứng chuyển từ **3 PASS, 3 FAIL** sang **6 PASS**. Trong TC-C02-04, lỗi `net::ERR_INTERNET_DISCONNECTED` do Playwright tạo trên request chi tiết. Hai ảnh sau bảo trì cho thấy trạng thái lỗi rồi nội dung sau khi người dùng nhấn nút. [Ảnh lỗi](After/Screenshots/TC-C02-04_After_failure.png) · [Ảnh phục hồi](After/Screenshots/TC-C02-04_After_recovered.png)

Ca tích hợp kiểm tra thao tác thử lại với phản hồi 200 từ Spring Boot, rồi mở ID không tồn tại để xác nhận HTTP 404 thực tế từ PostgreSQL cô lập. [Kiểm chứng tích hợp](../Integration/Integration_Report.md) · [Chỉ mục minh chứng](../Evidence_Index.md)
