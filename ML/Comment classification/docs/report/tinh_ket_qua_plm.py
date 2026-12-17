"""Tính điểm phân loại từ dự đoán test đã lưu và xuất bảng Markdown."""

import csv
import io
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile


LABELS = ("CLEAN", "OFFENSIVE", "HATE")
REPORT_NAME = "Ket_qua_PLM_Test_khong_REVIEW.md"


@dataclass(frozen=True)
class Run:
    model: str
    method: str
    dataset: str
    archive: str
    adjusted: bool = False
    use_recorded_total: bool = False


RUNS = (
    Run("PhoBERT-v2", "Baseline", "Crawl", "Phobert/result_phobert_v2_baseline.zip"),
    Run("ViDeBERTa-base", "Baseline", "Crawl", "ViDeBerta/result_ViDeBerta_baseline.zip"),
    Run("ViDeBERTa-base", "Bổ sung VnCoreNLP", "Crawl", "ViDeBerta/result_ViDeBerta_baseline_B1.zip"),
    Run("viSocial-T5-base", "Baseline", "Crawl", "Visocial/result_Visocial_baseline.zip"),
    Run("viSocial-T5-advance", "Weighted CE", "Crawl Clean", "Visocial/result_Visocial_advance.zip",
        use_recorded_total=True),
    Run("viSocial-T5-advance", "Weighted CE + LA", "Crawl Clean",
        "Visocial/logit_adjustmentresult_Visocial_advance.zip", adjusted=True),
    Run("viSocial-T5-advance-tune", "Optuna", "Crawl Clean", "Visocial/result_Visocial_advance_tune.zip",
        use_recorded_total=True),
    Run("viSocial-T5-advance-tune", "Optuna + LA", "Crawl Clean",
        "Visocial/logit_adjustmentresult_Visocial_advance_tune.zip", adjusted=True),
    Run("viSocial-T5-HACL", "HACL", "Crawl Clean", "Visocial/result_Visocial_hacl.zip",
        use_recorded_total=True),
    Run("viSocial-T5-HACL", "HACL + LA", "Crawl Clean", "Visocial/logit_adjustment-Visocial_hacl.zip",
        adjusted=True),
    Run("viSocial-T5-advance-tune", "Optuna", "ViHSD gốc",
        "vihsd_advance_tune/result_vihsd_visocial_advance_tune.zip", use_recorded_total=True),
    Run("viSocial-T5-advance-tune", "Optuna + LA", "ViHSD gốc",
        "vihsd_advance_tune/logit_adjustment-result_vihsd_visocial_advance_tune.zip", adjusted=True),
)

