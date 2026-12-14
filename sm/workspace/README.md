# Chạy lại kịch bản bảo trì

Các lệnh dưới đây chạy từ thư mục gốc SoulSpace trên máy đã tạo hồ sơ. Container PostgreSQL demo có tên `soulspace-sm-ht-pg`, cổng 15439. Cơ sở dữ liệu chạy ứng dụng và cơ sở dữ liệu chạy JUnit tách riêng. Hai thư mục ứng dụng trong `checkout` được lấy từ Git bằng sparse checkout.

1. Khởi động container demo bằng `docker start soulspace-sm-ht-pg`. Từ một phiên PowerShell, chạy `./sm/workspace/restart-backend.ps1 Demo`. Spring Boot lắng nghe trên 127.0.0.1:18083 và ghi log trong `runtime`.
2. Từ phiên PowerShell thứ hai, vào `sm/workspace/checkout/frontend` rồi chạy lệnh dưới đây để mở frontend.

   ```powershell
   node node_modules/vite/bin/vite.js --config ../../vite-maintenance.config.mjs --host 127.0.0.1 --port 15173 --strictPort
   ```

3. Nếu dữ liệu demo đã có, `fixture.py` chỉ đưa trạng thái đọc về giá trị ban đầu. Chọn phiên bản cần chạy và gọi `python sm/workspace/evidence.py After HT03 --output sm/workspace/runtime/thu-lai-ht03`. Dùng `Before HT01 HT02 HT03` với bản gốc. Tham số `--output` ghi vào thư mục mới để giữ nguyên minh chứng lịch sử. Tệp `Ket-qua.json` ghi kết quả từng ca.
4. `frontend-checks.ps1` chạy bộ Node và Vite build. Module `node-vite-env.mjs` cung cấp biến Vite khi chạy các test trực tiếp trên Node. `backend.ps1 test` chạy 66 ca Java thuộc phạm vi của hồ sơ.

Thông tin kết nối sinh riêng nằm trong `runtime`. Nội dung bàn giao để trình bày là thư mục [Perfective_Maintenance](../Perfective_Maintenance/Summary.md). Để trở về phiên bản gốc trong checkout, dùng `git -C sm/workspace/checkout switch --detach 959cecc` và khởi động lại backend.

## Kiểm chứng bổ sung

Lượt bổ sung dùng database `ss_pm_r2_live` và các bản sao Java độc lập. Chạy Flyway trên database sạch bằng role migrator, rồi áp dụng file `semantic-search/scripts/setup-embeddings.sql` nguyên bản của commit gốc. Giữ worker embedding ở chế độ tắt. Trình tự kiểm chứng và các lần chạy đã lưu tại [hồ sơ bổ sung](../Perfective_Maintenance/Kiem-chung-bo-sung/README.md).

Khi chạy lại riêng kịch bản Chromium, đặt `SS_PM_LIVE_DB=ss_pm_r2_live` và `SS_PM_RUN_DIR` trỏ tới `sm/workspace/runtime/recheck`. Gọi `evidence.py` với `--output` trỏ tới thư mục mới để giữ lịch sử. Chạy `audit-recheck-history.py` để đối chiếu mã băm của các tệp đợt đầu.

