import json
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
