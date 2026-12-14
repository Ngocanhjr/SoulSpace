from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODELS_DIR = ROOT / "models"
SEGMENTER_DIR = ROOT / "vncorenlp"
LABELS = ("CLEAN", "OFFENSIVE", "HATE")
MAX_TOKENS = 256

MODELS = {
    "visocial-t5-advanced-la": {
        "name": "viSocial-T5 Advanced + LA",
        "repo": "ngocanhjr/viSocial-T5-base-HateSpeech-Advanced-LA",
        "revision": "9e231770c28f06ad0c7e1e95e8f26293de607ad0",
        "weight_bytes": 1_103_769_448,
        "files": ("spiece.model", "logit_adjustment/logit_adjustment_config.json"),
        "accuracy": 0.8380,
        "macro_f1": 0.6629,
    },
    "videberta-baseline": {
        "name": "ViDeBERTa-base Baseline",
        "repo": "ngocanhjr/ViDeBERTa-base-HateSpeech-Baseline",
        "revision": "ec16ef9e90f2456027c393f5022e4e86246bc415",
        "weight_bytes": 737_415_156,
        "files": ("tokenizer.json",),
        "accuracy": 0.7750,
        "macro_f1": 0.4057,
    },
    "phobert-v2-baseline": {
        "name": "PhoBERT-v2 Baseline",
        "repo": "ngocanhjr/PhoBERT-v2-HateSpeech-Baseline",
        "revision": "ec12a4b896fb2ff80398be6dc34679c9e7e9549d",
        "weight_bytes": 540_026_460,
        "files": ("added_tokens.json", "bpe.codes", "vocab.txt"),
        "accuracy": 0.8243,
        "macro_f1": 0.6394,
    },
}

COMMON_FILES = ("config.json", "tokenizer_config.json", "special_tokens_map.json", "model.safetensors")


def is_installed(model_id):
    spec = MODELS[model_id]
    folder = MODELS_DIR / model_id
    return all((folder / name).is_file() for name in (*COMMON_FILES, *spec["files"])) and (
        folder / "model.safetensors"
    ).stat().st_size == spec["weight_bytes"]
