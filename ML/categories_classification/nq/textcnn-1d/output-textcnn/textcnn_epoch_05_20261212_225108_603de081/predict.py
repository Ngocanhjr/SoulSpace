import json
import unicodedata
from pathlib import Path
import numpy as np
import torch
import torch.nn as nn
from underthesea import word_tokenize

class TextCNN(nn.Module):
    def __init__(self, vocab_size, embed_dim, num_filters, kernel_sizes, num_labels, dropout=0.5, pad_idx=0):
        super().__init__()
        self.kernel_sizes = list(kernel_sizes)
        self.embedding = nn.Embedding(vocab_size, embed_dim, padding_idx=pad_idx)
        self.embed_drop = nn.Dropout(0.3)
        self.convs = nn.ModuleList([
            nn.Sequential(nn.Conv1d(embed_dim, num_filters, kernel_size=k), nn.BatchNorm1d(num_filters), nn.ReLU())
            for k in self.kernel_sizes
        ])
        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(num_filters * len(self.kernel_sizes), num_labels)

    def forward(self, input_ids, lengths):
        x = self.embed_drop(self.embedding(input_ids)).transpose(1, 2)
        pooled = []
        for conv, k in zip(self.convs, self.kernel_sizes):
            h = conv(x)
            out_lens = (lengths - k + 1).clamp(min=1)
            positions = torch.arange(h.size(2), device=h.device).unsqueeze(0)
            mask = positions >= out_lens.unsqueeze(1)
            h = h.masked_fill(mask.unsqueeze(1), torch.finfo(h.dtype).min)
            pooled.append(h.amax(dim=2))
        return self.fc(self.dropout(torch.cat(pooled, dim=1)))

class TopicClassifier:
    def __init__(self, model_dir, device=None):
        folder = Path(model_dir)
        self.info = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
        self.labels, self.thresholds = self.info["label_names"], np.asarray(self.info["thresholds"])
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        arch = self.info["architecture"]
        self.model = TextCNN(
            len(self.vocab), arch["embed_dim"], arch["num_filters"],
            arch["kernel_sizes"], len(self.labels), arch["dropout"], pad_idx=0,
        ).to(self.device)
        self.model.load_state_dict(torch.load(folder / "model.pt", map_location=self.device, weights_only=True))
        self.model.eval()

    def predict(self, texts):
        if isinstance(texts, str):
            texts = [texts]
        if not texts:
            return []
        min_len, max_len = max(self.info["architecture"]["kernel_sizes"]), self.info["max_length"]
        encoded = [
            [self.vocab.get(tok, 1) for tok in word_tokenize(" ".join(unicodedata.normalize("NFC", str(t)).split()), format="text").lower().split()[:max_len]] or [1]
            for t in texts
        ]
        results = []
        with torch.inference_mode():
            for start in range(0, len(encoded), 64):
                chunk = encoded[start:start + 64]
                lengths = [len(s) for s in chunk]
                padded = np.zeros((len(chunk), max(max(lengths), min_len)), dtype=np.int64)
                for i, s in enumerate(chunk):
                    padded[i, :len(s)] = s
                logits = self.model(torch.from_numpy(padded).to(self.device), torch.tensor(lengths, dtype=torch.long, device=self.device))
                for row in torch.sigmoid(logits.float()).cpu().numpy():
                    results.append({
                        "labels": [l for l, s, th in zip(self.labels, row, self.thresholds) if s >= th],
                        "scores": {l: float(s) for l, s in zip(self.labels, row)},
                    })
        return results
