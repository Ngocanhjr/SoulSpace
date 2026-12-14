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
            sum(recalls) / len(LABELS), sum(f1_scores) / len(LABELS))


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

            metrics = [f"{value:.4f}" for value in scores(gold, predicted)]
            columns = [run.model, run.method, *metrics, *timings(run, archive, len(samples)), run.dataset]
            table.append("| " + " | ".join(columns) + " |")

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
        "cho các run viSocial-T5 Advanced, Tuned và HACL. Thời gian suy luận lấy từ log test của từng run.",
        "- Các ô thời gian của Logit Adjustment để trống vì chưa có phép đo riêng cho bước này.",
        "- HACL + LA dùng cột `Adjusted Label` trong `logit_adjustment-Visocial_hacl.zip`. "
        "Toàn bộ 6.680 nhãn đã đối chiếu khớp với lần tính trước từ xác suất HACL.",
        "- Các dòng Crawl và Crawl Clean có cùng tập test nhưng khác tập train và validation. "
        "Hai dòng Weighted CE dùng cùng run Clean để đối chiếu ảnh hưởng của Logit Adjustment.",
        "",
    ]
    (folder / REPORT_NAME).write_text("\n".join(report), encoding="utf-8")
    print(REPORT_NAME)


if __name__ == "__main__":
    main()
