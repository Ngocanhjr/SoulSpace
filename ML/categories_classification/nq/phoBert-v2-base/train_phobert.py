# %% 01. Cài thư viện
# Chạy trên Colab với GPU T4/L4. Mỗi epoch lưu một folder mới, không ghi đè model.
import sys
import subprocess
from importlib import metadata

INSTALL_DEPENDENCIES = True  # Đổi False nếu đã cài đầy đủ.
PACKAGES = [
    "numpy>=1.26,<3", "pandas>=2.2,<4", "scikit-learn>=1.5,<1.8",
    "matplotlib>=3.8,<4", "iterative-stratification==0.1.9",
    "torch>=2.6,<3", "transformers==4.57.6", "underthesea>=6.8,<9",
]
if INSTALL_DEPENDENCIES:
    watched = {"numpy": "numpy", "torch": "torch", "transformers": "transformers",
               "pandas": "pandas", "sklearn": "scikit-learn"}
    loaded = {p: getattr(sys.modules[m], "__version__", metadata.version(p))
              for m, p in watched.items() if m in sys.modules}
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *PACKAGES])
    if any(metadata.version(p).split("+")[0] != v.split("+")[0] for p, v in loaded.items()):
        raise RuntimeError("Thư viện đã đổi: chọn Runtime > Restart session, rồi Run all lại.")

# %% 02. Kết nối Drive và chọn đường dẫn
from pathlib import Path

try:
    from google.colab import drive
except ImportError:
    IN_COLAB = False
else:
    IN_COLAB = True
    drive.mount("/content/drive")

if IN_COLAB:
    # THAY ĐỔI: sửa đường dẫn CSV và thư mục output theo Drive của bạn.
    DATASET_PATH = Path("/content/drive/MyDrive/a-student/8-soulspace/dataset/tongHopNhan_final.csv")
    OUTPUT_ROOT = Path("/content/drive/MyDrive/a-student/8-soulspace/phoBert-v2-base/output-phoBert")
else:
    DATASET_PATH = Path(r"D:\a-student\3-SoulSpace\ML\categories_classification\dataset\3_final\tongHopNhan_final.csv")
    OUTPUT_ROOT = Path(r"D:\a-student\3-SoulSpace\ML\categories_classification\nq\phoBert-v2-base\output-phoBert")

# %% 03. Cấu hình PhoBERT và danh sách 15 nhãn
PRETRAINED_MODEL = "vinai/phobert-base-v2"
REQUIRE_GPU = True  # Local CPU: đổi False nếu chấp nhận train chậm.
SEED = 42  # Giữ giống ViSoBERT, BiLSTM và TextCNN để chia tập train/val/test y hệt nhau.
MAX_LENGTH = 256
BATCH_SIZE = 16  # Hết VRAM: giảm xuống 8 hoặc 4.
GRADIENT_ACCUMULATION = 2  # Batch hiệu dụng xấp xỉ 16 x 2 = 32.
LEARNING_RATE = 2e-5
MAX_EPOCHS = 5
PATIENCE = 2  # Dừng sớm nếu validation macro-F1 không tăng trong 2 epoch.
TEST_SIZE = 0.10
VAL_SIZE = 0.10  # Train chiếm khoảng 80%.
LABEL_NAMES = [
    "hoc_tap", "cong_viec", "tai_chinh", "cong_nghe", "the_thao",
    "du_lich", "am_thuc", "mua_sam", "suc_khoe", "lam_dep",
    "giai_tri", "gia_dinh", "tinh_cam", "xa_hoi", "cuoc_song",
]

# %% 04. Import, kiểm tra GPU và tạo thư mục kết quả
import json
import math
import random
import time
import unicodedata
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import torch
from torch.utils.data import Dataset, DataLoader
from transformers import (AutoTokenizer, AutoModelForSequenceClassification,
                          DataCollatorWithPadding, get_linear_schedule_with_warmup)
