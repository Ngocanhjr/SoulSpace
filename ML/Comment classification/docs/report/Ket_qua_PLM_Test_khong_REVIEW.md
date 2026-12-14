# Kết quả PLM trên tập test

Tính lại trên cùng 6.680 bình luận test theo đúng thứ tự. Mỗi mẫu nhận một nhãn `CLEAN`, `OFFENSIVE` hoặc `HATE`. Các chỉ số macro lấy trung bình đều ba lớp và bỏ qua ngưỡng `REVIEW`.

| Model | Configuration | Accuracy | Macro Precision | Macro Recall | Macro F1 | Train time (s) | Test inference (s) | Inference (ms/sample) | Dataset |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| PhoBERT-v2 | Baseline | 0.8243 | 0.5985 | 0.7165 | 0.6394 | 348.89 | 8.13 | 1.22 | Crawl |
| ViDeBERTa-base | Baseline | 0.7750 | 0.3837 | 0.4388 | 0.4057 | 709.55 | 16.40 | 2.46 | Crawl |
| ViDeBERTa-base | Bổ sung VnCoreNLP | 0.7960 | 0.3642 | 0.3759 | 0.3681 | 686.79 | 18.37 | 2.75 | Crawl |
| viSocial-T5-base | Baseline | 0.8374 | 0.6241 | 0.7323 | 0.6599 | 5965.89 | 198.15 | 29.66 | Crawl |
| viSocial-T5-advance | Weighted CE | 0.8238 | 0.6075 | 0.7471 | 0.6536 | 6754.12 | 197.40 | 29.55 | Crawl Clean |
| viSocial-T5-advance | Weighted CE + LA | 0.8380 | 0.6280 | 0.7332 | 0.6629 |  |  |  | Crawl Clean |
| viSocial-T5-advance-tune | Optuna | 0.8222 | 0.6066 | 0.7480 | 0.6530 | 6864.17 | 197.00 | 29.49 | Crawl Clean |
| viSocial-T5-advance-tune | Optuna + LA | 0.8249 | 0.6086 | 0.7404 | 0.6527 |  |  |  | Crawl Clean |
| viSocial-T5-HACL | HACL | 0.8090 | 0.5953 | 0.7468 | 0.6403 | 7161.85 | 204.30 | 30.58 | Crawl Clean |
| viSocial-T5-HACL | HACL + LA | 0.7868 | 0.5778 | 0.7465 | 0.6225 |  |  |  | Crawl Clean |

- Thời gian train lấy từ `trainer_state.json` cho các baseline và từ `metrics.json` cho các run viSocial-T5 Advanced, Tuned và HACL. Thời gian suy luận lấy từ log test của từng run.
- Các ô thời gian của Logit Adjustment để trống vì chưa có phép đo riêng cho bước này.
- HACL + LA dùng cột `Adjusted Label` trong `logit_adjustment-Visocial_hacl.zip`. Toàn bộ 6.680 nhãn đã đối chiếu khớp với lần tính trước từ xác suất HACL.
- Các dòng Crawl và Crawl Clean có cùng tập test nhưng khác tập train và validation. Hai dòng Weighted CE dùng cùng run Clean để đối chiếu ảnh hưởng của Logit Adjustment.
