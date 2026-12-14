# ViSoBERT (`uitnlp/visobert`) phân loại 15 chủ đề

Hai file có cùng code: `train_visobert.ipynb` mở trên Colab; `train_visobert.py` chia cell bằng `# %%`. Rút gọn còn **12 cell** gọn gàng, vẫn giữ nguyên 100% cách chia tập (`SEED = 42`, `80/10/10`), cơ chế lưu từng epoch, 8 chỉ số đánh giá và 5 biểu đồ đồng nhất với `phoBert-v2-base`, `bilstm` và `textcnn-1d`.

## Điểm khác biệt với PhoBERT-v2-base

- **Mô hình:** `uitnlp/visobert` (phiên bản chính thức duy nhất của UITNLP, EMNLP 2023; ~97M tham số, mở công khai trên Hugging Face, **không cần HF Token**).
- **Tiền xử lý:** dùng tokenizer SentencePiece trực tiếp trên văn bản tiếng Việt mạng xã hội (chỉ chuẩn hóa Unicode NFC và khoảng trắng, **không cần tách từ `underthesea`**).
- **Siêu tham số mặc định:** `SEED = 42`, `MAX_LENGTH = 256`, `BATCH_SIZE = 16`, `GRADIENT_ACCUMULATION = 2` (eff = 32), `LEARNING_RATE = 2e-5`, `MAX_EPOCHS = 5`, `PATIENCE = 2`, `FP16`.

## Chạy trên Colab

1. Upload `train_visobert.ipynb` lên Colab, chọn **Runtime → Change runtime type → T4 GPU** (hoặc **L4 GPU**).
2. Sửa `DATASET_PATH` và `OUTPUT_ROOT` ở cell 03 theo Google Drive của bạn.
3. Chạy từ trên xuống (hoặc **Run all**).

## Thư mục đầu ra

```text
OUTPUT_ROOT/
  visobert_epoch_01_20261213_225000_ab12cd34/
  visobert_epoch_02_20261213_225300_ab12cd34/
  ...
  ket_qua_20261213_224900_ab12cd34/
```

- Mỗi folder epoch lưu đủ trọng số `model.safetensors`, `config.json`, tokenizer SentencePiece, `metadata.json`, `validation_metrics.json`, `predict.py` và `requirements.txt`.
- Folder `ket_qua_...` lưu `config.json`, `history.csv`, `split_ids.csv`, `label_distribution.csv`, `thresholds.csv`, `test_metrics.json`, `per_label_metrics.csv`, `test_predictions.csv`, `test_arrays.npz` và 5 biểu đồ `.png`.

## Kiểm tra code

```text
python -m unittest discover -s ML/categories_classification/nq/visobert -p test_visobert.py -v
```