from underthesea import word_tokenize
from tqdm.auto import tqdm
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.metrics import (f1_score, jaccard_score, precision_recall_fscore_support,
                             multilabel_confusion_matrix, accuracy_score, hamming_loss)
from iterstrat.ml_stratifiers import MultilabelStratifiedShuffleSplit

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)
if torch.cuda.is_available():
    torch.cuda.manual_seed_all(SEED)
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
if REQUIRE_GPU and DEVICE.type != "cuda":
    raise RuntimeError("Bật GPU: Runtime > Change runtime type > T4 GPU.")
USE_FP16 = DEVICE.type == "cuda"
print("Thiết bị:", torch.cuda.get_device_name() if USE_FP16 else "CPU")


def timestamp_now():
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y%m%d_%H%M%S")


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


RUN_ID = uuid.uuid4().hex[:8]
OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
RESULTS_DIR = OUTPUT_ROOT / f"ket_qua_{timestamp_now()}_{RUN_ID}"
RESULTS_DIR.mkdir(exist_ok=False)
write_json(RESULTS_DIR / "config.json", {
    "dataset": str(DATASET_PATH), "pretrained_model": PRETRAINED_MODEL,
    "seed": SEED, "max_length": MAX_LENGTH, "batch_size": BATCH_SIZE,
    "learning_rate": LEARNING_RATE, "max_epochs": MAX_EPOCHS,
    "patience": PATIENCE, "gradient_accumulation": GRADIENT_ACCUMULATION,
    "val_size": VAL_SIZE, "test_size": TEST_SIZE, "label_names": LABEL_NAMES,
})
print("Folder kết quả:", RESULTS_DIR)

# %% 05. Đọc CSV, mã hóa 15 nhãn và chia tập 80/10/10
def normalize_text(text):
    return " ".join(unicodedata.normalize("NFC", str(text)).split())


data = pd.read_csv(DATASET_PATH, usecols=["id", "content", "labels"],
                   dtype=str, keep_default_na=False)
data = data.sort_values("id").reset_index(drop=True)
data["model_text"] = data["content"].map(normalize_text)
print(f"Đã đọc {len(data):,} bài đăng.")

label_lists = data["labels"].str.split("|")
unknown = {label for labels in label_lists for label in labels} - set(LABEL_NAMES)
if unknown:
    raise ValueError(f"Nhãn ngoài danh sách cấu hình: {sorted(unknown)}")
encoder = MultiLabelBinarizer(classes=LABEL_NAMES)
y = encoder.fit_transform(label_lists).astype(np.int64)

first = MultilabelStratifiedShuffleSplit(n_splits=1, test_size=TEST_SIZE, random_state=SEED)
remaining, test_idx = next(first.split(np.zeros((len(y), 1)), y))
second = MultilabelStratifiedShuffleSplit(
    n_splits=1, test_size=VAL_SIZE / (1 - TEST_SIZE), random_state=SEED)
train_local, val_local = next(second.split(np.zeros((len(remaining), 1)), y[remaining]))
train_idx, val_idx = remaining[train_local], remaining[val_local]
train_df, val_df, test_df = [data.iloc[i].reset_index(drop=True)
                            for i in (train_idx, val_idx, test_idx)]
y_train, y_val, y_test = y[train_idx], y[val_idx], y[test_idx]
print("Số bài train / validation / test:", len(train_df), len(val_df), len(test_df))

split_map = data[["id"]].copy()
split_map["split"] = "train"
split_map.loc[val_idx, "split"] = "validation"
split_map.loc[test_idx, "split"] = "test"
split_map.to_csv(RESULTS_DIR / "split_ids.csv", index=False)
distribution = pd.DataFrame({"label": LABEL_NAMES, "train": y_train.sum(0),
                             "validation": y_val.sum(0), "test": y_test.sum(0)})
distribution.to_csv(RESULTS_DIR / "label_distribution.csv", index=False)
print(distribution.to_string(index=False))

