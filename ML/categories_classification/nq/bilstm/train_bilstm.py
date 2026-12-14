# %% 01. Cài thư viện
# Chạy trên Colab (nên bật T4/L4 GPU). Mỗi epoch lưu một folder mới, không ghi đè model.
import sys
import subprocess
from importlib import metadata

INSTALL_DEPENDENCIES = True  # Đổi False nếu đã cài đầy đủ.
PACKAGES = [
    "numpy>=1.26,<3", "pandas>=2.2,<4", "scikit-learn>=1.5,<1.8",
    "matplotlib>=3.8,<4", "iterative-stratification==0.1.9",
    "torch>=2.6,<3", "underthesea>=6.8,<9",
]
if INSTALL_DEPENDENCIES:
    watched = {"numpy": "numpy", "torch": "torch",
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
    OUTPUT_ROOT = Path("/content/drive/MyDrive/a-student/8-soulspace/biLSTM-2-layer/output-bilstm")
else:
    DATASET_PATH = Path(r"D:\a-student\3-SoulSpace\ML\categories_classification\dataset\3_final\tongHopNhan_final.csv")
    OUTPUT_ROOT = Path(r"D:\a-student\3-SoulSpace\ML\categories_classification\nq\bilstm\output-bilstm")

# %% 03. Cấu hình BiLSTM và danh sách 15 nhãn
MODEL_NAME = "bilstm"
REQUIRE_GPU = False  # Nên dùng T4 GPU trên Colab; CPU vẫn chạy được.
SEED = 42  # Giữ giống PhoBERT, ViSoBERT và TextCNN để chia tập train/val/test y hệt nhau.
MAX_LENGTH = 256
MAX_VOCAB_SIZE = 30000
MIN_FREQ = 2
EMBED_DIM = 200
HIDDEN_SIZE = 128
NUM_LAYERS = 2
DROPOUT = 0.5
BATCH_SIZE = 64
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
MAX_EPOCHS = 5
PATIENCE = 3  # Dừng sớm nếu validation macro-F1 không tăng trong 3 epoch.
TEST_SIZE = 0.10
VAL_SIZE = 0.10  # Train chiếm khoảng 80%.
LABEL_NAMES = [
    "hoc_tap", "cong_viec", "tai_chinh", "cong_nghe", "the_thao",
    "du_lich", "am_thuc", "mua_sam", "suc_khoe", "lam_dep",
    "giai_tri", "gia_dinh", "tinh_cam", "xa_hoi", "cuoc_song",
]

# %% 04. Import, kiểm tra thiết bị và tạo thư mục kết quả
import json
import random
import time
import unicodedata
import uuid
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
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
    "dataset": str(DATASET_PATH), "model_name": MODEL_NAME, "seed": SEED,
    "max_length": MAX_LENGTH, "max_vocab_size": MAX_VOCAB_SIZE, "min_freq": MIN_FREQ,
    "embed_dim": EMBED_DIM, "hidden_size": HIDDEN_SIZE, "num_layers": NUM_LAYERS,
    "dropout": DROPOUT, "batch_size": BATCH_SIZE, "learning_rate": LEARNING_RATE,
    "weight_decay": WEIGHT_DECAY, "max_epochs": MAX_EPOCHS, "patience": PATIENCE,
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

# %% 06. Tách từ tiếng Việt, xây từ điển (chỉ train), tạo Dataset và DataLoader
PAD_TOKEN, UNK_TOKEN = "<pad>", "<unk>"
PAD_ID, UNK_ID = 0, 1


def segment_texts(texts):
    return [word_tokenize(normalize_text(t), format="text").lower()
            for t in tqdm(texts, desc="Tách từ tiếng Việt")]


def build_vocab(texts, max_vocab_size=MAX_VOCAB_SIZE, min_freq=MIN_FREQ):
    counts = Counter(tok for text in texts for tok in text.split())
    items = sorted(((tok, c) for tok, c in counts.items() if c >= min_freq),
                   key=lambda item: (-item[1], item[0]))
    vocab = {PAD_TOKEN: PAD_ID, UNK_TOKEN: UNK_ID}
    for tok, _ in items[: max(0, max_vocab_size - 2)]:
        vocab[tok] = len(vocab)
    return vocab


def encode_text(text, vocab, max_length=MAX_LENGTH):
    ids = [vocab.get(tok, UNK_ID) for tok in text.split()[:max_length]]
    return ids if ids else [UNK_ID]


train_texts = segment_texts(train_df["model_text"].tolist())
val_texts = segment_texts(val_df["model_text"].tolist())
vocab = build_vocab(train_texts)
truncated = sum(len(t.split()) > MAX_LENGTH for t in train_texts[:300])
print(f"Kích thước từ điển (chỉ fit train): {len(vocab):,} từ.")
print(f"Trong {min(300, len(train_texts))} bài train kiểm tra, {truncated} bài dài hơn {MAX_LENGTH} token.")


class EncodedPosts(Dataset):
    def __init__(self, texts, vocab_map, labels=None):
        self.sequences = [encode_text(t, vocab_map, MAX_LENGTH) for t in texts]
        self.labels = None if labels is None else np.asarray(labels, dtype=np.float32)

    def __len__(self):
        return len(self.sequences)

    def __getitem__(self, index):
        item = {"input_ids": self.sequences[index]}
        if self.labels is not None:
            item["labels"] = self.labels[index]
        return item


def collate_batch(batch):
    lengths = [len(item["input_ids"]) for item in batch]
    max_len = max(lengths)
    padded = np.full((len(batch), max_len), PAD_ID, dtype=np.int64)
    for i, item in enumerate(batch):
        seq = item["input_ids"]
        padded[i, : len(seq)] = seq
    out = {"input_ids": torch.from_numpy(padded), "lengths": torch.tensor(lengths, dtype=torch.long)}
    if "labels" in batch[0]:
        out["labels"] = torch.from_numpy(np.stack([item["labels"] for item in batch]))
    return out


train_loader = DataLoader(EncodedPosts(train_texts, vocab, y_train), batch_size=BATCH_SIZE,
                          shuffle=True, collate_fn=collate_batch, num_workers=0,
                          generator=torch.Generator().manual_seed(SEED))
val_loader = DataLoader(EncodedPosts(val_texts, vocab, y_val), batch_size=BATCH_SIZE,
                        shuffle=False, collate_fn=collate_batch, num_workers=0)

# %% 07. Kiến trúc BiLSTM, hàm dự đoán/loss và đóng gói lưu từng epoch (kèm predict.py)
class BiLSTMClassifier(nn.Module):
    def __init__(self, vocab_size, embed_dim, hidden_size, num_layers, num_labels, dropout=0.5, pad_idx=0):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=pad_idx)
        self.embed_drop = nn.Dropout(0.3)
        self.lstm = nn.LSTM(
            embed_dim, hidden_size, num_layers=num_layers, batch_first=True,
            bidirectional=True, dropout=min(dropout, 0.3) if num_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size * 4, num_labels)

    def forward(self, input_ids, lengths):
        x = self.embed_drop(self.embedding(input_ids))
        packed = nn.utils.rnn.pack_padded_sequence(x, lengths.detach().cpu(), batch_first=True, enforce_sorted=False)
        packed_out, _ = self.lstm(packed)
        out, _ = nn.utils.rnn.pad_packed_sequence(packed_out, batch_first=True, total_length=input_ids.size(1))
        positions = torch.arange(out.size(1), device=out.device).unsqueeze(0)
        valid = positions < lengths.unsqueeze(1)
        mean_pool = (out * valid.unsqueeze(2)).sum(dim=1) / lengths.unsqueeze(1).clamp(min=1).to(out.dtype)
        max_pool = out.masked_fill(~valid.unsqueeze(2), torch.finfo(out.dtype).min).amax(dim=1)
        return self.fc(self.dropout(torch.cat([mean_pool, max_pool], dim=1)))


