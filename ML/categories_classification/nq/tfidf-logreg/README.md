# TF-IDF + Logistic Regression (One-vs-Rest) phân loại 15 chủ đề

Hai file có cùng code: `train_tfidf_logreg.ipynb` mở trên Colab (chỉ cần CPU); `train_tfidf_logreg.py` chia 12 cell gọn gàng bằng `# %%`. Đồng bộ 100% cách chia tập (`SEED = 42`, `80/10/10`), cơ chế lưu từng epoch, 8 chỉ số đánh giá và 5 biểu đồ với `phoBert-v2-base`, `visobert`, `bilstm` và `textcnn-1d`.

## Đặc trưng và siêu tham số

- **Đặc trưng (`FeatureUnion`, chỉ fit trên tập train):**
  - `Word TF-IDF`: `ngram_range=(1, 2)`, `min_df=2`, `max_features=80,000`, `sublinear_tf=True`.
  - `Char TF-IDF (char_wb)`: `ngram_range=(3, 5)`, `min_df=3`, `max_features=60,000`, `sublinear_tf=True`.
- **Mô hình:** 15 bộ `LogisticRegression(solver="saga", C=4.0, warm_start=True)` độc lập (One-vs-Rest), chạy `MAX_EPOCHS = 5` (`ITERS_PER_EPOCH = 2`), `PATIENCE = 3`.
- **Ưu điểm:** Không cần GPU, không cần `underthesea`, chạy trọn vẹn ~40.000 bài trong dưới 1–2 phút trên CPU.

## Chạy trên Colab

1. Upload `train_tfidf_logreg.ipynb` lên Colab (chọn **CPU** là đủ để tiết kiệm GPU).
2. Sửa `DATASET_PATH` và `OUTPUT_ROOT` ở cell 02 theo Drive của bạn.
3. Chạy từ trên xuống (hoặc **Run all**).

## Kiểm tra code

```text
python -m unittest discover -s ML/categories_classification/nq/tfidf-logreg -p test_tfidf_logreg.py -v
```
