"""CPU inference only; all tokenizer data and trained weights come from the bundle."""
import importlib.util
import unicodedata


def build_preprocessor(folder, steps):
    operations = {"strip": str.strip, "lower": str.lower,
                  "nfc": lambda text: unicodedata.normalize("NFC", text),
                  "collapse_whitespace": lambda text: " ".join(text.split())}
    if "custom" in steps:
        spec = importlib.util.spec_from_file_location("topic_bundle_preprocess", folder / "preprocess.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        operations["custom"] = module.preprocess
    def apply(text):
        for step in steps:
            text = operations[step](text)
        if not isinstance(text, str):
            raise ValueError("Preprocessing phải trả về chuỗi")
        return text
    return apply


def read_checkpoint(path, m):
    import torch

    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    if checkpoint["run_id"] != m["runId"]:
        raise ValueError("Checkpoint khác lần train trong manifest")
    return checkpoint


def load_bilstm_pt(folder, m):
    import math
    import torch
    from torch import nn

    checkpoint = read_checkpoint(folder / "model.pt", m)
    if (checkpoint["labels"] != m["labels"] or checkpoint["max_len"] != m["maxLength"]
            or not math.isclose(checkpoint["threshold"], m["threshold"])
            or m["preprocessing"] != ["lower"]):
        raise ValueError("Cấu hình BiLSTM khác checkpoint")
    vocab = checkpoint["vocab"]
    model = nn.Module()
    model.embedding = nn.Embedding(len(vocab), 128, padding_idx=0)
    model.lstm = nn.LSTM(128, 64, batch_first=True, bidirectional=True)
    model.classifier = nn.Linear(128, 15)
    model.load_state_dict(checkpoint["model_state"], strict=True)
    model.eval()

    @torch.inference_mode()
    def forward(text):
        ids = [vocab.get(word, 1) for word in text.split()[:m["maxLength"]]] or [1]
        embedded = model.embedding(torch.tensor([ids]))
        packed = nn.utils.rnn.pack_padded_sequence(embedded, [len(ids)], batch_first=True)
        _, (hidden, _) = model.lstm(packed)
        return model.classifier(torch.cat((hidden[-2], hidden[-1]), dim=1))[0].tolist()
    return forward


def load_bilstm(folder, m):
    if m.get("format") == "pytorch":
        return load_bilstm_pt(folder, m)
    import numpy as np
    from onnxruntime import InferenceSession
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=m["maxLength"], direction=m["truncationSide"])
    if m["padding"] == "max_length":
        padding = tokenizer.padding
        if padding is None:
            raise ValueError("tokenizer.json cần lưu pad token và pad ID đã train")
        tokenizer.enable_padding(length=m["maxLength"], direction=m["paddingSide"],
                                 pad_id=padding["pad_id"], pad_token=padding["pad_token"],
                                 pad_type_id=padding["pad_type_id"])
    else:
        tokenizer.no_padding()
    session = InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])
    inputs = {arg.name: arg.type for arg in session.get_inputs()}
    dtypes = {"tensor(int32)": np.int32, "tensor(int64)": np.int64}
    if ("input_ids" not in inputs or set(inputs) - {"input_ids", "attention_mask"} or
            any(t not in dtypes for t in inputs.values()) or len(session.get_outputs()) != 1):
        raise ValueError("Chữ ký ONNX không khớp bundle BiLSTM")
    def forward(text):
        encoded = tokenizer.encode(text)
        values = {"input_ids": encoded.ids, "attention_mask": encoded.attention_mask}
        feed = {name: np.asarray([values[name]], dtype=dtypes[t]) for name, t in inputs.items()}
        output = session.run(None, feed)[0]
        if output.shape != (1, 15):
            raise ValueError("Cần đầu ra [1, 15]")
        return output[0].tolist()
    return forward


def load_transformer(folder, m):
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    local = {"local_files_only": True, "trust_remote_code": False}
    if m.get("format") == "pytorch":
        from transformers import XLMRobertaConfig, XLMRobertaForSequenceClassification

        final = folder / "final"
        # ViSoBERT exports BOS/EOS twice. Transformers 4 expects a mapping here.
        tokenizer = AutoTokenizer.from_pretrained(final, use_fast=m["useFast"],
                                                  extra_special_tokens={}, **local)
        model = XLMRobertaForSequenceClassification(
            XLMRobertaConfig.from_pretrained(final, local_files_only=True))
        checkpoint = read_checkpoint(folder / "best.pt", m)
        model.load_state_dict(checkpoint["model_state"], strict=True)
        diagnostics = {}
    else:
        tokenizer = AutoTokenizer.from_pretrained(folder, use_fast=m["useFast"], **local)
        model, diagnostics = AutoModelForSequenceClassification.from_pretrained(
            folder, use_safetensors=True, output_loading_info=True, **local)
    if tokenizer.is_fast != m["useFast"]:
        raise ValueError("Không nạp được loại tokenizer đã train")
    tokenizer.padding_side = m["paddingSide"]
    tokenizer.truncation_side = m["truncationSide"]
    if model.config.num_labels != 15 or any(diagnostics.get(key) for key in (
            "missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")):
        raise ValueError("Checkpoint thiếu head phân loại hoặc kiến trúc không khớp")
    model.eval()
    def forward(text):
        inputs = tokenizer(text, truncation=True, max_length=m["maxLength"],
                           padding=m["padding"], return_tensors="pt")
        with torch.inference_mode():
            logits = model(**inputs).logits
        if tuple(logits.shape) != (1, 15):
            raise ValueError("Cần đầu ra [1, 15]")
        return logits[0].float().tolist()
    return forward


