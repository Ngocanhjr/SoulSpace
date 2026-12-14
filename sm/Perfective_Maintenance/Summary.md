# Hồ sơ bảo trì hoàn thiện SoulSpace

## Kết quả bàn giao

Kết quả chính thức của Loại 3 lấy từ đợt kiểm chứng bổ sung. [Hồ sơ bàn giao](BAN_GIAO.md).

Nhánh `codex/perfective-integration` tại `132d353` tập hợp HT01–HT03 từ `959cecc`. Git tự hợp nhất các thay đổi trùng tệp và không báo xung đột. [Lịch sử tích hợp](Kiem-chung-bo-sung/Git-tich-hop.txt).

Trên bản tích hợp, 19/19 ca giao diện và API đạt. Ca liên thông IT-01 có trạng thái **Đạt**. Bộ frontend đạt 21/21 ca. Java đạt 76/76 ca trong phạm vi kiểm tra. [Bảng đối chiếu](Bang-doi-chieu.md) · [Các lượt kiểm thử bổ sung](Kiem-chung-bo-sung/README.md).

Trên bản gốc, cùng yêu cầu tạo bài trả HTTP 500 trước bước thiết lập schema và HTTP 200 sau bước đó. Cả 20 tên ca bị lỗi ở đợt đầu xuất hiện lại trong đối chứng thiếu bước thiết lập. Tất cả đạt khi dùng schema đầy đủ trên cùng commit gốc. [Đối chứng schema và API](Kiem-chung-bo-sung/README.md#đối-chứng-môi-trường).

HT02 giảm thân phản hồi lượt đầu từ 10580 xuống 4715 byte (55.4%) trên bộ dữ liệu demo. [Phép đo HT02](Kiem-chung-bo-sung/Hieu-nang-HT02.md) · [Kịch bản demo](Demo.md) · [Rà soát hồ sơ](Ra-soat.md).

## Hồ sơ đợt đầu

**Ngày kiểm chứng:** 27/11/2026, giờ Việt Nam.  
**Phiên bản khảo sát:** `959ceccd1b5cbbe299baeac1a7943a76526bb8c0` trên `master`.

| Yêu cầu | Nhánh và commit cục bộ | Kết quả chính | Hồ sơ |
| --- | --- | --- | --- |
| HT01 | `codex/perfective-ht01` · `d5a447d` | Cùng yêu cầu tìm bài Aurora riêng tư, API trả 1 bài sau sửa. Bản gốc trả 23. | [Báo cáo](HT01/Report.md) · [Phiên bản và tệp đổi](HT01/Changes/Revision.txt) · [Patch](HT01/Changes/HT01.patch) |
| HT02 | `codex/perfective-ht02` · `64a49d1` | Home chuyển từ một lượt 23 bài sang các đợt 10/10/3. Ca mất kết nối giữ nguyên phần danh sách đã tải. | [Báo cáo](HT02/Report.md) · [Phiên bản và tệp đổi](HT02/Changes/Revision.txt) · [Patch](HT02/Changes/HT02.patch) |
| HT03 | `codex/perfective-ht03` · `9e9e90d` | Một yêu cầu cập nhật 23 mục khả kiến của A. B vẫn có 1 mục chưa đọc và trạng thái của A được lưu sau tải lại. | [Báo cáo](HT03/Report.md) · [Phiên bản và tệp đổi](HT03/Changes/Revision.txt) · [Patch](HT03/Changes/HT03.patch) |

### Kết quả ban đầu

Các ca sau bảo trì có 16 kết quả đạt và 3 lần tái hiện cùng một lỗi hồi quy tạo bài đã xuất hiện ở bản gốc. Trước bảo trì, 11 ca thuộc chức năng còn thiếu được ghi là **Chưa hỗ trợ**, 5 ca đạt và 3 lần gọi tạo bài trả HTTP 500. [Bảng đối chiếu từng ca](Bang-doi-chieu.md).

Hồ sơ lưu 14 ảnh chụp Chromium, 6 bản ghi request/response, 6 trích đoạn log và 6 tệp kết quả kiểm thử. Mỗi báo cáo chèn ảnh trực tiếp và dẫn tới dữ liệu tương ứng. Mã nguồn đổi trong 10 tệp khác nhau. Tên các tệp, hàm và điểm gọi được ghi trong từng báo cáo và tệp phiên bản.

### Tệp mã nguồn theo yêu cầu

| Yêu cầu | Frontend | Backend |
| --- | --- | --- |
| HT01 | `UserPage.jsx`, `UserPage.css` | `BlogController.java`, `BlogService.java`, `BlogRepository.java` |
| HT02 | `HomePage.jsx`, `ListPost.jsx` | `BlogController.java`, `BlogService.java`, `BlogRepository.java` |
| HT03 | `Notifications.jsx` | `NotificationController.java`, `NotificationService.java` |

### Môi trường và tái lập đợt đầu

Cả hai lượt dùng PostgreSQL 17.12 trên container riêng, Java 21.0.10, Spring Boot 4.1.1, Node 24.14.0, Vite 7.2.6 và Chromium 153.0.8010.12. Dữ liệu gồm hai tài khoản demo, 23 bài công khai, hai bài riêng tư và thông báo mẫu. Khung ảnh là 1440 × 960. Backend và Vite chỉ dùng cổng loopback. [Kịch bản tái lập](../workspace/README.md).

Trong đợt đầu, ba commit có cùng commit cha và được kiểm thử riêng trong checkout dưới `sm/workspace`. Khi đó các nhánh bảo trì được lưu trên Git cục bộ. [Quy trình được cung cấp](../QUY_TRINH_BAO_TRI.md).

[Rà soát phạm vi nghiệm thu](Ra-soat.md).
