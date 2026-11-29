# Đo lượt tải đầu của HT02

Giữ cùng PostgreSQL demo, tài khoản A, 23 bài công khai, hai bài riêng tư và bộ dữ liệu trước khi thao tác giao diện. Mỗi bản gọi đúng endpoint mà Home sử dụng. Backend chạy trên loopback, dùng kết nối HTTP tái sử dụng và gửi `Accept-Encoding: identity`. Mỗi bản có 10 yêu cầu làm nóng và 3 đợt, mỗi đợt 20 yêu cầu đo tuần tự. Trong lúc đo, runner chưa khởi động Vite hoặc JUnit.

Đồng hồ bắt đầu trước khi gửi GET và dừng khi client đã nhận toàn bộ thân phản hồi. Kích thước là số byte của thân JSON. P95 lấy theo hạng gần nhất. Các số thời gian dưới đây dùng mili giây.

| Phiên bản | Endpoint lượt đầu | Số bài | Byte | Trung vị | P95 | Trung vị từng đợt | Số đo thô |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Gốc | `/api/v1/soulspaces` | 23 | 10580 | 41.42 | 63.64 | 46.54 / 40.75 / 35.42 | [60 mẫu](Goc/HT02-do-tho.json) |
| HT02 riêng | `/api/v1/soulspaces?limit=10` | 10 | 4715 | 23.30 | 32.09 | 22.47 / 18.97 / 26.02 | [60 mẫu](HT02/HT02-do-tho.json) |
| Tích hợp | `/api/v1/soulspaces?limit=10` | 10 | 4715 | 33.84 | 43.95 | 38.15 / 28.81 / 33.81 | [60 mẫu](Tich-hop/HT02-do-tho.json) |

Ở lượt đầu, nhánh HT02 giảm từ 23 xuống 10 bài và giảm 55.4% dung lượng JSON. Bản tích hợp trả 10 bài. Thời gian trên máy cục bộ thay đổi theo từng đợt. Phép đo này dành cho API và chưa đo thời gian hiển thị đủ trang hay tải dưới nhiều người dùng.