# %% 06. Đăng nhập HF Token (nếu có), tách từ tiếng Việt, tạo Dataset và DataLoader
if IN_COLAB:
    try:
        from google.colab import userdata
        from huggingface_hub import login
        hf_token = userdata.get("HF_TOKEN")
        if hf_token:
            login(token=hf_token.strip())
    except Exception:
        pass


def segment_texts(texts):
    return [word_tokenize(normalize_text(t), format="text")
            for t in tqdm(texts, desc="Tách từ cho PhoBERT")]


tokenizer = AutoTokenizer.from_pretrained(PRETRAINED_MODEL)
train_texts = segment_texts(train_df["model_text"].tolist())
val_texts = segment_texts(val_df["model_text"].tolist())
sample = train_texts[:300]
truncated = sum(len(tokenizer.encode(t, truncation=False)) > MAX_LENGTH for t in sample)
print(f"Trong {len(sample)} bài train kiểm tra, {truncated} bài dài hơn {MAX_LENGTH} token.")


class EncodedPosts(Dataset):
    def __init__(self, texts, labels=None):
        self.tokens = tokenizer(texts, truncation=True, max_length=MAX_LENGTH)
        self.labels = None if labels is None else np.asarray(labels, dtype=np.float32)

    def __len__(self):
        return len(self.tokens["input_ids"])

    def __getitem__(self, index):
        item = {key: values[index] for key, values in self.tokens.items()}
        if self.labels is not None:
            item["labels"] = self.labels[index].tolist()
        return item


collator = DataCollatorWithPadding(tokenizer, pad_to_multiple_of=8 if USE_FP16 else None)
train_loader = DataLoader(EncodedPosts(train_texts, y_train), batch_size=BATCH_SIZE,
                          shuffle=True, collate_fn=collator, num_workers=0,
                          generator=torch.Generator().manual_seed(SEED))
val_loader = DataLoader(EncodedPosts(val_texts, y_val), batch_size=BATCH_SIZE,
                        shuffle=False, collate_fn=collator, num_workers=0)

# %% 07. Hàm dự đoán, tính loss và đóng gói lưu từng epoch (kèm predict.py cho web)
def predict_loader(model, loader):
    model.eval()
    outputs = []
    with torch.inference_mode():
        for batch in loader:
            inputs = {key: value.to(DEVICE) for key, value in batch.items() if key != "labels"}
            outputs.append(torch.sigmoid(model(**inputs).logits.float()).cpu().numpy())
    return np.concatenate(outputs)


def binary_loss(truth, probabilities):
    p = np.clip(np.asarray(probabilities, dtype=np.float64), 1e-7, 1 - 1e-7)
    return float(-(truth * np.log(p) + (1 - truth) * np.log(1 - p)).mean())


INFERENCE_SOURCE = r'''import json
import unicodedata
from pathlib import Path
import numpy as np
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
from underthesea import word_tokenize

class TopicClassifier:
    def __init__(self, model_dir, device=None):
        folder = Path(model_dir)
        self.info = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.labels = self.info["label_names"]
        self.thresholds = np.asarray(self.info["thresholds"])
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            folder, local_files_only=True).to(self.device).eval()

    def predict(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        if not texts:
            return []
        texts = [" ".join(unicodedata.normalize("NFC", str(t)).split()) for t in texts]
        texts = [word_tokenize(t, format="text") for t in texts]
        results = []
        with torch.inference_mode():
            for start in range(0, len(texts), 16):
                batch = self.tokenizer(texts[start:start + 16], padding=True,
                    truncation=True, max_length=self.info["max_length"],
                    return_tensors="pt").to(self.device)
                probabilities = torch.sigmoid(self.model(**batch).logits.float()).cpu().numpy()
                for row in probabilities:
                    results.append({
                        "labels": [label for label, score, threshold in
                            zip(self.labels, row, self.thresholds) if score >= threshold],
                        "scores": {label: float(score) for label, score in zip(self.labels, row)},
                    })
        return results
'''


