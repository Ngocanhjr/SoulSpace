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
| viSocial-T5-advance-tune | Optuna | 0.8889 | 0.7141 | 0.6932 | 0.7022 | 14321.71 | 196.77 | 29.46 | ViHSD gốc |
| viSocial-T5-advance-tune | Optuna + LA | 0.8819 | 0.6886 | 0.7285 | 0.7070 |  |  |  | ViHSD gốc |

- Thời gian train lấy từ `trainer_state.json` cho các baseline và từ `metrics.json` cho các run viSocial-T5 Advanced, Tuned, HACL và ViHSD gốc. Thời gian suy luận lấy từ log test của từng run.
- Các ô thời gian của Logit Adjustment để trống vì chưa có phép đo riêng cho bước này.
- HACL + LA dùng cột `Adjusted Label` trong `logit_adjustment-Visocial_hacl.zip`. Toàn bộ 6.680 nhãn đã đối chiếu khớp với lần tính trước từ xác suất HACL.
- Crawl, Crawl Clean và ViHSD gốc dùng cùng tập test. Tập train và validation khác nhau. Audit ViHSD gốc ghi nhận 787 khóa văn bản trùng giữa train và test. Run này giữ cách chia gốc.

## F1 từng lớp

| Model | Configuration | Dataset | F1 CLEAN | F1 OFFENSIVE | F1 HATE |
| --- | --- | --- | ---: | ---: | ---: |
| PhoBERT-v2 | Baseline | Crawl | 0.9075 | 0.4213 | 0.5893 |
| ViDeBERTa-base | Baseline | Crawl | 0.8734 | 0.0000 | 0.3438 |
| ViDeBERTa-base | Bổ sung VnCoreNLP | Crawl | 0.8866 | 0.0000 | 0.2177 |
| viSocial-T5-base | Baseline | Crawl | 0.9145 | 0.4657 | 0.5996 |
| viSocial-T5-advance | Weighted CE | Crawl Clean | 0.9049 | 0.4580 | 0.5979 |
| viSocial-T5-advance | Weighted CE + LA | Crawl Clean | 0.9141 | 0.4785 | 0.5962 |
| viSocial-T5-advance-tune | Optuna | Crawl Clean | 0.9038 | 0.4650 | 0.5903 |
| viSocial-T5-advance-tune | Optuna + LA | Crawl Clean | 0.9058 | 0.4671 | 0.5851 |
| viSocial-T5-HACL | HACL | Crawl Clean | 0.8953 | 0.4264 | 0.5994 |
| viSocial-T5-HACL | HACL + LA | Crawl Clean | 0.8779 | 0.4297 | 0.5599 |
| viSocial-T5-advance-tune | Optuna | ViHSD gốc | 0.9457 | 0.4969 | 0.6638 |
| viSocial-T5-advance-tune | Optuna + LA | ViHSD gốc | 0.9427 | 0.5116 | 0.6667 |

## Báo cáo cá nhân cập nhật hằng tuần

| Mục | Nội dung cập nhật |
| --- | --- |
| Bài toán / nhãn | Phân loại đơn nhãn văn bản tiếng Việt để hỗ trợ kiểm duyệt. CLEAN là nội dung thông thường, OFFENSIVE là ngôn từ xúc phạm và HATE là ngôn từ thù ghét theo quy tắc gán nhãn của tập dữ liệu. Các kết quả bên trên đo trên bình luận. |
| Mô hình cá nhân | Chọn viSocial-T5-base làm mô hình chính để trình bày. Đối chiếu Baseline, Weighted CE, Optuna, HACL và Logit Adjustment với PhoBERT-v2 và ViDeBERTa-base. |
| Dataset / nguồn | [Crawl](https://huggingface.co/datasets/duydotpy/comments_classification) và [ViHSD gốc](https://huggingface.co/datasets/uitnlp/vihsd). Crawl Clean dùng NFKC, casefold và bỏ khoảng trắng để tạo khóa so khớp, sau đó loại dòng train và validation trùng test. |
| Số lớp / số mẫu | 3 lớp theo thứ tự CLEAN / OFFENSIVE / HATE. Crawl Clean có train 6.415 / 1.639 / 2.916 và validation 717 / 182 / 325. ViHSD gốc có train 19.886 / 1.606 / 2.556 và validation 2.190 / 212 / 270. Test chung có 5.548 / 444 / 688 mẫu. |
| Train / validation / test | Crawl 11.219 / 1.247 / 6.680. Crawl Clean 10.970 / 1.224 / 6.680. ViHSD gốc 24.048 / 2.672 / 6.680 theo split chính thức. Seed ghi nhận là 42. Báo cáo Macro F1 và F1 từng lớp để phản ánh lệch lớp. |
| Kỹ thuật / tham số | viSocial-T5 dùng max length 256, batch train 2, tích lũy gradient 16, batch hiệu dụng 32 và tối đa 4 epoch. Crawl Clean Weighted CE dùng LR 3e-4 và weight power 0,5. Optuna Crawl Clean chọn weighted CE, LR 1,78e-4, dropout 0,2. Optuna ViHSD gốc chọn CE, LR 9,78e-5, dropout 0,1 và weight decay 0,01. LA chọn bias trên validation. Bảng test dùng argmax. |
| Kết quả / so sánh | Trên Crawl Clean, Weighted CE + LA đạt Macro F1 0,6629. Trên ViHSD gốc, Optuna + LA đạt 0,7070 so với 0,7022 của Optuna. Đọc các điểm ViHSD gốc cùng lưu ý về mẫu trùng giữa train và test. |
| Notebook / source | [Crawl Clean + LA](Visocial/viSocial-T5-base_Advanced_Clean_LogitAdjustment.ipynb), [ViHSD gốc](Visocial/viSocial-T5-base_Advanced_Tuned_ViHSD_Original.ipynb), [HACL](Visocial/viSocial-T5-base_HACL_LA_Clean_Threshold70.ipynb) và [script tính test](tinh_ket_qua_plm.py). |
| Hình / minh chứng | [Biểu đồ baseline](Bieu_do_baseline_Macro_F1.png) và [sơ đồ kiến trúc](SoulSpace_System_Architecture_EN.png). Các ZIP LA chứa ma trận nhầm lẫn và dự đoán từng mẫu. |
| Việc tiếp theo | Chạy lại ViHSD với quy trình loại mẫu trùng và kiểm tra mô hình trên một tập đánh giá độc lập. Theo dõi riêng F1 của OFFENSIVE và HATE. |
| Vai trò bổ sung | Đề xuất hỗ trợ tích hợp inference và kiểm tra demo web. Phân công chính thức chờ nhóm xác nhận. |