WEEKLY_UPDATE = (
    ("Bài toán / nhãn", "Phân loại đơn nhãn văn bản tiếng Việt để hỗ trợ kiểm duyệt. "
     "CLEAN là nội dung thông thường, OFFENSIVE là ngôn từ xúc phạm và HATE là ngôn từ thù ghét "
     "theo quy tắc gán nhãn của tập dữ liệu. Các kết quả bên trên đo trên bình luận."),
    ("Mô hình cá nhân", "Chọn viSocial-T5-base làm mô hình chính để trình bày. "
     "Đối chiếu Baseline, Weighted CE, Optuna, HACL và Logit Adjustment với PhoBERT-v2 và ViDeBERTa-base."),
    ("Dataset / nguồn", "[Crawl](https://huggingface.co/datasets/duydotpy/comments_classification) "
     "và [ViHSD gốc](https://huggingface.co/datasets/uitnlp/vihsd). Crawl Clean dùng NFKC, casefold "
     "và bỏ khoảng trắng để tạo khóa so khớp, sau đó loại dòng train và validation trùng test."),
    ("Số lớp / số mẫu", "3 lớp theo thứ tự CLEAN / OFFENSIVE / HATE. "
     "Crawl Clean có train 6.415 / 1.639 / 2.916 và validation 717 / 182 / 325. "
     "ViHSD gốc có train 19.886 / 1.606 / 2.556 và validation 2.190 / 212 / 270. "
     "Test chung có 5.548 / 444 / 688 mẫu."),
    ("Train / validation / test", "Crawl 11.219 / 1.247 / 6.680. Crawl Clean 10.970 / 1.224 / 6.680. "
     "ViHSD gốc 24.048 / 2.672 / 6.680 theo split chính thức. Seed ghi nhận là 42. "
     "Báo cáo Macro F1 và F1 từng lớp để phản ánh lệch lớp."),
    ("Kỹ thuật / tham số", "viSocial-T5 dùng max length 256, batch train 2, tích lũy gradient 16, "
     "batch hiệu dụng 32 và tối đa 4 epoch. Crawl Clean Weighted CE dùng LR 3e-4 và weight power 0,5. "
     "Optuna Crawl Clean chọn weighted CE, LR 1,78e-4, dropout 0,2. Optuna ViHSD gốc chọn CE, "
     "LR 9,78e-5, dropout 0,1 và weight decay 0,01. LA chọn bias trên validation. Bảng test dùng argmax."),
    ("Kết quả / so sánh", "Trên Crawl Clean, Weighted CE + LA đạt Macro F1 0,6629. "
     "Trên ViHSD gốc, Optuna + LA đạt 0,7070 so với 0,7022 của Optuna. "
     "Đọc các điểm ViHSD gốc cùng lưu ý về mẫu trùng giữa train và test."),
    ("Notebook / source", "[Crawl Clean + LA](Visocial/viSocial-T5-base_Advanced_Clean_LogitAdjustment.ipynb), "
     "[ViHSD gốc](Visocial/viSocial-T5-base_Advanced_Tuned_ViHSD_Original.ipynb), "
     "[HACL](Visocial/viSocial-T5-base_HACL_LA_Clean_Threshold70.ipynb) và "
     "[script tính test](tinh_ket_qua_plm.py)."),
    ("Hình / minh chứng", "[Biểu đồ baseline](Bieu_do_baseline_Macro_F1.png) và "
     "[sơ đồ kiến trúc](SoulSpace_System_Architecture_EN.png). Các ZIP LA chứa ma trận nhầm lẫn "
     "và dự đoán từng mẫu."),
    ("Việc tiếp theo", "Chạy lại ViHSD với quy trình loại mẫu trùng và kiểm tra mô hình trên một tập "
     "đánh giá độc lập. Theo dõi riêng F1 của OFFENSIVE và HATE."),
    ("Vai trò bổ sung", "Đề xuất hỗ trợ tích hợp inference và kiểm tra demo web. "
     "Phân công chính thức chờ nhóm xác nhận."),
)