def epoch_folder(output_root, epoch, run_id, timestamp=None):
    stamp = timestamp or timestamp_now()
    folder = Path(output_root) / f"phobert_epoch_{epoch:02d}_{stamp}_{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def save_epoch(model, folder, epoch):
    model.save_pretrained(folder, safe_serialization=True)
    tokenizer.save_pretrained(folder)
    write_json(folder / "metadata.json", {
        "model_name": PRETRAINED_MODEL, "epoch": epoch, "label_names": LABEL_NAMES,
        "thresholds": [0.5] * len(LABEL_NAMES), "max_length": MAX_LENGTH,
    })
    (folder / "predict.py").write_text(INFERENCE_SOURCE, encoding="utf-8")
    packages = ["numpy", "torch", "transformers", "tokenizers", "safetensors",
                "underthesea", "underthesea-core", "python-crfsuite"]
    versions = {name: metadata.version(name) for name in packages}
    versions["torch"] = versions["torch"].split("+")[0]
    (folder / "requirements.txt").write_text(
        "\n".join(f"{name}=={value}" for name, value in versions.items()) + "\n", encoding="utf-8"
    )

# %% 08. Khởi tạo PhoBERT, train và lưu MỌI epoch ngay sau khi hoàn tất
model = AutoModelForSequenceClassification.from_pretrained(
    PRETRAINED_MODEL, num_labels=len(LABEL_NAMES),
    problem_type="multi_label_classification",
    id2label=dict(enumerate(LABEL_NAMES)),
    label2id={label: i for i, label in enumerate(LABEL_NAMES)},
).to(DEVICE)
optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=0.01)
total_steps = math.ceil(len(train_loader) / GRADIENT_ACCUMULATION) * MAX_EPOCHS
scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps * .1), total_steps)
scaler = torch.amp.GradScaler("cuda", enabled=USE_FP16)
print(f"Tổng số tham số PhoBERT: {sum(p.numel() for p in model.parameters()):,}")

