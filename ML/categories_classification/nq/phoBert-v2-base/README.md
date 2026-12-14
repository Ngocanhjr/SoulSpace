# PhoBERT phân loại chủ đề

Hai file có cùng code: `train_phobert.ipynb` mở trên Colab; `train_phobert.py` chia cell bằng `# %%`. Có 29 cell, mỗi cell không quá 30 dòng code/comment. Chỉ dùng PhoBERT.

## Chạy

1. Upload notebook lên Colab, chọn **Runtime → Change runtime type → T4 GPU**.
2. Ở cell 03, sửa `DATASET_PATH` và `OUTPUT_ROOT`. Đường dẫn Drive mặc định dùng thư mục bạn đã cung cấp. Upload chính file `ML/categories_classification/3_final/tongHopNhan_final.csv` vào đường dẫn dataset đó.
3. Chạy từ trên xuống. Nếu cell cài thư viện yêu cầu restart, restart session rồi Run all lại.
4. Cấu hình train nằm trong cell 04. Batch mặc định 16; nếu hết VRAM giảm xuống 8 hoặc 4.

Chạy local dùng đúng CSV `D:\a-student\3-SoulSpace\ML\categories_classification\3_final\tongHopNhan_final.csv`; nếu dùng CPU phải đổi `REQUIRE_GPU=False` và chấp nhận tốc độ chậm hơn.

## Dữ liệu

Dữ liệu đã sạch nên chỉ đọc ba cột `id`, `content`, `labels`, chuẩn hóa Unicode/khoảng trắng và tách từ bằng underthesea theo yêu cầu PhoBERT. Không lọc lại dòng, đổi nhãn hoặc xuất một bản dataset làm sạch khác. Kiểm tra tên nhãn để tránh mã hóa sai cấu hình.

Chia khoảng 80% train, 10% validation, 10% test theo phân bố đa nhãn; dùng seed 42. `split_ids.csv` ghi bài nào thuộc tập nào. PhoBERT nhận tối đa 256 token; bài dài sẽ bị cắt phần cuối. Cell 10 in thống kê trên mẫu tối đa 300 bài train.

## Lưu model theo epoch

```text
OUTPUT_ROOT/
  phobert_epoch_01_20261118_080000_ab12cd34/
  phobert_epoch_02_20261118_082000_ab12cd34/
  phobert_epoch_03_20261118_084000_ab12cd34/
  ket_qua_20261118_075000_ab12cd34/
```

Ngày giờ theo Việt Nam. Mã cuối tên giúp phân biệt các lần chạy. **Không ghi đè model, không backup, không xóa folder cũ.** Mỗi epoch hoàn tất đều được lưu trước đánh giá validation, kể cả điểm thấp. Runtime bị tắt giữa epoch chỉ giữ được các epoch đã lưu hoàn tất; nếu bị tắt đúng lúc đang ghi, folder đang ghi có thể chưa đầy đủ.

Mỗi folder epoch có:

- Trọng số model, config và tokenizer của PhoBERT.
- `metadata.json`: thứ tự 15 nhãn, ngưỡng dự đoán, số epoch, giới hạn token.
- `validation_metrics.json`: loss train/validation và F1 của epoch sau khi đánh giá hoàn tất.
- `predict.py`: nạp model, nhận bài viết và trả về nhãn/xác suất; không train lại khi import.
- `requirements.txt`: phiên bản thư viện cần cho dự đoán.

Tất cả epoch dùng được để dự đoán. Ngưỡng ban đầu là 0.5. Epoch có validation macro-F1 cao nhất được chọn để chỉnh ngưỡng bằng validation rồi đánh giá test. Chỉ ngưỡng của epoch được chọn được cập nhật; các epoch khác vẫn giữ 0.5. `selected_model.json` chỉ đến folder được chọn, không tạo thêm bản sao model. Có thể thay `selected_folder` ở cell 21 nếu muốn tự chọn epoch khác.

Folder `ket_qua_...` lưu `config.json`, `history.csv` (kèm `epoch_time_sec`), `split_ids.csv`, `label_distribution.csv`, ngưỡng, chỉ số test đồng nhất (`test_metrics.json` gồm `model_name`, `macro_f1`, `micro_f1`, `samples_f1`, `samples_jaccard_accuracy`, `exact_match_accuracy`, `hamming_loss`, `total_train_time_sec`, `eval_test_time_sec`), dự đoán từng bài và các hình:

- `training_loss.png`: train loss và validation loss.
- `validation_f1.png`: micro-F1/macro-F1 validation theo epoch.
- `confusion_matrices.png`: 15 bảng có/không, mỗi nhãn một bảng.
- `per_label_scores.png`: precision/recall/F1 từng nhãn.
- `confusion_pairs_heatmap.png`: 15×15; hàng là nhãn đúng bị thiếu, cột là nhãn sai được thêm trong cùng bài.

Đoán đúng cả `hoc_tap` và `cong_viec` không tính là cặp nhầm. Một bài thiếu nhiều nhãn và dư nhiều nhãn tạo nhiều cặp; đây là lỗi cùng xuất hiện. Lỗi chỉ thiếu hoặc chỉ dư nằm trong FN/FP và `test_predictions.csv`, không tạo cặp trên heatmap.

## Đưa vào web

Copy cả folder epoch bạn chọn. Cài `requirements.txt`, rồi nạp `TopicClassifier` từ `predict.py` một lần lúc backend khởi động:

```python
from predict import TopicClassifier
classifier = TopicClassifier("models/phobert_epoch_03_...")
result = classifier.predict("Mình muốn tìm việc làm thêm khi còn học đại học.")[0]
```

Model đã xuất nạp offline được. Gói này phục vụ dự đoán, không lưu trạng thái optimizer để tiếp tục chính xác phiên train đang dở.

## Kiểm tra code

```text
python -m unittest discover -s ML/categories_classification/nq/phoBert-v2-base -p test_phobert.py -v
```

Đã qua 4 kiểm thử và chạy đủ 29 cell trên 300 bài tổng hợp với một RoBERTa rất nhỏ tạo tại chỗ, dùng bộ tách từ thật. Đã kiểm tra tạo đủ 3 folder epoch, nạp dự đoán từ cả 3 folder, xuất đủ 5 hình và đối chiếu xác suất giữa model đánh giá với file dự đoán xuất ra.

Chưa huấn luyện đầy đủ PhoBERT trên T4 để đo thời gian hoặc chất lượng trên dataset này. Các thông số là cấu hình bắt đầu để thử, không phải cam kết chất lượng.
