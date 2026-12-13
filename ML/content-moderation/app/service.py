from __future__ import annotations

import io
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

try:
    import torch
    import transformers
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        Trainer,
        TrainingArguments,
    )

    HAS_TORCH = True
    HAS_CUDA = bool(torch.cuda.is_available())
    GPU_NAME = torch.cuda.get_device_name(0) if HAS_CUDA else None
except Exception:
    HAS_TORCH = False
    HAS_CUDA = False
    GPU_NAME = None

LABEL_NAMES = {0: "CLEAN", 1: "OFFENSIVE", 2: "HATE"}
SENSITIVITY_PRESETS: dict[str, dict[str, Any]] = {
    "STRICT": {
        "id": "STRICT",
        "name": "Nghiêm ngặt",
        "description": "Ưu tiên chặn tối đa nội dung nhạy cảm (có thể báo nhầm cao hơn một chút).",
        "offensiveThreshold": 0.35,
        "hateThreshold": 0.30,
    },
    "BALANCED": {
        "id": "BALANCED",
        "name": "Cân bằng (Khuyên dùng)",
        "description": "Cân bằng giữa phát hiện nội dung độc hại và hạn chế ẩn nhầm bài bình thường.",
        "offensiveThreshold": 0.50,
        "hateThreshold": 0.45,
    },
    "RELAXED": {
        "id": "RELAXED",
        "name": "Nới lỏng",
        "description": "Chỉ tự động ẩn khi mô hình rất chắc chắn là vi phạm.",
        "offensiveThreshold": 0.65,
        "hateThreshold": 0.60,
    },
}

TRAINING_PRESETS: dict[str, dict[str, Any]] = {
    "FAST": {
        "id": "FAST",
        "name": "Huấn luyện nhanh (1 vòng học)",
        "epochs": 1,
        "learningRate": 2e-5,
        "batchSize": 16,
        "description": "Phù hợp để thử nghiệm nhanh dữ liệu mới.",
    },
    "STANDARD": {
        "id": "STANDARD",
        "name": "Chuẩn dự án (3 vòng học · Khuyên dùng)",
        "epochs": 3,
        "learningRate": 2e-5,
        "batchSize": 16,
        "description": "Giống cấu hình chuẩn trong notebook (3 epochs, lr = 2e-5).",
    },
    "THOROUGH": {
        "id": "THOROUGH",
        "name": "Huấn luyện kỹ (5 vòng học)",
        "epochs": 5,
        "learningRate": 1.5e-5,
        "batchSize": 16,
        "description": "Học sâu hơn khi bổ sung nhiều dữ liệu khiếu nại mới.",
    },
}

ARCHITECTURES: dict[str, dict[str, Any]] = {
    "visobert": {
        "id": "visobert",
        "baseModel": "uitnlp/visobert",
        "name": "ViSoBERT (uitnlp/visobert)",
        "shortName": "ViSoBERT",
        "description": "Tối ưu cho bình luận mạng xã hội tiếng Việt, hiểu tốt tiếng lóng, teencode và emoji.",
        "estimatedTime": "~5–10 phút trên GPU",
        "trainable": True,
        "recommended": True,
        "needsWordSegmentation": False,
    },
    "phobert": {
        "id": "phobert",
        "baseModel": "vinai/phobert-base",
        "name": "PhoBERT (vinai/phobert-base)",
        "shortName": "PhoBERT",
        "description": "Mô hình ngôn ngữ tiếng Việt chuẩn (tự động tách từ tiếng Việt trước khi phân loại).",
        "estimatedTime": "~6–12 phút trên GPU",
        "trainable": True,
        "recommended": False,
        "needsWordSegmentation": True,
    },
    "qwen25_3b": {
        "id": "qwen25_3b",
        "baseModel": "Qwen/Qwen2.5-3B-Instruct",
        "name": "Qwen 2.5 3B Instruct",
        "shortName": "Qwen 2.5 3B",
        "description": "Mô hình ngôn ngữ lớn (LLM) suy luận ngữ cảnh và hàm ý tốt, yêu cầu GPU VRAM lớn (>= 8GB).",
        "estimatedTime": "Chế độ Prompt / LoRA trên GPU",
        "trainable": False,
        "recommended": False,
        "needsWordSegmentation": False,
    },
}

