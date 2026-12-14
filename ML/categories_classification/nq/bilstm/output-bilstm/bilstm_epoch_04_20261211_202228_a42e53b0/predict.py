import json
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
