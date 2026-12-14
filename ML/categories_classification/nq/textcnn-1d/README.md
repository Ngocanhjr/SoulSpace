# TextCNN 1D (CNN 1D) phân loại 15 chủ đề

Hai file có cùng code: `train_textcnn.ipynb` mở trên Colab; `train_textcnn.py` chia cell bằng `# %%`. Cấu trúc 29 cell, chia tập, cơ chế lưu từng epoch và bộ chỉ số đánh giá đồng nhất với `phoBert-v2-base` và `bilstm`.

## Kiến trúc và siêu tham số

- **Tách từ & Từ điển:** tách từ tiếng Việt bằng `underthesea` (`word_tokenize`), hạ chữ thường, xây từ điển **chỉ trên tập train** (`MAX_VOCAB_SIZE = 30000`, `MIN_FREQ = 2`).
- **Kiến trúc TextCNN 1D:** `Embedding(200)` → `Dropout(0.3)` → 4 nhánh `Conv1d` song song với `kernel_sizes = [2, 3, 4, 5]`, mỗi nhánh `128` bộ lọc (`BatchNorm1d` + `ReLU` + Global Max Pooling có mask padding) → `Dropout(0.5)` → `Linear(512, 15)` + `BCEWithLogitsLoss`.
- **Huấn luyện:** `SEED = 42`, `MAX_LENGTH = 256`, `BATCH_SIZE = 64`, `LEARNING_RATE = 1e-3`, `AdamW` (`weight_decay = 1e-4`), `ReduceLROnPlateau`, `MAX_EPOCHS = 15`, `PATIENCE = 3`.

## Chạy trên Colab / Local

1. Upload `train_textcnn.ipynb` lên Colab (nên chọn **T4 GPU**, CPU vẫn chạy được).
2. Kiểm tra `DATASET_PATH` và `OUTPUT_ROOT` ở cell 03 (mặc định lưu vào `.../8-soulSpace/textcnn/output-textcnn` trên Drive).
3. Chạy từ trên xuống (hoặc **Run all**).

## Thư mục đầu ra

```text
OUTPUT_ROOT/
  textcnn_epoch_01_20261211_150000_ab12cd34/
  textcnn_epoch_02_20261211_150100_ab12cd34/
  ...
  ket_qua_20261211_145900_ab12cd34/
```

- Mỗi folder epoch lưu đủ `model.pt`, `vocab.json`, `metadata.json`, `validation_metrics.json`, `predict.py` và `requirements.txt`.
- Folder `ket_qua_...` lưu `config.json`, `history.csv` (kèm `epoch_time_sec`), `split_ids.csv`, `label_distribution.csv`, `thresholds.csv`, `test_metrics.json`, `per_label_metrics.csv`, `test_predictions.csv`, `test_arrays.npz` và 5 biểu đồ (`training_loss.png`, `validation_f1.png`, `confusion_matrices.png`, `per_label_scores.png`, `confusion_pairs_heatmap.png`).

## Đưa vào web

```python
from predict import TopicClassifier
classifier = TopicClassifier("models/textcnn_epoch_08_...")
result = classifier.predict("Mình muốn tìm việc làm thêm khi còn học đại học.")[0]
```

## Kiểm tra code

```text
python -m unittest discover -s ML/categories_classification/nq/textcnn-1d -p test_textcnn.py -v
```
