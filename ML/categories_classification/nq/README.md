# Train phân loại 15 chủ đề SoulSpace

Mỗi model có **hai file cùng code**: `.ipynb` để mở trên Colab và `.py` có dấu `# %%` để chia cell, copy/paste hoặc chạy bằng Python. Mỗi notebook độc lập, không cần upload code của hai model còn lại.

| Model | Notebook Colab | Python | Phần cứng |
|---|---|---|---|
| TF-IDF + Logistic Regression | `train_tfidf_logreg.ipynb` | `train_tfidf_logreg.py` | CPU |
| fastText supervised OVA | `train_fasttext.ipynb` | `train_fasttext.py` | CPU |
| PhoBERT-base-v2 | `train_phobert.ipynb` | `train_phobert.py` | Nên dùng T4 GPU |

## Chạy trên Colab

1. Upload `tongHopNhan_final.csv` vào thư mục dataset trên Google Drive. Nếu có, upload thêm `chatweb-40k.csv` để khôi phục các bài bị lỗi nội dung. Không cần upload toàn bộ repo.
2. Vào Colab → **File → Upload notebook**, chọn một file `.ipynb`.
3. Với PhoBERT, vào **Runtime → Change runtime type → T4 GPU**. Hai model còn lại dùng CPU để tiết kiệm GPU.
4. Chạy cell cài thư viện. Nếu thông báo một thư viện đã nạp bị đổi phiên bản, chọn **Runtime → Restart session**, sau đó chạy lại từ đầu. fastText luôn dự đoán theo batch (kể cả chỉ một bài) để tương thích NumPy 2.
5. Ở **cell 03**, sửa đúng ba dòng có comment `THAY ĐỔI`:

```python
DATASET_PATH = Path("/content/drive/MyDrive/SoulSpace/datasets/tongHopNhan_final.csv")
OUTPUT_ROOT = Path("/content/drive/MyDrive/SoulSpace/training_outputs")
ORIGINAL_CSV_PATH = Path("/content/drive/MyDrive/SoulSpace/datasets/chatweb-40k.csv")
```

Đặt `ORIGINAL_CSV_PATH = None` nếu không có file nguồn. Đường dẫn cần đúng tên thư mục trong Drive của bạn; các đường dẫn trên là ví dụ.

6. Chạy các cell tiếp theo theo thứ tự, hoặc **Runtime → Run all**. Đồng ý kết nối Google Drive khi Colab hỏi. Thư mục output trên Drive giúp giữ kết quả khi runtime kết thúc.
7. Khi muốn thử cấu hình khác, sửa cấu hình rồi chạy lại từ cell tạo thư mục run trở đi; an toàn nhất là **Run all**. Mỗi lần tạo run có ngày giờ và mã riêng, không ghi đè model của lần trước.

Chạy `.py` trên Colab cũng được: upload file rồi chạy `%run /content/train_tfidf_logreg.py` sau khi đã sửa đường dẫn trong file. Trên Windows local, thay đường dẫn bằng `Path(r"D:\3-SoulSpace\...")`; với PhoBERT chạy CPU, đổi `REQUIRE_GPU=False`.

## 17 cell làm gì?

1. Giới thiệu mục tiêu và cách chạy.
2. Cài thư viện.
3. Kết nối Drive, chọn đường dẫn và siêu tham số.
4. Đặt seed, tạo thư mục run, lưu cấu hình và phiên bản thư viện.
5. Đọc, khôi phục và làm sạch dữ liệu.
6. Mã hóa nhãn, chia khoảng 80% train / 10% validation / 10% test theo phân bố đa nhãn.
7. Định nghĩa loss, chọn ngưỡng và cách đếm lỗi.
8. Chuẩn bị file dự đoán độc lập để xuất cùng model cho web.
9. Chuẩn bị TF-IDF / dữ liệu fastText / token và GPU PhoBERT.
10. Train, theo dõi validation, lưu model.
11. Vẽ train loss, validation loss và validation F1.
12. Nạp best và chọn ngưỡng từng nhãn trên validation.
13. Đánh giá test, lưu chỉ số và dự đoán từng bài.
14. Vẽ confusion matrix và precision/recall/F1 từng nhãn.
15. Vẽ heatmap cặp nhãn bị bỏ/gán dư và bảng xếp hạng.
16. Nạp model từ file xuất, thử bài mới, đối chiếu dự đoán với code đánh giá.
17. In vị trí kết quả và hướng dẫn tải hình/model.