def predict_loader(model, loader):
    model.eval()
    outputs = []
    with torch.inference_mode():
        for batch in loader:
            logits = model(batch["input_ids"].to(DEVICE), batch["lengths"].to(DEVICE))
            outputs.append(torch.sigmoid(logits.float()).cpu().numpy())
    return np.concatenate(outputs)


def binary_loss(truth, probabilities):
    p = np.clip(np.asarray(probabilities, dtype=np.float64), 1e-7, 1 - 1e-7)
    return float(-(truth * np.log(p) + (1 - truth) * np.log(1 - p)).mean())


INFERENCE_SOURCE = r'''import json
import unicodedata
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
from underthesea import word_tokenize

class BiLSTMClassifier(nn.Module):
    def __init__(self, vocab_size, embed_dim, hidden_size, num_layers, num_labels, dropout=0.5, pad_idx=0):
        super().__init__()
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=pad_idx)
        self.embed_drop = nn.Dropout(0.3)
        self.lstm = nn.LSTM(
            embed_dim, hidden_size, num_layers=num_layers, batch_first=True,
            bidirectional=True, dropout=min(dropout, 0.3) if num_layers > 1 else 0.0,
        )
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_size * 4, num_labels)

    def forward(self, input_ids, lengths):
        x = self.embed_drop(self.embedding(input_ids))
        packed = nn.utils.rnn.pack_padded_sequence(x, lengths.detach().cpu(), batch_first=True, enforce_sorted=False)
        packed_out, _ = self.lstm(packed)
        out, _ = nn.utils.rnn.pad_packed_sequence(packed_out, batch_first=True, total_length=input_ids.size(1))
        positions = torch.arange(out.size(1), device=out.device).unsqueeze(0)
        valid = positions < lengths.unsqueeze(1)
        mean_pool = (out * valid.unsqueeze(2)).sum(dim=1) / lengths.unsqueeze(1).clamp(min=1).to(out.dtype)
        max_pool = out.masked_fill(~valid.unsqueeze(2), torch.finfo(out.dtype).min).amax(dim=1)
        return self.fc(self.dropout(torch.cat([mean_pool, max_pool], dim=1)))

class TopicClassifier:
    def __init__(self, model_dir, device=None):
        folder = Path(model_dir)
        self.info = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
        self.labels, self.thresholds = self.info["label_names"], np.asarray(self.info["thresholds"])
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        arch = self.info["architecture"]
        self.model = BiLSTMClassifier(
            len(self.vocab), arch["embed_dim"], arch["hidden_size"],
            arch["num_layers"], len(self.labels), arch["dropout"], pad_idx=0,
        ).to(self.device)
        self.model.load_state_dict(torch.load(folder / "model.pt", map_location=self.device, weights_only=True))
        self.model.eval()

    def predict(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        if not texts:
            return []
        max_len = self.info["max_length"]
        encoded = [
            [self.vocab.get(tok, 1) for tok in word_tokenize(" ".join(unicodedata.normalize("NFC", str(t)).split()), format="text").lower().split()[:max_len]] or [1]
            for t in texts
        ]
        results = []
        with torch.inference_mode():
            for start in range(0, len(encoded), 64):
                chunk = encoded[start:start + 64]
                lengths = [len(s) for s in chunk]
                padded = np.zeros((len(chunk), max(lengths)), dtype=np.int64)
                for i, s in enumerate(chunk):
                    padded[i, :len(s)] = s
                logits = self.model(torch.from_numpy(padded).to(self.device), torch.tensor(lengths, dtype=torch.long, device=self.device))
                for row in torch.sigmoid(logits.float()).cpu().numpy():
                    results.append({
                        "labels": [l for l, s, th in zip(self.labels, row, self.thresholds) if s >= th],
                        "scores": {l: float(s) for l, s in zip(self.labels, row)},
                    })
        return results
'''


