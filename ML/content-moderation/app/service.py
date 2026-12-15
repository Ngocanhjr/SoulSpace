from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import torch
    from huggingface_hub import snapshot_download
    from transformers import (
        AutoModelForCausalLM,
        AutoModelForSequenceClassification,
        AutoTokenizer,
    )

    HAS_TORCH = True
    HAS_CUDA = bool(torch.cuda.is_available())
    GPU_NAME = torch.cuda.get_device_name(0) if HAS_CUDA else None
except Exception:
    HAS_TORCH = False
    HAS_CUDA = False
    GPU_NAME = None

try:
    from peft import PeftConfig, PeftModel

    HAS_PEFT = True
except Exception:
    HAS_PEFT = False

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

_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_HF_URL_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?huggingface\.co/([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)(?:/.*)?$",
    re.IGNORECASE,
)
_HF_REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")


def clean_text(text: str) -> str:
    if not isinstance(text, str):
        return ""
    value = _URL_RE.sub(" ", text.strip())
    return _WS_RE.sub(" ", value).strip()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_hf_repo(raw: str) -> str:
    value = (raw or "").strip()
    match = _HF_URL_RE.match(value)
    if match:
        return match.group(1)
    if _HF_REPO_RE.match(value):
        return value
    raise ValueError(
        "Link Hugging Face không hợp lệ. Ví dụ đúng: https://huggingface.co/ten-user/ten-model hoặc ten-user/ten-model"
    )


def slugify_repo(repo: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "_", repo.lower()).strip("_")


def is_lora_adapter(folder: Path) -> bool:
    return (folder / "adapter_config.json").exists() and (
        (folder / "adapter_model.safetensors").exists()
        or (folder / "adapter_model.bin").exists()
    )


def has_hf_checkpoint(folder: Path) -> bool:
    if is_lora_adapter(folder):
        return True
    return (folder / "config.json").exists() and (
        (folder / "model.safetensors").exists()
        or (folder / "pytorch_model.bin").exists()
        or any(folder.glob("model-*.safetensors"))
    )


def load_tokenizer_safe(source: str) -> Any:
    try:
        return AutoTokenizer.from_pretrained(source)
    except Exception:
        return AutoTokenizer.from_pretrained(source, use_fast=False)