## Cách chuẩn bị dữ liệu và đánh giá

- Chỉ `content` làm đầu vào, `labels` làm đích; không đưa nhãn nguồn hay `id` vào đặc trưng.
- Nội dung lỗi như `#NAME?` được khôi phục theo `id` từ file gốc nếu có; nhãn final giữ nguyên. Không tự gán lại nhãn. Nếu không khôi phục được thì loại và ghi vào `dropped_rows.csv`.
- Dữ liệu trùng nội dung và cùng bộ nhãn giữ một bản. Nội dung giống nhau nhưng bộ nhãn mâu thuẫn được loại cả nhóm để kiểm tra bằng tay. Nhãn ngoài 15 chủ đề hoặc id trùng gây lỗi rõ ràng để tránh âm thầm train sai.
- Giữ dấu tiếng Việt, từ phủ định, emoji, dấu câu. Không tự xóa stopword. Word/char TF-IDF giúp với cụm từ và lỗi gõ; PhoBERT dùng `underthesea` để tách từ.
- Dùng cùng dữ liệu, thứ tự nhãn và seed cho cả ba model để có cùng các bài trong từng tập. Chia đa nhãn giữ phân bố từng nhãn gần tương đương, không bảo đảm mọi tổ hợp nhãn có ở mọi tập.
- **TF-IDF chỉ fit train.** Chọn checkpoint theo **validation macro-F1 tại ngưỡng 0.5**. Chỉnh ngưỡng riêng từng nhãn bằng validation, không dùng test để điều chỉnh model.
- Micro-F1 tổng hợp quyết định trên toàn bộ nhãn; macro-F1 coi các nhãn quan trọng như nhau. Exact-match accuracy yêu cầu đúng toàn bộ bộ nhãn của từng bài, nên thường thấp hơn F1.
- Không ép model chọn ít nhất một nhãn. Bài mới ngoài 15 chủ đề có thể trả về danh sách rỗng.
- Sau khi xem test, nếu bạn liên tục sửa cấu hình để tối ưu test thì test trở thành validation. Khi đó cần một tập đánh giá mới, tốt nhất được người kiểm tra nhãn độc lập.

## Những lưu ý riêng cho từng model

**Logistic Regression:** có 15 bộ phân loại nhị phân. Dùng SAGA `warm_start=True`, mỗi lượt `max_iter=1` để ghi loss giữa các lượt; warm-start giữ hệ số, không giữ toàn bộ trạng thái tối ưu. Vì vậy các lượt này không giống hoàn toàn gọi `fit(max_iter=30)` một lần. Loss được tính từ xác suất thực tế trên train/validation, không cộng phần regularization.

**fastText:** dùng `loss="ova"` cho đa nhãn. API Python không có `partial_fit` để tiếp tục từng epoch. Notebook train các model độc lập có ngân sách `[1, 3, 5, 10, 15, 20]` epoch, lưu **tất cả** trong `candidates/`, rồi vẽ loss thật của từng model. Trên hình ghi rõ đây là các lần train độc lập, không phải log liên tục của một lần train. Tổng chi phí bằng tổng các ngân sách. Có thể giảm danh sách để chạy thử nhanh. Đa luồng có sai khác nhỏ giữa các run; đặt `thread=1` để tăng khả năng lặp lại.

