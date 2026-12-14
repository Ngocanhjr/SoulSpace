import json
import unicodedata
from pathlib import Path
import joblib
import numpy as np

class TopicClassifier:
    def __init__(self, model_dir):
        folder = Path(model_dir)
        self.info = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.labels = self.info["label_names"]
        self.thresholds = np.asarray(self.info["thresholds"])
        bundle = joblib.load(folder / "model.joblib")
        self.vectorizer = bundle["vectorizer"]
        self.classifiers = bundle["classifiers"]

    def predict(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        if not texts:
            return []
        cleaned = [" ".join(unicodedata.normalize("NFC", str(t)).split()) for t in texts]
        X = self.vectorizer.transform(cleaned)
        probs = np.zeros((X.shape[0], len(self.classifiers)), dtype=np.float64)
        for j, clf in enumerate(self.classifiers):
            if clf is not None:
                probs[:, j] = clf.predict_proba(X)[:, 1]
        results = []
        for row in probs:
            results.append({
                "labels": [label for label, score, threshold in
                    zip(self.labels, row, self.thresholds) if score >= threshold],
                "scores": {label: float(score) for label, score in zip(self.labels, row)},
            })
        return results