def epoch_folder(output_root, epoch, run_id, timestamp=None):
    stamp = timestamp or timestamp_now()
    folder = Path(output_root) / f"bilstm_epoch_{epoch:02d}_{stamp}_{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    return folder


def save_epoch(model, folder, epoch):
    torch.save(model.state_dict(), folder / "model.pt")
    write_json(folder / "vocab.json", vocab)
    write_json(folder / "metadata.json", {
        "model_name": MODEL_NAME, "epoch": epoch, "label_names": LABEL_NAMES,
        "thresholds": [0.5] * len(LABEL_NAMES), "max_length": MAX_LENGTH,
        "architecture": {
            "embed_dim": EMBED_DIM, "hidden_size": HIDDEN_SIZE,
            "num_layers": NUM_LAYERS, "dropout": DROPOUT,
        },
    })
    (folder / "predict.py").write_text(INFERENCE_SOURCE, encoding="utf-8")
    packages = ["numpy", "torch", "underthesea", "underthesea-core", "python-crfsuite"]
    versions = {name: metadata.version(name) for name in packages}
    versions["torch"] = versions["torch"].split("+")[0]
    (folder / "requirements.txt").write_text(
        "\n".join(f"{name}=={value}" for name, value in versions.items()) + "\n", encoding="utf-8"
    )

