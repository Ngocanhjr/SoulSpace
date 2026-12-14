# SoulSpace Topic Classification

Để khởi động SoulSpace, đăng ký tài khoản và mở trang quản trị, xem [hướng dẫn tổng ở thư mục gốc](../../README.md).

Dịch vụ CPU nhận văn bản tối đa 5.000 ký tự từ Spring Boot. Một tiến trình giữ một model phục vụ dự đoán. Khi Apply, dịch vụ nạp ứng viên vào RAM, chạy một câu tiếng Việt qua toàn bộ pipeline, kiểm tra đủ 15 số hữu hạn rồi mới đổi model. Cần đủ RAM cho model cũ và ứng viên trong thời gian chuyển. Job đã bắt đầu giữ tham chiếu đến model cũ tới khi hoàn tất.

## Cài artifact

Mỗi thư mục dưới `models/` là một bản xuất từ lần fine-tune cụ thể. Có thể đổi thư mục cha qua `TOPIC_MODELS_DIR`. Chạy `git lfs pull` để lấy trọng số thật. Docker build bỏ qua thư mục này. Khi chạy container, mount thư mục ở chế độ chỉ đọc vào `/srv/topics/models`.

| Thư mục | File cần đặt cùng `manifest.json` | Threshold |
|---|---|---|
| `models/bilstm/` | `model.pt` chứa trọng số và vocabulary. Bản ONNX dùng `model.onnx` và `tokenizer.json` | 0.35 |
| `models/phobert_large/` | Trọn thư mục Hugging Face đã fine-tune, gồm config, trọng số và tokenizer. PhoBERT slow thường cần `vocab.txt` và `bpe.codes`. | Lấy đúng ngưỡng trong cấu hình hoặc kết quả validation của checkpoint |
| `models/visobert/` | `best.pt` cùng cấu hình và tokenizer trong `final/` | 0.40 |
| `models/xlm_roberta/` | Trọng số safetensors, cấu hình và tokenizer của EXP02 | 0.60 |

BiLSTM và ViSoBERT đi kèm dùng `format: pytorch` và `runId` khớp với `run_id` trong checkpoint. Service nạp trực tiếp bằng `weights_only=True` trên CPU. BiLSTM dùng `model.pt` vì file này có cả vocabulary. Ngưỡng EXP02 lấy từ `validation_result.json` của lần chạy kết thúc bằng `53665f0e`.

**Xuất Transformer sang safetensors khi cần.** Trong môi trường train, nạp checkpoint tốt đã lưu vào đúng lớp sequence classification. Gọi `model.save_pretrained(destination, safe_serialization=True)` và `tokenizer.save_pretrained(destination)` trên **tokenizer của checkpoint đó**. Cần `config.json`, `model.safetensors` (hoặc `model.safetensors.index.json` và mọi shard trong `weight_map`), `tokenizer_config.json` và tất cả file tokenizer đã xuất. Ví dụ `sentencepiece.bpe.model`, `spm.model`, `vocab.txt` + `bpe.codes`, hoặc `tokenizer.json` cho fast tokenizer. Giữ các file special/added tokens đi kèm. Loader chạy offline và kiểm tra head 15 nhãn cùng kết quả nạp trọng số. Nếu lớp train có head tùy chỉnh khác kiến trúc Hugging Face, cần đối chiếu và chuyển đủ trọng số head trước khi sử dụng.

**Xuất BiLSTM sang ONNX khi cần.** Xuất chính mạng đã restore trọng số thành một ONNX file tự chứa, chạy được bằng ONNX Runtime CPU. Đặt tên đầu vào `input_ids` và tùy chọn `attention_mask`, tensor int32/int64 dạng `[batch, length]`. Một đầu ra `[batch,15]`. Giữ nguyên activation của head. Xuất tokenizer tương thích thư viện Hugging Face Tokenizers ra `tokenizer.json`, gồm bảng token→ID, bộ tách từ, chuẩn hóa, special tokens, OOV, padding và quy tắc như lúc train. Nếu nguồn là Keras/PyTorch hoặc vocabulary rời, chuyển định dạng offline từ checkpoint và vocabulary thật. Đối chiếu token ID và vector đầu ra với code train trên cùng văn bản trước khi Apply. Đổi phần mở rộng file không chuyển định dạng.

**Manifest.** Tạo `manifest.json` UTF-8 tại từng thư mục. Lấy các trường dưới đây từ export, code hoặc metadata của chính lần train. Mẫu bên dưới minh họa cú pháp cho XLM-RoBERTa. Giá trị `maxLength`, loại tokenizer, các bước tiền xử lý, padding và version trong mẫu phải thay theo lần train.

```json
{
  "modelId": "xlm_roberta",
  "version": "training-run-42",
  "labels": ["hoc_tap","cong_viec","tinh_cam","gia_dinh","suc_khoe","cuoc_song","tai_chinh","cong_nghe","giai_tri","the_thao","du_lich","am_thuc","lam_dep","mua_sam","xa_hoi"],
  "threshold": 0.60,
  "output": "logits",
  "maxLength": 128,
  "padding": "max_length",
  "paddingSide": "right",
  "truncationSide": "right",
  "useFast": true,
  "preprocessing": []
}
```

