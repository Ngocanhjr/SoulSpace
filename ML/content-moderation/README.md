# Mô hình kiểm duyệt trên admin local

Trang **Mô hình kiểm duyệt** nạp checkpoint đã tải từ Hugging Face và chạy dự đoán trên máy local. Cấu hình này dùng để chọn và thử mô hình trong admin của nhánh `admin/loadmodel`.

## Chuẩn bị

Dùng Python 3.12 và một bản JDK 64-bit. Trên Windows, đặt `JAVA_HOME` trỏ vào thư mục JDK nếu môi trường chưa nhận Java.

Từ thư mục gốc của repo, mở PowerShell và chạy:

```powershell
Set-Location ML/content-moderation
python -m venv .venv
& ./.venv/Scripts/python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.6,<3"
& ./.venv/Scripts/python.exe -m pip install -r requirements.txt
& ./.venv/Scripts/python.exe install_models.py
& ./.venv/Scripts/python.exe -c "from catalog import SEGMENTER_DIR; from py_vncorenlp import download_model; SEGMENTER_DIR.mkdir(exist_ok=True); download_model(save_dir=str(SEGMENTER_DIR))"
& ./.venv/Scripts/python.exe -m uvicorn main:app --host 127.0.0.1 --port 8012
```

Trong PowerShell khác, từ thư mục gốc chạy:

```powershell
Set-Location frontend-admin
npm install
$env:SOULSPACE_LOCAL_MODERATION = '1'
npm run dev
```

Mở [admin local](http://127.0.0.1:8443/) và chọn **Mô hình kiểm duyệt**. Checkpoint sử dụng dưới thư mục `models/` được tải theo revision đã chốt trong `catalog.py`.