# %% 08. Khởi tạo BiLSTM, train và lưu MỌI epoch ngay sau khi hoàn tất
model = BiLSTMClassifier(
    vocab_size=len(vocab), embed_dim=EMBED_DIM, hidden_size=HIDDEN_SIZE,
    num_layers=NUM_LAYERS, num_labels=len(LABEL_NAMES), dropout=DROPOUT, pad_idx=PAD_ID,
).to(DEVICE)
criterion = nn.BCEWithLogitsLoss()
optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="max", factor=0.5, patience=1)
scaler = torch.amp.GradScaler("cuda", enabled=USE_FP16)
print(f"Tổng số tham số BiLSTM: {sum(p.numel() for p in model.parameters()):,}")

history, best_score, stale = [], -1.0, 0
selected_folder = None
train_start = time.perf_counter()
for epoch in range(1, MAX_EPOCHS + 1):
    epoch_start = time.perf_counter()
    model.train()
    total_loss, seen = 0.0, 0
    for batch in tqdm(train_loader, desc=f"Train BiLSTM Epoch {epoch}/{MAX_EPOCHS}"):
        input_ids = batch["input_ids"].to(DEVICE)
        lengths = batch["lengths"].to(DEVICE)
        labels = batch["labels"].to(DEVICE)
        optimizer.zero_grad(set_to_none=True)
        with torch.amp.autocast(DEVICE.type, dtype=torch.float16, enabled=USE_FP16):
            loss = criterion(model(input_ids, lengths), labels)
        if not torch.isfinite(loss):
            raise ValueError("Loss không hữu hạn; kiểm tra learning rate hoặc FP16.")
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
        total_loss += float(loss.detach()) * len(labels)
        seen += len(labels)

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
    scheduler.step(row["val_macro_f1"])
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
ax.set(xlabel="Epoch", ylabel="Binary cross-entropy", title="BiLSTM: train / validation loss")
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
ax.set(xlabel="Epoch", ylabel="F1 @ threshold 0.5", ylim=(0, 1), title="BiLSTM: validation F1")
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
selected_info = json.loads((selected_folder / "metadata.json").read_text(encoding="utf-8"))
selected_vocab = json.loads((selected_folder / "vocab.json").read_text(encoding="utf-8"))
arch = selected_info["architecture"]
model = BiLSTMClassifier(
    vocab_size=len(selected_vocab), embed_dim=arch["embed_dim"],
    hidden_size=arch["hidden_size"], num_layers=arch["num_layers"],
    num_labels=len(LABEL_NAMES), dropout=arch["dropout"], pad_idx=PAD_ID,
).to(DEVICE)
model.load_state_dict(torch.load(selected_folder / "model.pt", map_location=DEVICE, weights_only=True))
model.eval()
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
test_loader = DataLoader(EncodedPosts(test_texts, selected_vocab), batch_size=BATCH_SIZE,
                         shuffle=False, collate_fn=collate_batch, num_workers=0)
eval_start = time.perf_counter()
test_probs = predict_loader(model, test_loader)
eval_test_time_sec = round(time.perf_counter() - eval_start, 2)
y_pred = (test_probs >= thresholds).astype(np.int64)
metrics = {
    "model_name": MODEL_NAME,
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
fig.suptitle("BiLSTM test: binary confusion matrix for each label")
fig.tight_layout()
fig.savefig(RESULTS_DIR / "confusion_matrices.png", dpi=180, bbox_inches="tight")
plt.show()
plt.close(fig)

fig, ax = plt.subplots(figsize=(13, 5))
x = np.arange(len(LABEL_NAMES))
for offset, key in [(-.25, "precision"), (0, "recall"), (.25, "f1")]:
    ax.bar(x + offset, per_label[key], width=.25, label=key)
ax.set(xticks=x, xticklabels=LABEL_NAMES, ylim=(0, 1.05), ylabel="Score", title="BiLSTM: test scores per label")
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
       xlabel="Extra predicted label", ylabel="Missing true label", title="BiLSTM test: missing / extra label pairs")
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
spec = importlib.util.spec_from_file_location("bilstm_predict", selected_folder / "predict.py")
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