history, best_score, stale = [], -1.0, 0
selected_folder = None
train_start = time.perf_counter()
for epoch in range(1, MAX_EPOCHS + 1):
    epoch_start = time.perf_counter()
    model.train()
    optimizer.zero_grad(set_to_none=True)
    total_loss, seen = 0.0, 0
    for step, batch in enumerate(tqdm(train_loader, desc=f"Train Epoch {epoch}/{MAX_EPOCHS}")):
        batch = {key: value.to(DEVICE) for key, value in batch.items()}
        window_start = (step // GRADIENT_ACCUMULATION) * GRADIENT_ACCUMULATION
        window_size = min(GRADIENT_ACCUMULATION, len(train_loader) - window_start)
        with torch.amp.autocast(DEVICE.type, dtype=torch.float16, enabled=USE_FP16):
            loss = model(**batch).loss
        if not torch.isfinite(loss):
            raise ValueError("Loss không hữu hạn; kiểm tra learning rate hoặc FP16.")
        total_loss += float(loss.detach()) * len(batch["labels"])
        seen += len(batch["labels"])
        scaler.scale(loss / window_size).backward()
        if (step + 1) % GRADIENT_ACCUMULATION == 0 or step + 1 == len(train_loader):
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            old_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            if scaler.get_scale() >= old_scale:
                scheduler.step()
            optimizer.zero_grad(set_to_none=True)

    train_loss = total_loss / seen
    folder = epoch_folder(OUTPUT_ROOT, epoch, RUN_ID)
    save_epoch(model, folder, epoch)  # Lưu trước đánh giá; điểm thấp vẫn giữ model.
    val_probs = predict_loader(model, val_loader)
    epoch_time_sec = round(time.perf_counter() - epoch_start, 2)
    row = {
        "epoch": epoch, "model_folder": str(folder), "train_loss": train_loss,
        "val_loss": binary_loss(y_val, val_probs),
        "val_micro_f1": float(f1_score(y_val, val_probs >= .5, average="micro", zero_division=0)),
        "val_macro_f1": float(f1_score(y_val, val_probs >= .5, average="macro", zero_division=0)),
        "epoch_time_sec": epoch_time_sec,
    }
    history.append(row)
    write_json(folder / "validation_metrics.json", row)
    pd.DataFrame(history).to_csv(RESULTS_DIR / "history.csv", index=False)
    print(f"Epoch {epoch} ({epoch_time_sec:.1f}s): train_loss={train_loss:.4f}; val_loss={row['val_loss']:.4f}; macro-F1={row['val_macro_f1']:.4f}")
    print("Đã lưu model:", folder)
    if row["val_macro_f1"] > best_score:
        best_score, stale, selected_folder = row["val_macro_f1"], 0, folder
        write_json(RESULTS_DIR / "selected_model.json", {"folder": str(folder), "epoch": epoch})
    else:
        stale += 1
    if stale >= PATIENCE:
        print("Dừng sớm; tất cả folder epoch đã train vẫn được giữ.")
        break
total_train_time_sec = round(time.perf_counter() - train_start, 2)
print(f"Tổng thời gian huấn luyện: {total_train_time_sec:.2f}s")

# %% 09. Vẽ và lưu biểu đồ train/validation loss và validation F1
history_df = pd.DataFrame(history)

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(history_df["epoch"], history_df["train_loss"], "o-", label="Train loss")
ax.plot(history_df["epoch"], history_df["val_loss"], "o-", label="Validation loss")
ax.set(xlabel="Epoch", ylabel="Binary cross-entropy", title="PhoBERT: train / validation loss")
ax.set_xticks(history_df["epoch"])
ax.legend()
ax.grid(alpha=.25)
fig.tight_layout()
fig.savefig(RESULTS_DIR / "training_loss.png", dpi=180)
plt.show()
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(history_df["epoch"], history_df["val_micro_f1"], "o-", label="Micro-F1")
ax.plot(history_df["epoch"], history_df["val_macro_f1"], "o-", label="Macro-F1")
ax.set(xlabel="Epoch", ylabel="F1 @ threshold 0.5", ylim=(0, 1), title="PhoBERT: validation F1")
ax.set_xticks(history_df["epoch"])
ax.legend()
fig.tight_layout()
fig.savefig(RESULTS_DIR / "validation_f1.png", dpi=180)
plt.show()
plt.close(fig)

# %% 10. Nạp epoch tốt nhất, dò ngưỡng bằng validation, chấm test và lưu toàn bộ kết quả
# Nếu muốn tự chọn epoch khác, thay selected_folder bằng Path(folder_epoch_của_bạn).
del model, optimizer, scheduler, scaler
if USE_FP16:
    torch.cuda.empty_cache()
model = AutoModelForSequenceClassification.from_pretrained(
    selected_folder, local_files_only=True).to(DEVICE).eval()
val_probs = predict_loader(model, val_loader)
print("Epoch được chọn để đánh giá test:", selected_folder)


def tune_thresholds(truth, probabilities):
    thresholds = np.full(truth.shape[1], .5)
    grid = np.unique(np.r_[np.arange(.15, .86, .05), .5])
    for j in range(truth.shape[1]):
        if len(np.unique(truth[:, j])) < 2:
            continue
        thresholds[j] = max(grid, key=lambda t: (
            f1_score(truth[:, j], probabilities[:, j] >= t, zero_division=0), -abs(float(t) - .5)))
    return thresholds


thresholds = tune_thresholds(y_val, val_probs)
info = json.loads((selected_folder / "metadata.json").read_text(encoding="utf-8"))
info["thresholds"] = thresholds.tolist()
write_json(selected_folder / "metadata.json", info)
pd.DataFrame({"label": LABEL_NAMES, "threshold": thresholds}).to_csv(
    RESULTS_DIR / "thresholds.csv", index=False)

# Dự đoán tập test một lần (không dùng test để chọn epoch hay chỉnh ngưỡng).
test_texts = segment_texts(test_df["model_text"].tolist())
test_loader = DataLoader(EncodedPosts(test_texts), batch_size=BATCH_SIZE,
                         shuffle=False, collate_fn=collator, num_workers=0)
eval_start = time.perf_counter()
test_probs = predict_loader(model, test_loader)
eval_test_time_sec = round(time.perf_counter() - eval_start, 2)
y_pred = (test_probs >= thresholds).astype(np.int64)
metrics = {
    "model_name": PRETRAINED_MODEL,
    "macro_f1": float(f1_score(y_test, y_pred, average="macro", zero_division=0)),
    "micro_f1": float(f1_score(y_test, y_pred, average="micro", zero_division=0)),
    "samples_f1": float(f1_score(y_test, y_pred, average="samples", zero_division=0)),
    "samples_jaccard_accuracy": float(jaccard_score(y_test, y_pred, average="samples", zero_division=0)),
    "exact_match_accuracy": float(accuracy_score(y_test, y_pred)),
    "hamming_loss": float(hamming_loss(y_test, y_pred)),
    "total_train_time_sec": total_train_time_sec,
    "eval_test_time_sec": eval_test_time_sec,
}
write_json(RESULTS_DIR / "test_metrics.json", metrics)
print(json.dumps(metrics, indent=2))

p, r, f, support = precision_recall_fscore_support(y_test, y_pred, average=None, zero_division=0)
per_label = pd.DataFrame({"label": LABEL_NAMES, "precision": p, "recall": r, "f1": f, "support": support})
per_label.to_csv(RESULTS_DIR / "per_label_metrics.csv", index=False)
print(per_label.sort_values("f1").to_string(index=False))


def label_text(mask):
    return "|".join(label for label, present in zip(LABEL_NAMES, mask) if present)


predictions = test_df[["id", "content", "labels"]].rename(columns={"labels": "true_labels"}).copy()
predictions["predicted_labels"] = [label_text(row) for row in y_pred]
predictions["missing_labels"] = [label_text(row) for row in ((y_test == 1) & (y_pred == 0))]
predictions["extra_labels"] = [label_text(row) for row in ((y_test == 0) & (y_pred == 1))]
for j, label in enumerate(LABEL_NAMES):
    predictions[f"prob_{label}"] = test_probs[:, j]
predictions.to_csv(RESULTS_DIR / "test_predictions.csv", index=False, encoding="utf-8-sig")
np.savez_compressed(RESULTS_DIR / "test_arrays.npz", y_true=y_test, y_pred=y_pred,
                     probabilities=test_probs, labels=np.array(LABEL_NAMES))

# %% 11. Vẽ 15 confusion matrix, biểu đồ từng nhãn, đếm cặp nhầm và heatmap
matrices = multilabel_confusion_matrix(y_test, y_pred)
fig, axes = plt.subplots(3, 5, figsize=(18, 11))
for j, ax in enumerate(axes.flat):
    cm = matrices[j]
    ax.imshow(cm, cmap="Blues", vmin=0)
    for row in range(2):
        for col in range(2):
            name = [["TN", "FP"], ["FN", "TP"]][row][col]
            ax.text(col, row, f"{name}\n{cm[row, col]:,}", ha="center", va="center",
                    color="white" if cm[row, col] > cm.max() / 2 else "black")
    ax.set(title=LABEL_NAMES[j], xticks=[0, 1], yticks=[0, 1],
           xticklabels=["No", "Yes"], yticklabels=["No", "Yes"],
           xlabel="Predicted", ylabel="Actual")
fig.suptitle("PhoBERT test: binary confusion matrix for each label")
fig.tight_layout()
fig.savefig(RESULTS_DIR / "confusion_matrices.png", dpi=180, bbox_inches="tight")
plt.show()
plt.close(fig)

fig, ax = plt.subplots(figsize=(13, 5))
x = np.arange(len(LABEL_NAMES))
for offset, key in [(-.25, "precision"), (0, "recall"), (.25, "f1")]:
    ax.bar(x + offset, per_label[key], width=.25, label=key)
ax.set(xticks=x, xticklabels=LABEL_NAMES, ylim=(0, 1.05), ylabel="Score", title="PhoBERT: test scores per label")
plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
ax.legend()
fig.tight_layout()
fig.savefig(RESULTS_DIR / "per_label_scores.png", dpi=180, bbox_inches="tight")
plt.show()
plt.close(fig)


def confusion_pairs(truth, prediction):
    missing = ((truth == 1) & (prediction == 0)).astype(np.int64)
    extra = ((truth == 0) & (prediction == 1)).astype(np.int64)
    return missing.T @ extra


pairs = confusion_pairs(y_test, y_pred)
pd.DataFrame(pairs, index=LABEL_NAMES, columns=LABEL_NAMES).to_csv(
    RESULTS_DIR / "confusion_pairs.csv", index_label="missing_true_label")
top_pairs = pd.DataFrame([
    {"missing_true_label": LABEL_NAMES[i], "extra_predicted_label": LABEL_NAMES[j], "count": int(pairs[i, j])}
    for i in range(len(LABEL_NAMES)) for j in range(len(LABEL_NAMES)) if pairs[i, j] > 0
], columns=["missing_true_label", "extra_predicted_label", "count"]).sort_values("count", ascending=False)
top_pairs.to_csv(RESULTS_DIR / "top_confused_pairs.csv", index=False)
print(top_pairs.head(15).to_string(index=False))

fig, ax = plt.subplots(figsize=(13, 11))
image = ax.imshow(pairs, cmap="OrRd", vmin=0, vmax=max(1, int(pairs.max())))
for i in range(len(LABEL_NAMES)):
    for j in range(len(LABEL_NAMES)):
        if pairs[i, j]:
            ax.text(j, i, str(pairs[i, j]), ha="center", va="center", fontsize=8,
                    color="white" if pairs[i, j] > pairs.max() / 2 else "black")
ax.set(xticks=np.arange(len(LABEL_NAMES)), yticks=np.arange(len(LABEL_NAMES)),
       xticklabels=LABEL_NAMES, yticklabels=LABEL_NAMES,
       xlabel="Extra predicted label", ylabel="Missing true label", title="PhoBERT test: missing / extra label pairs")
plt.setp(ax.get_xticklabels(), rotation=55, ha="right")
bar = fig.colorbar(image, ax=ax, label="Number of posts for this pair")
bar.locator = MaxNLocator(integer=True)
bar.update_ticks()
if not pairs.any():
    ax.text(7, 7, "No missing/extra pairs\nSee per-label FP/FN for other errors", ha="center")
fig.tight_layout()
fig.savefig(RESULTS_DIR / "confusion_pairs_heatmap.png", dpi=180, bbox_inches="tight")
plt.show()
plt.close(fig)

# %% 12. Nạp file model đã xuất và thử dự đoán như trên web
import importlib.util
spec = importlib.util.spec_from_file_location("phobert_predict", selected_folder / "predict.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
classifier = module.TopicClassifier(selected_folder)
examples = ["Mình đang học đại học và muốn tìm việc làm thêm.",
            "Cuối tuần cả nhà đi Đà Lạt ăn lẩu."]
for text, result in zip(examples, classifier.predict(examples)):
    print(text, "=>", result["labels"])
checks = classifier.predict(test_df["content"].head(3).tolist())
check_probs = np.array([[r["scores"][label] for label in LABEL_NAMES] for r in checks])
np.testing.assert_allclose(check_probs, test_probs[:len(checks)], rtol=1e-4, atol=1e-5)
print("Đã lưu mọi model epoch tại:", OUTPUT_ROOT)
print("Các hình và bảng kết quả:", RESULTS_DIR)
print("Folder model được chọn:", selected_folder)