def read_csv(archive, member):
    with archive.open(member) as source, io.TextIOWrapper(source, encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def scores(gold, predicted):
    counts = Counter(zip(gold, predicted, strict=True))
    gold_counts = Counter(gold)
    prediction_counts = Counter(predicted)
    precisions, recalls, f1_scores = [], [], []
    correct = 0
    for label in LABELS:
        true_positives = counts[label, label]
        correct += true_positives
        gold_count = gold_counts[label]
        prediction_count = prediction_counts[label]
        precisions.append(true_positives / prediction_count if prediction_count else 0.0)
        recalls.append(true_positives / gold_count if gold_count else 0.0)
        denominator = gold_count + prediction_count
        f1_scores.append(2 * true_positives / denominator if denominator else 0.0)
    return (correct / len(gold), sum(precisions) / len(LABELS),
            sum(recalls) / len(LABELS), sum(f1_scores) / len(LABELS), *f1_scores)


def timings(run, archive, count):
    if run.adjusted:
        return ("", "", "")
    if run.use_recorded_total:
        train_seconds = json.loads(archive.read("metrics.json"))["train_time_seconds"]
    else:
        history = json.loads(archive.read("trainer_state.json"))["log_history"]
        train_seconds = next(item["train_runtime"] for item in reversed(history) if "train_runtime" in item)
    test, = (row for row in read_csv(archive, "metrics_summary.csv") if row["split"] == "test")
    if int(test["samples"]) != count:
        raise ValueError(f"Số mẫu của bản ghi thời gian lệch với dự đoán trong {run.archive}")
    infer_seconds = float(test["predict_time_seconds"])
    return tuple(f"{value:.2f}" for value in (train_seconds, infer_seconds, infer_seconds * 1000 / count))


def main():
    folder = Path(__file__).parent
    table = [
        "| Model | Configuration | Accuracy | Macro Precision | Macro Recall | Macro F1 | Train time (s) | Test inference (s) | Inference (ms/sample) | Dataset |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    class_table = [
        "| Model | Configuration | Dataset | F1 CLEAN | F1 OFFENSIVE | F1 HATE |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    reference = None
    for run in RUNS:
        with ZipFile(folder / run.archive) as archive:
            if run.adjusted:
                rows = read_csv(archive, "logit_adjustment/test_adjusted_predictions.csv")
                prediction_field = "Adjusted Label"
            else:
                rows = read_csv(archive, "test_predictions.csv")
                prediction_field = "Predicted Label"

            samples = [(row["Text"], row["True Label"]) for row in rows]
            gold = [label for _, label in samples]
            predicted = [row[prediction_field] for row in rows]
            if not samples or (set(gold) | set(predicted)).difference(LABELS):
                raise ValueError(f"Dự đoán trống hoặc có nhãn ngoài ba lớp trong {run.archive}")
            if reference is None:
                reference = samples
            elif samples != reference:
                raise ValueError(f"Tập test hoặc thứ tự mẫu khác với run đối chiếu trong {run.archive}")

            accuracy, precision, recall, macro_f1, *class_f1 = scores(gold, predicted)
            metrics = [f"{value:.4f}" for value in (accuracy, precision, recall, macro_f1)]
            columns = [run.model, run.method, *metrics, *timings(run, archive, len(samples)), run.dataset]
            table.append("| " + " | ".join(columns) + " |")
            details = [run.model, run.method, run.dataset, *(f"{value:.4f}" for value in class_f1)]
            class_table.append("| " + " | ".join(details) + " |")

    count = f"{len(reference):,}".replace(",", ".")
    report = [
        "# Kết quả PLM trên tập test",
        "",
        f"Tính lại trên cùng {count} bình luận test theo đúng thứ tự. Mỗi mẫu nhận một nhãn "
        "`CLEAN`, `OFFENSIVE` hoặc `HATE`. Các chỉ số macro lấy trung bình đều ba lớp và bỏ qua ngưỡng `REVIEW`.",
        "",
        *table,
        "",
        "- Thời gian train lấy từ `trainer_state.json` cho các baseline và từ `metrics.json` "
        "cho các run viSocial-T5 Advanced, Tuned, HACL và ViHSD gốc. Thời gian suy luận lấy từ log test của từng run.",
        "- Các ô thời gian của Logit Adjustment để trống vì chưa có phép đo riêng cho bước này.",
        "- HACL + LA dùng cột `Adjusted Label` trong `logit_adjustment-Visocial_hacl.zip`. "
        "Toàn bộ 6.680 nhãn đã đối chiếu khớp với lần tính trước từ xác suất HACL.",
        "- Crawl, Crawl Clean và ViHSD gốc dùng cùng tập test. Tập train và validation khác nhau. "
        "Audit ViHSD gốc ghi nhận 787 khóa văn bản trùng giữa train và test. Run này giữ cách chia gốc.",
        "",
        "## F1 từng lớp",
        "",
        *class_table,
        "",
        "## Báo cáo cá nhân cập nhật hằng tuần",
        "",
        "| Mục | Nội dung cập nhật |",
        "| --- | --- |",
        *(f"| {label} | {description} |" for label, description in WEEKLY_UPDATE),
        "",
    ]
    (folder / REPORT_NAME).write_text("\n".join(report), encoding="utf-8")
    print(REPORT_NAME)


if __name__ == "__main__":
    main()