_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    value = _URL_RE.sub(" ", text.strip())
    return _WS_RE.sub(" ", value).strip()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def has_hf_checkpoint(folder: Path) -> bool:
    return (folder / "config.json").exists() and (
        (folder / "model.safetensors").exists()
        or (folder / "pytorch_model.bin").exists()
        or any(folder.glob("model-*.safetensors"))
    )


class ModerationManager:
    def __init__(self) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        self.models_dir = Path(
            os.environ.get("MODERATION_MODELS_DIR", str(base_dir / "models"))
        )
        self.models_dir.mkdir(parents=True, exist_ok=True)
        for arch_id in ARCHITECTURES:
            (self.models_dir / arch_id).mkdir(parents=True, exist_ok=True)

        default_data = base_dir.parent / "Comment classification" / "training"
        self.data_dir = Path(os.environ.get("MODERATION_DATA_DIR", str(default_data)))
        self.state_file = self.models_dir / "state.json"

        self._lock = threading.RLock()
        self._active_model_id: str | None = None
        self._active_model: Any = None
        self._active_tokenizer: Any = None
        self._active_meta: dict[str, Any] | None = None
        self._sensitivity: str = "BALANCED"
        self._jobs: dict[str, dict[str, Any]] = {}
        self._dataset_cache: dict[str, Any] | None = None

        self._load_state()

    def _load_state(self) -> None:
        if self.state_file.exists():
            try:
                state = json.loads(self.state_file.read_text(encoding="utf-8"))
                self._sensitivity = state.get("sensitivity", "BALANCED")
                if self._sensitivity not in SENSITIVITY_PRESETS:
                    self._sensitivity = "BALANCED"
                saved_id = state.get("activeModelId")
                if saved_id and HAS_TORCH:
                    self._try_load_model(saved_id)
            except Exception:
                pass

    def _save_state(self) -> None:
        payload = {
            "activeModelId": self._active_model_id,
            "sensitivity": self._sensitivity,
            "updatedAt": now_iso(),
        }
        self.state_file.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _try_load_model(self, model_id: str) -> dict[str, Any]:
        if not HAS_TORCH:
            raise RuntimeError(
                "Máy chủ hiện chưa cài PyTorch + Transformers. Hãy cài torch & transformers (khuyên dùng máy có GPU) để nạp mô hình."
            )
        model_dir = self.models_dir / model_id
        if not has_hf_checkpoint(model_dir):
            raise FileNotFoundError(
                f"Chưa có tệp checkpoint của mô hình '{model_id}' tại {model_dir}."
            )
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir))
        model = AutoModelForSequenceClassification.from_pretrained(str(model_dir))
        device = "cuda" if HAS_CUDA else "cpu"
        model.to(device)
        model.eval()

        meta_path = model_dir / "metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        else:
            arch = ARCHITECTURES.get(model_id, {})
            meta = {
                "id": model_id,
                "name": arch.get("name", model_id),
                "architecture": model_id,
                "version": "checkpoint",
                "trainedAt": None,
                "metrics": None,
                "description": arch.get("description", ""),
            }

        self._active_model_id = model_id
        self._active_tokenizer = tokenizer
        self._active_model = model
        self._active_meta = meta
        return meta

    def runtime_info(self) -> dict[str, Any]:
        return {
            "torchInstalled": HAS_TORCH,
            "cudaAvailable": HAS_CUDA,
            "device": GPU_NAME if HAS_CUDA else "CPU",
        }

    def dataset_info(self) -> dict[str, Any]:
        if self._dataset_cache is not None:
            return self._dataset_cache
        train_path = self.data_dir / "train.csv"
        val_path = self.data_dir / "validation.csv"
        if not train_path.exists():
            return {
                "available": False,
                "trainRows": 0,
                "validationRows": 0,
                "labelCounts": {"CLEAN": 0, "OFFENSIVE": 0, "HATE": 0},
                "path": str(train_path),
            }
        df_train = self._read_csv_file(train_path)
        val_rows = len(self._read_csv_file(val_path)) if val_path.exists() else 0
        counts = df_train["label_id"].value_counts().to_dict()
        info = {
            "available": True,
            "trainRows": int(len(df_train)),
            "validationRows": int(val_rows),
            "labelCounts": {
                "CLEAN": int(counts.get(0, 0)),
                "OFFENSIVE": int(counts.get(1, 0)),
                "HATE": int(counts.get(2, 0)),
            },
            "path": str(train_path),
        }
        self._dataset_cache = info
        return info

    def _read_csv_file(self, path: Path) -> pd.DataFrame:
        df = pd.read_csv(path, encoding="utf-8-sig")
        return self._normalize_dataframe(df)

    def _read_csv_text(self, csv_text: str) -> pd.DataFrame:
        df = pd.read_csv(io.StringIO(csv_text))
        return self._normalize_dataframe(df)

    def _normalize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        cols = {c.strip().lower(): c for c in df.columns}
        text_col = cols.get("free_text") or cols.get("text") or cols.get("content")
        label_col = cols.get("label_id") or cols.get("label")
        if not text_col or not label_col:
            raise ValueError(
                "File CSV cần có cột 'free_text' (hoặc 'text') và cột 'label_id' (hoặc 'label' gồm 0, 1, 2)."
            )
        out = pd.DataFrame(
            {
                "free_text": df[text_col].astype(str).map(clean_text),
                "label_id": pd.to_numeric(df[label_col], errors="coerce"),
            }
        )
        out = out.dropna(subset=["label_id"])
        out["label_id"] = out["label_id"].astype(int)
        out = out[(out["free_text"].str.len() > 0) & (out["label_id"].isin([0, 1, 2]))]
        return out.reset_index(drop=True)

    def list_models(self) -> dict[str, Any]:
        with self._lock:
            models: list[dict[str, Any]] = []
            seen: set[str] = set()

            # Built-in project model slots: ViSoBERT, PhoBERT, Qwen 2.5 3B
            for arch_id, arch in ARCHITECTURES.items():
                slot_dir = self.models_dir / arch_id
                ready = has_hf_checkpoint(slot_dir)
                meta_path = slot_dir / "metadata.json"
                meta = (
                    json.loads(meta_path.read_text(encoding="utf-8"))
                    if meta_path.exists()
                    else {}
                )
                seen.add(arch_id)
                models.append(
                    {
                        "id": arch_id,
                        "name": meta.get("name", arch["name"]),
                        "architecture": arch_id,
                        "baseModel": arch["baseModel"],
                        "version": meta.get("version") or ("checkpoint" if ready else None),
                        "status": "ACTIVE"
                        if arch_id == self._active_model_id
                        else ("AVAILABLE" if ready else "NOT_INSTALLED"),
                        "artifactsReady": ready,
                        "description": arch["description"],
                        "detail": None
                        if ready
                        else f"Đặt checkpoint đã xuất từ notebook (trainer.save_model) vào ML/content-moderation/models/{arch_id}/ hoặc huấn luyện trực tiếp ở trên.",
                        "metrics": meta.get("metrics"),
                        "trainedAt": meta.get("trainedAt"),
                    }
                )

            # Any additional trained version folders inside models/
            for child in sorted(self.models_dir.iterdir()):
                if not child.is_dir() or child.name in seen:
                    continue
                if has_hf_checkpoint(child):
                    meta_path = child / "metadata.json"
                    meta = (
                        json.loads(meta_path.read_text(encoding="utf-8"))
                        if meta_path.exists()
                        else {}
                    )
                    models.append(
                        {
                            "id": child.name,
                            "name": meta.get("name", child.name),
                            "architecture": meta.get("architecture", "transformer"),
                            "baseModel": meta.get("baseModel"),
                            "version": meta.get("version", "custom"),
                            "status": "ACTIVE"
                            if child.name == self._active_model_id
                            else "AVAILABLE",
                            "artifactsReady": True,
                            "description": meta.get("description", ""),
                            "detail": None,
                            "metrics": meta.get("metrics"),
                            "trainedAt": meta.get("trainedAt"),
                        }
                    )

            return {
                "activeModelId": self._active_model_id,
                "activeModel": self.active_model(),
                "runtime": self.runtime_info(),
                "sensitivity": SENSITIVITY_PRESETS[self._sensitivity],
                "sensitivityPresets": list(SENSITIVITY_PRESETS.values()),
                "trainingPresets": list(TRAINING_PRESETS.values()),
                "architectures": list(ARCHITECTURES.values()),
                "dataset": self.dataset_info(),
                "models": models,
            }

    def active_model(self) -> dict[str, Any] | None:
        with self._lock:
            if not self._active_meta:
                return None
            return {
                **self._active_meta,
                "status": "ACTIVE",
                "artifactsReady": True,
                "sensitivity": SENSITIVITY_PRESETS[self._sensitivity],
            }

    def activate(self, model_id: str, sensitivity: str | None = None) -> dict[str, Any]:
        with self._lock:
            if sensitivity is not None:
                if sensitivity not in SENSITIVITY_PRESETS:
                    raise ValueError(f"Mức độ nhạy không hợp lệ: {sensitivity}")
                self._sensitivity = sensitivity
            meta = self._try_load_model(model_id)
            self._save_state()
            return {
                **meta,
                "status": "ACTIVE",
                "artifactsReady": True,
                "sensitivity": SENSITIVITY_PRESETS[self._sensitivity],
            }

    def set_sensitivity(self, sensitivity: str) -> dict[str, Any]:
        with self._lock:
            if sensitivity not in SENSITIVITY_PRESETS:
                raise ValueError(f"Mức độ nhạy không hợp lệ: {sensitivity}")
            self._sensitivity = sensitivity
            self._save_state()
            return SENSITIVITY_PRESETS[self._sensitivity]

    def predict(self, text: str) -> dict[str, Any]:
        with self._lock:
            if self._active_model is None or self._active_tokenizer is None or self._active_meta is None:
                raise RuntimeError("NO_ACTIVE_MODEL")
            model = self._active_model
            tokenizer = self._active_tokenizer
            meta = self._active_meta
            preset = SENSITIVITY_PRESETS[self._sensitivity]

        started = time.perf_counter()
        cleaned = clean_text(text)
        if not cleaned:
            return {
                "modelId": meta["id"],
                "modelName": meta["name"],
                "modelVersion": meta.get("version") or "checkpoint",
                "label": 0,
                "labelName": "CLEAN",
                "confidence": 1.0,
                "probabilities": {"CLEAN": 1.0, "OFFENSIVE": 0.0, "HATE": 0.0},
                "inferenceMs": round((time.perf_counter() - started) * 1000, 2),
                "sensitivity": preset["id"],
            }

        device = next(model.parameters()).device
        encoded = tokenizer(
            cleaned, truncation=True, max_length=256, return_tensors="pt"
        ).to(device)
        with torch.no_grad():
            logits = model(**encoded).logits
            probs = torch.softmax(logits, dim=-1)[0].cpu().tolist()

        p_clean = float(probs[0]) if len(probs) > 0 else 0.0
        p_off = float(probs[1]) if len(probs) > 1 else 0.0
        p_hate = float(probs[2]) if len(probs) > 2 else 0.0
        off_th = float(preset["offensiveThreshold"])
        hate_th = float(preset["hateThreshold"])

        if p_hate >= hate_th and p_hate >= p_off:
            label, confidence = 2, p_hate
        elif p_off >= off_th:
            label, confidence = 1, p_off
        elif (p_off + p_hate) >= max(off_th, hate_th) + 0.15:
            label = 2 if p_hate >= p_off else 1
            confidence = p_off + p_hate
        else:
            label, confidence = 0, p_clean

        return {
            "modelId": meta["id"],
            "modelName": meta["name"],
            "modelVersion": meta.get("version") or "checkpoint",
            "label": label,
            "labelName": LABEL_NAMES[label],
            "confidence": round(confidence, 4),
            "probabilities": {
                "CLEAN": round(p_clean, 4),
                "OFFENSIVE": round(p_off, 4),
                "HATE": round(p_hate, 4),
            },
            "inferenceMs": round((time.perf_counter() - started) * 1000, 2),
            "sensitivity": preset["id"],
        }

    def start_training(
        self,
        architecture: str,
        training_preset: str = "STANDARD",
        display_name: str | None = None,
        use_default_dataset: bool = True,
        feedback_samples: list[dict[str, Any]] | None = None,
        extra_csv: str | None = None,
        auto_activate: bool = False,
    ) -> dict[str, Any]:
        if architecture not in ARCHITECTURES:
            raise ValueError(f"Mô hình không hỗ trợ: {architecture}")
        if not ARCHITECTURES[architecture]["trainable"]:
            raise ValueError(
                f"{ARCHITECTURES[architecture]['shortName']} dùng ở chế độ suy luận/checkpoint. Hãy chọn ViSoBERT hoặc PhoBERT để fine-tune trực tiếp."
            )
        if training_preset not in TRAINING_PRESETS:
            training_preset = "STANDARD"

        job_id = str(uuid.uuid4())
        arch_info = ARCHITECTURES[architecture]
        version = datetime.now(timezone.utc).strftime("v%Y%m%d-%H%M%S")
        model_id = f"{architecture}_{version.lower().replace('-', '')}"
        name = (display_name or "").strip() or f"{arch_info['shortName']} ({version})"

        job = {
            "jobId": job_id,
            "modelId": model_id,
            "modelName": name,
            "architecture": architecture,
            "preset": training_preset,
            "status": "QUEUED",
            "stage": "Đang khởi tạo tiến trình fine-tune…",
            "progress": 5,
            "startedAt": now_iso(),
            "finishedAt": None,
            "error": None,
            "metrics": None,
            "trainSamples": 0,
            "valSamples": 0,
            "feedbackSamples": len(feedback_samples or []),
            "autoActivated": False,
        }
        with self._lock:
            self._jobs[job_id] = job

        thread = threading.Thread(
            target=self._run_training,
            args=(
                job_id,
                model_id,
                name,
                version,
                architecture,
                TRAINING_PRESETS[training_preset],
                use_default_dataset,
                feedback_samples or [],
                extra_csv,
                auto_activate,
            ),
            daemon=True,
        )
        thread.start()
        return dict(job)

    def _update_job(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(fields)

    def _run_training(
        self,
        job_id: str,
        model_id: str,
        name: str,
        version: str,
        architecture: str,
        preset: dict[str, Any],
        use_default_dataset: bool,
        feedback_samples: list[dict[str, Any]],
        extra_csv: str | None,
        auto_activate: bool,
    ) -> None:
        started = time.perf_counter()
        try:
            if not HAS_TORCH:
                raise RuntimeError(
                    "Máy chủ hiện chưa cài PyTorch & HuggingFace Transformers. Hãy cài `torch`, `transformers`, `datasets`, `accelerate` (khuyên dùng máy có GPU) hoặc đặt checkpoint đã train từ notebook vào ML/content-moderation/models/"
                    + architecture
                    + "/ rồi bấm Làm mới."
                )

            self._update_job(
                job_id,
                status="RUNNING",
                stage="Bước 1/4: Đang đọc và làm sạch dữ liệu ViHSD…",
                progress=15,
            )
            frames: list[pd.DataFrame] = []
            val_df: pd.DataFrame | None = None

            if use_default_dataset:
                train_path = self.data_dir / "train.csv"
                val_path = self.data_dir / "validation.csv"
                if not train_path.exists():
                    raise FileNotFoundError(
                        f"Không tìm thấy bộ dữ liệu mặc định tại {train_path}"
                    )
                frames.append(self._read_csv_file(train_path))
                if val_path.exists():
                    val_df = self._read_csv_file(val_path)

            if extra_csv and extra_csv.strip():
                frames.append(self._read_csv_text(extra_csv))

            if feedback_samples:
                fb_rows = [
                    {"free_text": clean_text(str(s.get("text", ""))), "label_id": int(s["label"])}
                    for s in feedback_samples
                    if clean_text(str(s.get("text", ""))) and s.get("label") in (0, 1, 2)
                ]
                if fb_rows:
                    frames.append(pd.DataFrame(fb_rows))

            if not frames:
                raise ValueError("Chưa có dữ liệu huấn luyện nào được chọn.")

            train_df = pd.concat(frames, ignore_index=True)
            if val_df is None or len(val_df) < 10:
                val_df = train_df.sample(frac=0.15, random_state=42)
                train_df = train_df.drop(val_df.index).reset_index(drop=True)
                val_df = val_df.reset_index(drop=True)

            self._update_job(
                job_id,
                stage=f"Bước 2/4: Đang nạp mô hình gốc {ARCHITECTURES[architecture]['baseModel']}…",
                progress=30,
                trainSamples=int(len(train_df)),
                valSamples=int(len(val_df)),
            )

            base_model = ARCHITECTURES[architecture]["baseModel"]
            tokenizer = AutoTokenizer.from_pretrained(base_model)
            model = AutoModelForSequenceClassification.from_pretrained(
                base_model, num_labels=3
            )

            class TextDataset(torch.utils.data.Dataset):
                def __init__(self, texts: list[str], labels: list[int]):
                    self.enc = tokenizer(
                        texts, truncation=True, padding=True, max_length=128
                    )
                    self.labels = labels

                def __len__(self) -> int:
                    return len(self.labels)

                def __getitem__(self, idx: int) -> dict[str, Any]:
                    item = {k: torch.tensor(v[idx]) for k, v in self.enc.items()}
                    item["labels"] = torch.tensor(self.labels[idx], dtype=torch.long)
                    return item

            train_ds = TextDataset(
                train_df["free_text"].tolist(), train_df["label_id"].tolist()
            )
            val_ds = TextDataset(
                val_df["free_text"].tolist(), val_df["label_id"].tolist()
            )

            out_dir = self.models_dir / model_id
            out_dir.mkdir(parents=True, exist_ok=True)

            self._update_job(
                job_id,
                stage=f"Bước 3/4: Đang fine-tune {ARCHITECTURES[architecture]['shortName']} ({preset['epochs']} vòng học)…",
                progress=55,
            )

            args = TrainingArguments(
                output_dir=str(out_dir / "checkpoints"),
                num_train_epochs=preset["epochs"],
                learning_rate=preset["learningRate"],
                per_device_train_batch_size=preset["batchSize"],
                per_device_eval_batch_size=32,
                eval_strategy="epoch",
                save_strategy="no",
                logging_steps=50,
                report_to="none",
            )
            trainer = Trainer(
                model=model,
                args=args,
                train_dataset=train_ds,
                eval_dataset=val_ds,
            )
            trainer.train()

            self._update_job(
                job_id,
                stage="Bước 4/4: Đang đánh giá trên tập kiểm thử & lưu mô hình…",
                progress=88,
            )
            preds_output = trainer.predict(val_ds)
            y_pred = preds_output.predictions.argmax(axis=-1)
            y_true = val_df["label_id"].to_numpy()

            from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

            acc = float(accuracy_score(y_true, y_pred))
            macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
            per_class = f1_score(
                y_true, y_pred, labels=[0, 1, 2], average=None, zero_division=0
            )
            cm = confusion_matrix(y_true, y_pred, labels=[0, 1, 2])
            toxic_total = int(cm[1].sum() + cm[2].sum())
            toxic_caught = int(cm[1, 1] + cm[1, 2] + cm[2, 1] + cm[2, 2])
            toxic_recall = float(toxic_caught / toxic_total) if toxic_total > 0 else 0.0
            clean_total = int(cm[0].sum())
            false_positives = int(cm[0, 1] + cm[0, 2])
            false_positive_rate = (
                float(false_positives / clean_total) if clean_total > 0 else 0.0
            )

            trainer.save_model(str(out_dir))
            tokenizer.save_pretrained(str(out_dir))

            metrics = {
                "accuracy": round(acc, 4),
                "macroF1": round(macro_f1, 4),
                "cleanF1": round(float(per_class[0]), 4),
                "offensiveF1": round(float(per_class[1]), 4),
                "hateF1": round(float(per_class[2]), 4),
                "toxicRecall": round(toxic_recall, 4),
                "falsePositiveRate": round(false_positive_rate, 4),
                "trainSamples": int(len(train_df)),
                "valSamples": int(len(val_df)),
                "feedbackSamples": len(feedback_samples),
                "durationSeconds": round(time.perf_counter() - started, 2),
            }
            meta = {
                "id": model_id,
                "name": name,
                "architecture": architecture,
                "baseModel": base_model,
                "version": version,
                "trainedAt": now_iso(),
                "metrics": metrics,
                "description": ARCHITECTURES[architecture]["description"],
            }
            (out_dir / "metadata.json").write_text(
                json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
            )

            activated = False
            if auto_activate or self._active_model_id is None:
                self.activate(model_id)
                activated = True

            self._update_job(
                job_id,
                status="COMPLETED",
                stage="Hoàn tất! Mô hình đã sẵn sàng sử dụng.",
                progress=100,
                finishedAt=now_iso(),
                metrics=metrics,
                autoActivated=activated,
            )
        except Exception as exc:
            self._update_job(
                job_id,
                status="FAILED",
                stage="Huấn luyện chưa thể thực hiện.",
                progress=100,
                finishedAt=now_iso(),
                error=str(exc),
            )

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            return sorted(
                self._jobs.values(),
                key=lambda item: item.get("startedAt") or "",
                reverse=True,
            )[:20]

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job else None
