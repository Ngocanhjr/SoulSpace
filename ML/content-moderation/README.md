# Mô hình kiểm duyệt trên admin local

Tab **Thử mô hình Hugging Face** trong **Quản lý mô hình** nạp checkpoint Hugging Face để thử dự đoán local. Tab này dùng dịch vụ thử nghiệm riêng trên cổng 8013. Đăng nhập admin và các tab có sẵn vẫn dùng Spring Boot.

## Chuẩn bị

Dùng Python 3.12 và một bản JDK 64-bit. Trên Windows, đặt `JAVA_HOME` trỏ vào thư mục JDK nếu môi trường chưa nhận Java.

Từ thư mục gốc của repo, mở PowerShell và chạy:

```powershell
Set-Location ML/content-moderation
python -m venv .venv
& ./.venv/Scripts/python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6,<3"
& ./.venv/Scripts/python.exe -m pip install -r requirements-demo.txt
& ./.venv/Scripts/python.exe install_models.py
& ./.venv/Scripts/python.exe -c "from catalog import SEGMENTER_DIR; from py_vncorenlp import download_model; SEGMENTER_DIR.mkdir(exist_ok=True); download_model(save_dir=str(SEGMENTER_DIR))"
& ./.venv/Scripts/python.exe -m uvicorn main:app --host 127.0.0.1 --port 8013
```

Trong PowerShell khác, từ thư mục gốc chạy:

```powershell
Set-Location frontend-admin
npm install
$env:SOULSPACE_LOCAL_MODERATION = '1'
npm run dev
```

Khởi động backend và đăng nhập [admin local](http://127.0.0.1:5174/). Vào **Quản lý mô hình** → **Thử mô hình Hugging Face**. Checkpoint trong thư mục `models/` được tải theo revision đã chốt trong `catalog.py`.