def load_pytorch_vocab(folder, m):
    import json
    import numpy as np
    import torch
    import torch.nn as nn

    vocab = json.loads((folder / "vocab.json").read_text(encoding="utf-8"))
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    arch = meta["architecture"]
    num_labels = len(m["labels"])
    max_len = m["maxLength"]
    model_id = m["modelId"]

    if model_id == "bilstm_2layer":
        class BiLSTMClassifier(nn.Module):
            def __init__(self):
                super().__init__()
                self.embedding = nn.Embedding(len(vocab), arch["embed_dim"], padding_idx=0)
                self.embed_drop = nn.Dropout(0.3)
                nl = arch["num_layers"]
                self.lstm = nn.LSTM(
                    arch["embed_dim"], arch["hidden_size"], num_layers=nl, batch_first=True,
                    bidirectional=True, dropout=min(arch["dropout"], 0.3) if nl > 1 else 0.0,
                )
                self.dropout = nn.Dropout(arch["dropout"])
                self.fc = nn.Linear(arch["hidden_size"] * 4, num_labels)

            def forward(self, input_ids, lengths):
                x = self.embed_drop(self.embedding(input_ids))
                packed = nn.utils.rnn.pack_padded_sequence(
                    x, lengths.detach().cpu(), batch_first=True, enforce_sorted=False
                )
                packed_out, _ = self.lstm(packed)
                out, _ = nn.utils.rnn.pad_packed_sequence(
                    packed_out, batch_first=True, total_length=input_ids.size(1)
                )
                positions = torch.arange(out.size(1), device=out.device).unsqueeze(0)
                valid = positions < lengths.unsqueeze(1)
                mean_pool = (out * valid.unsqueeze(2)).sum(dim=1) / lengths.unsqueeze(1).clamp(min=1).to(out.dtype)
                max_pool = out.masked_fill(~valid.unsqueeze(2), torch.finfo(out.dtype).min).amax(dim=1)
                return self.fc(self.dropout(torch.cat([mean_pool, max_pool], dim=1)))

        model = BiLSTMClassifier()
        min_len = 1
    elif model_id == "textcnn_1d":
        kernel_sizes = list(arch["kernel_sizes"])

        class TextCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.kernel_sizes = kernel_sizes
                self.embedding = nn.Embedding(len(vocab), arch["embed_dim"], padding_idx=0)
                self.embed_drop = nn.Dropout(0.3)
                self.convs = nn.ModuleList([
                    nn.Sequential(
                        nn.Conv1d(arch["embed_dim"], arch["num_filters"], kernel_size=k),
                        nn.BatchNorm1d(arch["num_filters"]),
                        nn.ReLU(),
                    )
                    for k in self.kernel_sizes
                ])
                self.dropout = nn.Dropout(arch["dropout"])
                self.fc = nn.Linear(arch["num_filters"] * len(self.kernel_sizes), num_labels)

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

        model = TextCNN()
        min_len = max(kernel_sizes)
    else:
        raise ValueError(f"Không hỗ trợ model PyTorch: {model_id}")

    state = torch.load(folder / "model.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.eval()

    def forward(text):
        ids = [vocab.get(tok, 1) for tok in text.split()[:max_len]] or [1]
        width = max(len(ids), min_len)
        padded = np.zeros((1, width), dtype=np.int64)
        padded[0, :len(ids)] = ids
        with torch.inference_mode():
            logits = model(torch.from_numpy(padded), torch.tensor([len(ids)], dtype=torch.long))
        if tuple(logits.shape) != (1, 15):
            raise ValueError("Cần đầu ra [1, 15]")
        return logits[0].float().tolist()

    return forward


def load_sklearn(folder, m):
    import joblib

    bundle = joblib.load(folder / "model.joblib")
    vectorizer = bundle["vectorizer"]
    classifiers = bundle["classifiers"]
    if len(classifiers) != 15:
        raise ValueError("Model scikit-learn phải có đúng 15 bộ phân loại")

    def forward(text):
        features = vectorizer.transform([text])
        probs = []
        for clf in classifiers:
            if clf is None:
                probs.append(0.0)
            else:
                probs.append(float(clf.predict_proba(features)[0, 1]))
        return probs

    return forward


def load(folder, manifest):
    preprocess = build_preprocessor(folder, manifest["preprocessing"])
    mid = manifest["modelId"]
    if mid == "bilstm":
        build = load_bilstm
    elif mid in ("bilstm_2layer", "textcnn_1d"):
        build = load_pytorch_vocab
    elif mid == "tfidf_logreg":
        build = load_sklearn
    else:
        build = load_transformer
    predict = build(folder, manifest)
    return lambda text: predict(preprocess(text))