**PhoBERT:** dùng `vinai/phobert-base-v2`, tối đa 256 token; bài dài bị cắt phần cuối. `truncation_audit.json` ghi kiểm tra trên tối đa 300 bài train để bạn thấy mức độ cắt. Batch mặc định 16, tích lũy gradient 2, learning rate `2e-5`, tối đa 5 epoch, early stopping 2 epoch. Nếu hết VRAM, giảm `BATCH_SIZE` xuống 8 hoặc 4. Train loss được lấy từ các batch có dropout trong epoch; validation loss được tính ở chế độ eval cuối epoch. Các giá trị loss giữa những kiến trúc có thể có đặc tính khác nhau; dùng cùng test F1 để so model. Xem [model card và giấy phép](https://huggingface.co/vinai/phobert-base-v2) trước khi phân phối model cho ứng dụng.

## Kết quả lưu ở đâu?

```text
OUTPUT_ROOT/
  ten_model/
    20261117_153000_ab12cd34/   # Mỗi lần chạy một thư mục mới
      best/                   # Được chọn bằng validation, ngưỡng đã chỉnh
        model.joblib          # Hoặc model.bin; hoặc các file HF với PhoBERT
        metadata.json         # Thứ tự 15 nhãn, ngưỡng, tiền xử lý, cấu hình
        predict.py            # Nạp và dự đoán cho web, không chạy lại training
        requirements.txt
      last/                   # Model sau lượt train cuối, ngưỡng mặc định 0.5
      candidates/             # Riêng fastText: giữ tất cả model đã train
      run_config.json
      environment.txt
      status.json
      data_summary.json
      restored_rows.csv
      dropped_rows.csv
      cleaned_dataset.csv
      split_train.csv
      split_validation.csv
      split_test.csv
      label_distribution.csv
      history.csv
      training_curves.png
      thresholds.csv
      test_metrics.json
      per_label_metrics.csv
      per_label_scores.png
      confusion_matrices.png
      confusion_pairs_heatmap.png
      confusion_pairs.csv
      top_confused_pairs.csv
      test_predictions.csv
      test_arrays.npz
```

Model được lưu **trước** bước đánh giá/plot, kể cả F1 thấp. `last/` được lưu sau mỗi lượt/epoch hoàn tất, `best/` được cập nhật khi validation cải thiện. Gói mới được ghi đầy đủ vào thư mục tạm trước khi thay gói cũ; cần đủ dung lượng cho cả hai trong lúc lưu. Nếu runtime dừng đúng lúc đổi tên thư mục, checkpoint trước đó vẫn có trong thư mục ẩn đuôi `.previous` bên cạnh; có thể đổi tên nó lại thành `last`/`best`. Thư mục của run cũ giữ nguyên. `status.json` phân biệt đang chuẩn bị, train xong, bị ngắt và hoàn tất đánh giá. Nếu đánh giá bị lỗi, model đã lưu vẫn còn, không cần train lại để lấy nó.

Khi ngắt mềm PhoBERT bằng Ctrl+C, code cố lưu trọng số hiện tại nếu đã có cập nhật. Khi Colab tắt cưỡng bức hoặc mất kết nối đúng lúc đang ghi file, Python không thể bảo đảm chạy lệnh lưu: chỉ checkpoint đã ghi xong mới được bảo toàn. Các gói xuất phục vụ dự đoán, **không bao gồm đầy đủ trạng thái optimizer để tiếp tục chính xác phiên train cũ**. Lưu vào Drive chậm hơn ổ đĩa runtime, nhưng giữ được kết quả sau phiên Colab.

## Đọc các hình

- `training_curves.png`: train/validation loss và F1 validation. Loss train tiếp tục giảm nhưng val loss tăng có thể là dấu hiệu overfit; đối chiếu thêm F1.
- `confusion_matrices.png`: 15 bảng 2×2. **TP** gán đúng có nhãn; **TN** đúng không có; **FP** gán dư; **FN** bỏ sót. Không so độ đậm giữa các bảng vì mỗi bảng có thang màu riêng; đọc con số.
- `per_label_scores.png`: nhìn nhãn nào precision/recall/F1 thấp. Precision thấp thường gán dư; recall thấp thường bỏ sót.
- `confusion_pairs_heatmap.png`: hàng là nhãn thật bị bỏ; cột là nhãn model gán dư **trong cùng bài**. Ví dụ thật `hoc_tap|cong_viec`, đoán `cong_viec|tai_chinh` chỉ tăng ô `hoc_tap → tai_chinh`. Đoán đúng cả hai không tăng ô nào. Một bài thiếu nhiều nhãn và dư nhiều nhãn đóng góp cho nhiều cặp; tổng số cặp có thể lớn hơn số bài sai. Đây là thống kê lỗi cùng xuất hiện, không khẳng định quan hệ thay thế duy nhất. Bài chỉ thiếu hoặc chỉ dư không hiện trên heatmap, nhưng vẫn có trong FN/FP và CSV.
- `top_confused_pairs.csv`: các cặp có số đếm lớn nhất, mở bằng bảng tính để lọc.
- `test_predictions.csv`: có `id`, nội dung, nhãn thật, nhãn đoán, nhãn thiếu, nhãn dư và xác suất từng nhãn; dùng để đọc lại bài cụ thể.

## Đưa model vào web

Copy **toàn bộ** `best/` hoặc `last/` của run bạn chọn sang backend. Giữ nguyên thứ tự nhãn/ngưỡng trong `metadata.json`. Cài `requirements.txt` trong gói model: file này pin phiên bản thư viện dự đoán thực tế để tương thích model đã serialize; `environment.txt` ở thư mục run ghi thêm toàn bộ môi trường train. Với fastText, requirements tự chọn wheel trên Windows và bản gốc trên Linux. PhoBERT yêu cầu PyTorch từ 2.6 để tải an toàn checkpoint gốc dạng `.bin` qua Transformers.

Ví dụ sau khi chép `predict.py` vào backend và đặt các file model trong `models/topics/`:

```python
from predict import TopicClassifier

classifier = TopicClassifier("models/topics")  # Nạp MỘT LẦN lúc server khởi động.
result = classifier.predict("Mình muốn tìm việc làm thêm khi còn học đại học.")[0]
print(result["labels"])
print(result["scores"])
```

Các file `joblib` chỉ nên nạp từ model bạn tin cậy. PhoBERT đã xuất có thể nạp offline; gói phải bao gồm tokenizer, config và trọng số. Ví dụ này là phần dự đoán để tích hợp vào API hiện có, chưa tự tạo API hoặc sửa web của dự án.

## Kiểm chứng và nguồn tham khảo

Chạy kiểm thử logic và notebook từ thư mục gốc repo:

```bash
python -m unittest discover -s ML/categories_classification/nq/tests -v
```

Kiểm thử có các ca đoán đúng nhiều nhãn, lỗi thiếu/dư, số đếm trên 127 bài, khôi phục nội dung giữ nhãn final, loại trùng mâu thuẫn, nhãn lạ, SAGA không lặp mãi cùng mẫu, ghi checkpoint thất bại giữ bản cũ, heatmap toàn 0 và tính đồng nhất code `.py`/`.ipynb`.

Đã chạy smoke test 300 bài tổng hợp cho cả ba notebook qua đủ bước train → lưu → đánh giá → nạp lại dự đoán. fastText được kiểm tra với NumPy 2.4.6. Luồng PhoBERT được kiểm tra bằng một RoBERTa tí hon tạo tại chỗ cùng bộ tách từ thật; chưa tải và fine-tune đầy đủ PhoBERT trên T4. Điểm từ dữ liệu tổng hợp không đại diện chất lượng trên CSV SoulSpace.

Nguồn API: [scikit-learn LogisticRegression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html), [iterative-stratification](https://github.com/trent-b/iterative-stratification), [fastText](https://fasttext.cc/docs/en/supervised-tutorial.html), [PhoBERT](https://huggingface.co/vinai/phobert-base-v2), [RoBERTa](https://huggingface.co/docs/transformers/model_doc/roberta).

Các siêu tham số là điểm khởi đầu để thử trên dữ liệu này, chưa phải cấu hình đã được chứng minh tốt nhất bằng huấn luyện toàn bộ 40k bài.