class ModerationManager:
    def __init__(self) -> None:
        base_dir = Path(__file__).resolve().parent.parent
        self.models_dir = Path(
            os.environ.get("MODERATION_MODELS_DIR", str(base_dir / "models"))
        )
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.models_dir / "state.json"

        self._lock = threading.RLock()
        self._active_model_id: str | None = None
        self._active_model: Any = None
        self._active_tokenizer: Any = None
        self._active_kind: str = "seq_cls"  # 'seq_cls' | 'causal_lm'
        self._active_meta: dict[str, Any] | None = None
        self._sensitivity: str = "BALANCED"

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
                "Máy chủ hiện chưa cài PyTorch + Transformers. Hãy cài `torch` và `transformers` để nạp và chạy mô hình."
            )
        model_dir = self.models_dir / model_id
        if not has_hf_checkpoint(model_dir):
            raise FileNotFoundError(
                f"Chưa tìm thấy tệp mô hình '{model_id}' trên ổ đĩa."
            )

        device = "cuda" if HAS_CUDA else "cpu"
        dtype = torch.float16 if HAS_CUDA else torch.float32

        if is_lora_adapter(model_dir):
            if not HAS_PEFT:
                raise RuntimeError(
                    "Mô hình này là LoRA adapter nhưng chưa cài thư viện `peft`."
                )
            peft_cfg = PeftConfig.from_pretrained(str(model_dir))
            base_name = peft_cfg.base_model_name_or_path
            tokenizer = load_tokenizer_safe(
                str(model_dir)
                if (model_dir / "tokenizer_config.json").exists()
                else base_name
            )
            task_type = str(getattr(peft_cfg, "task_type", "") or "").upper()
            if "SEQ_CLS" in task_type:
                base_model = AutoModelForSequenceClassification.from_pretrained(
                    base_name, num_labels=3, dtype=dtype
                )
                model = PeftModel.from_pretrained(base_model, str(model_dir))
                kind = "seq_cls"
            else:
                base_model = AutoModelForCausalLM.from_pretrained(
                    base_name, dtype=dtype, low_cpu_mem_usage=True
                )
                model = PeftModel.from_pretrained(base_model, str(model_dir))
                kind = "causal_lm"
        else:
            tokenizer = load_tokenizer_safe(str(model_dir))
            model = AutoModelForSequenceClassification.from_pretrained(str(model_dir))
            kind = "seq_cls"

        model.to(device)
        model.eval()

        meta_path = model_dir / "metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        else:
            meta = {
                "id": model_id,
                "name": model_id,
                "repo": None,
                "version": "lora" if is_lora_adapter(model_dir) else "local",
                "importedAt": now_iso(),
            }

        self._active_model_id = model_id
        self._active_tokenizer = tokenizer
        self._active_model = model
        self._active_kind = kind
        self._active_meta = meta
        return meta

    def runtime_info(self) -> dict[str, Any]:
        return {
            "torchInstalled": HAS_TORCH,
            "cudaAvailable": HAS_CUDA,
            "device": GPU_NAME if HAS_CUDA else "CPU",
        }

    def list_models(self) -> dict[str, Any]:
        with self._lock:
            models: list[dict[str, Any]] = []
            for child in sorted(self.models_dir.iterdir()):
                if not child.is_dir():
                    continue
                if not has_hf_checkpoint(child):
                    continue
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
                        "repo": meta.get("repo"),
                        "version": meta.get("version", "local"),
                        "status": "ACTIVE"
                        if child.name == self._active_model_id
                        else "AVAILABLE",
                        "artifactsReady": True,
                        "importedAt": meta.get("importedAt"),
                    }
                )

            models.sort(key=lambda m: m.get("importedAt") or "", reverse=True)

            return {
                "activeModelId": self._active_model_id,
                "activeModel": self.active_model(),
                "runtime": self.runtime_info(),
                "sensitivity": SENSITIVITY_PRESETS[self._sensitivity],
                "sensitivityPresets": list(SENSITIVITY_PRESETS.values()),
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

    def import_from_huggingface(
        self, raw_repo: str, display_name: str | None = None
    ) -> dict[str, Any]:
        repo = parse_hf_repo(raw_repo)
        if not HAS_TORCH:
            raise RuntimeError(
                "Máy chủ hiện chưa cài PyTorch + Transformers trong .venv."
            )
        model_id = slugify_repo(repo)
        out_dir = self.models_dir / model_id
        out_dir.mkdir(parents=True, exist_ok=True)

        # Tải trực tiếp các file của repo Hugging Face về ổ đĩa (hỗ trợ cả Full Model và LoRA Adapter)
        snapshot_download(
            repo_id=repo,
            local_dir=str(out_dir),
            ignore_patterns=["*.pt", "optimizer*", "scheduler*", "rng_state*"],
        )
        if not has_hf_checkpoint(out_dir):
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError(
                "Repo Hugging Face này không chứa file trọng số hợp lệ (model.safetensors hoặc adapter_model.safetensors)."
            )

        name = (display_name or "").strip() or repo.split("/")[-1]
        meta = {
            "id": model_id,
            "name": name,
            "repo": repo,
            "version": "lora" if is_lora_adapter(out_dir) else "huggingface",
            "importedAt": now_iso(),
        }
        (out_dir / "metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return {**meta, "status": "AVAILABLE", "artifactsReady": True}

    def delete_model(self, model_id: str) -> None:
        with self._lock:
            if "/" in model_id or "\\" in model_id or ".." in model_id:
                raise ValueError("Mã mô hình không hợp lệ.")
            target = self.models_dir / model_id
            if not target.exists() or not target.is_dir():
                raise FileNotFoundError("Không tìm thấy mô hình.")
            if self._active_model_id == model_id:
                self._active_model_id = None
                self._active_model = None
                self._active_tokenizer = None
                self._active_meta = None
                self._save_state()
            shutil.rmtree(target)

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

    def _predict_causal_lm(self, model: Any, tokenizer: Any, cleaned: str) -> tuple[float, float, float]:
        prompt = (
            "Phân loại bình luận tiếng Việt sau vào đúng 1 nhãn (0 = CLEAN, 1 = OFFENSIVE, 2 = HATE). "
            "Chỉ trả lời đúng 1 chữ số 0, 1 hoặc 2.\n"
            f"Bình luận: {cleaned}\nNhãn:"
        )
        device = next(model.parameters()).device
        encoded = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512).to(device)
        with torch.no_grad():
            out = model.generate(**encoded, max_new_tokens=4, do_sample=False)
        gen = tokenizer.decode(out[0][encoded["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        if "2" in gen or "HATE" in gen.upper():
            return 0.05, 0.10, 0.85
        if "1" in gen or "OFFENSIVE" in gen.upper():
            return 0.05, 0.85, 0.10
        return 0.90, 0.05, 0.05

    def predict(self, text: str) -> dict[str, Any]:
        with self._lock:
            if (
                self._active_model is None
                or self._active_tokenizer is None
                or self._active_meta is None
            ):
                raise RuntimeError("NO_ACTIVE_MODEL")
            model = self._active_model
            tokenizer = self._active_tokenizer
            kind = self._active_kind
            meta = self._active_meta
            preset = SENSITIVITY_PRESETS[self._sensitivity]

        started = time.perf_counter()
        cleaned = clean_text(text)
        if not cleaned:
            return {
                "modelId": meta["id"],
                "modelName": meta["name"],
                "modelVersion": meta.get("version") or "local",
                "label": 0,
                "labelName": "CLEAN",
                "confidence": 1.0,
                "probabilities": {"CLEAN": 1.0, "OFFENSIVE": 0.0, "HATE": 0.0},
                "inferenceMs": round((time.perf_counter() - started) * 1000, 2),
                "sensitivity": preset["id"],
            }

        if kind == "causal_lm":
            p_clean, p_off, p_hate = self._predict_causal_lm(model, tokenizer, cleaned)
        else:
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
            "modelVersion": meta.get("version") or "local",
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
