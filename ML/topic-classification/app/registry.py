"""Inspect local training exports without importing an inference runtime."""
import json
import math
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1]
MODELS = json.loads((MODULE / "config/model_registry.json").read_text(encoding="utf-8"))
LABELS = ("hoc_tap", "cong_viec", "tinh_cam", "gia_dinh", "suc_khoe", "cuoc_song",
          "tai_chinh", "cong_nghe", "giai_tri", "the_thao", "du_lich", "am_thuc",
          "lam_dep", "mua_sam", "xa_hoi")


def require_file(path):
    if not path.is_file() or not path.stat().st_size:
        raise FileNotFoundError(f"Thiếu file {path.name}")


def read_json(path):
    require_file(path)
    return json.loads(path.read_text(encoding="utf-8-sig"))


PYTORCH_VOCAB_MODELS = {"bilstm_2layer", "textcnn_1d"}
SKLEARN_MODELS = {"tfidf_logreg"}


def check_sklearn(folder, manifest):
    require_file(folder / "model.joblib")
    if manifest["output"] != "probabilities":
        raise ValueError("Model scikit-learn trả probabilities")


def check_pytorch_vocab(folder, manifest):
    require_file(folder / "model.pt")
    vocab = read_json(folder / "vocab.json")
    if not isinstance(vocab, dict) or len(vocab) < 2:
        raise ValueError("vocab.json không hợp lệ")
    meta = read_json(folder / "metadata.json")
    arch = meta.get("architecture")
    if not isinstance(arch, dict) or "embed_dim" not in arch:
        raise ValueError("metadata.json thiếu thông tin architecture")
    if manifest["output"] != "logits":
        raise ValueError("Model PyTorch trả logits")


def check_transformer(folder, manifest):
    if type(manifest.get("useFast")) is not bool:
        raise ValueError("Thiếu useFast của tokenizer lúc train")
    checkpoint = manifest.get("format") == "pytorch"
    if checkpoint:
        require_file(folder / "best.pt")
        folder = folder / "final"
    config = read_json(folder / "config.json")
    labels = manifest["labels"]
    id2label = {str(i): label for i, label in enumerate(labels)}
    generic = {str(i): f"LABEL_{i}" for i in range(len(labels))}
    if "id2label" in config and config["id2label"] not in (id2label, generic):
        raise ValueError("id2label trong config.json khác manifest")
    if "label2id" in config and config["label2id"] not in (
            {v: int(k) for k, v in id2label.items()}, {v: int(k) for k, v in generic.items()}):
        raise ValueError("label2id trong config.json khác manifest")
    if config.get("num_labels", len(labels)) != len(labels):
        raise ValueError("config.json phải có 15 đầu ra")
    if manifest["output"] != "logits":
        raise ValueError("AutoModelForSequenceClassification trả logits")
    require_file(folder / "tokenizer_config.json")
    token_files = (("sentencepiece.bpe.model",), ("spm.model",), ("tokenizer.model",),
                   ("vocab.txt", "bpe.codes"), ("vocab.json", "merges.txt"))
    if manifest["useFast"]:
        token_files += (("tokenizer.json",),)
    if not any(all((folder / name).is_file() and (folder / name).stat().st_size
                   for name in group) for group in token_files):
        raise FileNotFoundError("Thiếu dữ liệu vocabulary/tokenizer")
    if checkpoint:
        return
    if not (folder / "model.safetensors.index.json").is_file():
        require_file(folder / "model.safetensors")
        return
    shards = read_json(folder / "model.safetensors.index.json").get("weight_map")
    if not isinstance(shards, dict) or not shards:
        raise ValueError("weight_map không hợp lệ")
    for shard in set(shards.values()):
        if not isinstance(shard, str) or Path(shard).name != shard or not shard.endswith(".safetensors"):
            raise ValueError("Tên shard không hợp lệ")
        require_file(folder / shard)


def inspect(root, item):
    folder = root / item["path"]
    info = dict(item, status="NOT_INSTALLED", artifactsReady=False, version=None, tokenizer=None,
                preprocessing=None, labels=None, detail=None)
    try:
        m = read_json(folder / "manifest.json")
        if m["modelId"] != item["id"] or not isinstance(m["version"], str) or not 0 < len(m["version"].strip()) <= 100:
            raise ValueError("modelId/version không hợp lệ")
        labels = m["labels"]
        if not isinstance(labels, list) or len(labels) != len(LABELS) or set(labels) != set(LABELS):
            raise ValueError("labels phải chứa đúng 15 nhãn theo thứ tự đầu ra khi train")
        threshold = m["threshold"]
        if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 < threshold <= 1:
            raise ValueError("Cần threshold xác minh từ kết quả train")
        if item["threshold"] is not None and threshold != item["threshold"]:
            raise ValueError("threshold khác kết quả huấn luyện đã ghi nhận")
        if (m["output"] not in ("probabilities", "logits") or
                type(m["maxLength"]) is not int or not 1 <= m["maxLength"] <= 65536 or
                m["padding"] not in ("max_length", "longest") or
                any(m[k] not in ("left", "right") for k in ("paddingSide", "truncationSide"))):
            raise ValueError("Cấu hình đầu ra/tokenization không hợp lệ")
        if not isinstance(m["preprocessing"], list) or any(
                step not in ("strip", "lower", "nfc", "collapse_whitespace", "custom")
                for step in m["preprocessing"]):
            raise ValueError("Cần khai báo đúng các bước preprocessing")
        if "custom" in m["preprocessing"]:
            require_file(folder / "preprocess.py")
        checkpoint = m.get("format") == "pytorch"
        if checkpoint and (item["id"] not in ("bilstm", "visobert") or not m.get("runId")
                           or m["output"] != "logits"):
            raise ValueError("Checkpoint PyTorch không hợp lệ")
        if checkpoint and item["id"] == "bilstm":
            require_file(folder / "model.pt")
            tokenizer = "model.pt"
        elif item["id"] == "bilstm":
            require_file(folder / "tokenizer.json")
            require_file(folder / "model.onnx")
            tokenizer = "tokenizer.json"
        elif item["id"] in PYTORCH_VOCAB_MODELS:
            check_pytorch_vocab(folder, m)
            tokenizer = "vocab.json"
        elif item["id"] in SKLEARN_MODELS:
            check_sklearn(folder, m)
            tokenizer = "TfidfVectorizer"
        else:
            check_transformer(folder, m)
            tokenizer = "AutoTokenizer"
        info.update(status="AVAILABLE", artifactsReady=True, version=m["version"], threshold=threshold,
                    labels=labels, preprocessing=m["preprocessing"], tokenizer=tokenizer)
        return info, m
    except FileNotFoundError as exc:
        info["detail"] = str(exc)
    except (KeyError, ValueError, TypeError, AttributeError, OSError) as exc:
        info.update(status="ERROR", detail=f"Artifact không hợp lệ: {exc}")
    return info, None
