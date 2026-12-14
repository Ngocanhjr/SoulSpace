# Kịch bản demo HT01–HT03

Thời lượng khoảng 3 phút. Dùng nhánh `codex/perfective-integration` và tài khoản demo A. Bộ dữ liệu có 23 bài công khai và 23 thông báo chưa đọc của A. Mở Home tại `http://127.0.0.1:15173/#/`.

| Thời lượng | Thao tác trình bày | Điều cần quan sát |
| --- | --- | --- |
| 45 giây | Vào **My Space**, nhập `aURorA`, chọn **Only me** và bấm **Apply filters**. Đổi sang từ khóa không tồn tại, sau đó bấm **Clear filters**. | Còn một bài riêng tư. Truy vấn rỗng kết quả có thông báo riêng. Xóa điều kiện hiển thị lại toàn bộ bài của A. [Ảnh HT01](HT01/Report.md#8-kết-quả-sau-bảo-trì). |
| 45 giây | Về Home. Đếm bài qua phản hồi Network hoặc xem ba ảnh đã chụp. Bấm **Load more** hai lần. | Đợt đầu có 10 bài. Hai lượt kế tiếp thêm 10 và 3 bài. Nút biến mất ở cuối. [Ảnh HT02](HT02/Report.md#8-kết-quả-sau-bảo-trì). |
| 45 giây | Mở chuông thông báo. Bấm **Mark all as read**, sau đó tải lại trang và mở menu lần nữa. | Số chưa đọc từ 23 về 0. Trạng thái giữ sau khi tải lại. [Ảnh HT03](HT03/Report.md#8-kết-quả-sau-bảo-trì). |
| 30 giây | Cho xem bảng kết quả và thử tạo một bài văn bản bằng tài khoản demo nếu cần. | Dẫn tới kết quả Java và đối chứng lỗi môi trường. [Bảng đối chiếu](Bang-doi-chieu.md). |

## Chuẩn bị trước buổi demo

Trong checkout bảo trì, chọn nhánh tích hợp. Khởi động container `soulspace-sm-ht-pg`, dùng database `ss_pm_r2_live` đã được thiết lập và đưa thông báo mẫu về trạng thái đầu. Thông tin đăng nhập được giữ ở `sm/workspace/runtime/recheck/fixture-identity.json` trên máy chạy demo.

```powershell
git -C sm/workspace/checkout switch codex/perfective-integration
docker start soulspace-sm-ht-pg
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    docker exec soulspace-sm-ht-pg pg_isready -U maintenance -d ss_pm_r2_live
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 1
}
if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL demo chưa sẵn sàng.' }
$env:SS_PM_LIVE_DB = 'ss_pm_r2_live'
$env:SS_PM_RUN_DIR = (Resolve-Path sm/workspace/runtime/recheck).Path
python sm/workspace/fixture.py reset
if ($LASTEXITCODE -ne 0) { throw 'Chưa đặt lại được dữ liệu demo.' }
& ./sm/workspace/backend.ps1
```

Từ phiên PowerShell thứ hai, vào `sm/workspace/checkout/frontend` và chạy Vite với `node node_modules/vite/bin/vite.js --config ../../vite-maintenance.config.mjs --host 127.0.0.1 --port 15173 --strictPort`. Nếu không có ứng dụng đang chạy tại buổi trình bày, dùng các ảnh và bảng kiểm thử đã lưu theo liên kết trên.