- `modelId` trùng tên thư mục. Mỗi bản thay đổi trọng số, threshold, mapping hoặc preprocessing dùng version mới, tối đa 100 ký tự. Triển khai trọn bộ khi service dừng hoặc cập nhật thư mục atomically. Tránh thay từng file trong lúc Apply.
- `labels[i]` là slug của đầu ra i, theo code tạo target khi train. Nếu config có mapping có nghĩa, service kiểm tra khớp manifest. Nếu config chỉ có `LABEL_0`…`LABEL_14`, cần lấy mapping thật từ encoder hoặc code huấn luyện. Thứ tự mẫu được ghi nhận cho XLM-RoBERTa và ViSoBERT. BiLSTM và PhoBERT-large cần đối chiếu riêng.
- `output` là `logits` cho head Hugging Face. BiLSTM chấp nhận `logits` hoặc `probabilities` nếu graph đã chạy sigmoid. Dịch vụ chọn từng nhãn có xác suất ≥ threshold. Kết quả rỗng hợp lệ.
- `padding` nhận `max_length` hoặc `longest`. `paddingSide`, `truncationSide` nhận `left` hoặc `right`. `maxLength` tính cả special tokens. Với BiLSTM padding cố định, lưu cấu hình pad token và ID vào `tokenizer.json`. `useFast` bắt buộc với Transformer.
- `preprocessing` là danh sách có thứ tự. Các bước hỗ trợ gồm `strip`, `lower`, `nfc`, `collapse_whitespace`, `custom`. Mảng rỗng chuyển văn bản gốc tới tokenizer. Nếu lúc train dùng tách từ tiếng Việt, chuẩn hóa teen code hoặc xử lý riêng, chép hàm gốc vào `preprocess.py` cùng thư mục, cung cấp `def preprocess(text: str) -> str` và đặt `"custom"` đúng vị trí. Đây là mã Python thực thi trong service. Chỉ cài artifact do nhóm quản lý và bổ sung đúng thư viện/tài nguyên preprocessing của lần train vào môi trường. API không cung cấp chức năng upload hay chạy mã do người dùng gửi.

## Khởi động

Từ thư mục `ML/topic-classification`, dùng Python 3.12. Ví dụ PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --index-url https://download.pytorch.org/whl/cpu torch
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8011 --workers 1
```

Hoặc chạy ML Service bằng Docker Compose từ root repository:

```powershell
docker compose --env-file .env.docker up -d topic-classification
```

Spring Boot chạy cùng máy gọi `http://127.0.0.1:8011`. Với hai container, dùng cùng mạng nội bộ và địa chỉ DNS của ML container. Giữ một replica, một Uvicorn worker để mọi request dùng chung con trỏ model. Frontend chỉ gọi API quản trị của Spring Boot. Thư mục trống vẫn khởi động được. Spring Boot giữ model ID/version đã chọn trong PostgreSQL và yêu cầu kích hoạt lại sau restart.

## API nội bộ

| Phương thức | Hợp đồng JSON |
|---|---|
| `GET /health` | `{"status":"UP"}` khi tiến trình sẵn sàng nhận yêu cầu, kể cả chưa có checkpoint |
| `GET /models` | Mảng bốn object gồm `id,name,path,architecture,version,threshold,status,artifactsReady,labels,preprocessing,tokenizer,detail`. `artifactsReady` cho biết bundle đã qua kiểm tra file và manifest |
| `GET /models/active` | Object đang phục vụ hoặc JSON `null` |
| `POST /models/activate` | `{"modelId":"visobert","expectedVersion":"run-42"}`. Có thể bỏ `expectedVersion` khi admin Apply. Thành công trả object `ACTIVE` sau smoke inference |
| `POST /models/deactivate` | Spring gọi nội bộ khi cần khôi phục cấu hình PostgreSQL rỗng. Không có body. Trả 204, lặp lại an toàn, trả 409 nếu đang chuyển model |
| `POST /predict/topics` | `{"modelId":"visobert","modelVersion":"run-42","text":"..."}`. Trả `modelId,modelVersion,threshold,probabilities,selected,inferenceMs`. `probabilities` chứa cả 15 slug |

HTTP 404 cho model ID lạ. HTTP 409 khi xung đột Apply, thiếu artifact hoặc version/active không khớp. HTTP 422 cho input không hợp lệ, 500 khi load/probe/inference lỗi. `NOT_INSTALLED` cho file bắt buộc còn thiếu, `ERROR` cho cấu hình hoặc runtime lỗi, `AVAILABLE` khi inventory đạt kiểm tra file và metadata. `LOADING` xuất hiện khi nạp/probe. Chỉ `ACTIVE` mới phục vụ. Một bản `ERROR` có thể Apply lại sau khi sửa artifact.

## Kiểm thử

```powershell
.\.venv\Scripts\python -m pip install httpx
.\.venv\Scripts\python -B -m unittest discover -s tests -v
```

Test HTTP và model manager dùng predictor trong thư mục tests qua dependency injection. Để xác minh inference thật, cài bundle, Apply qua trang admin, dự đoán câu đã có kết quả tham chiếu từ code train, so sánh đủ 15 xác suất, thứ tự nhãn và kết quả threshold.
