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


def load_bilstm(folder, m):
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
    tokenizer = AutoTokenizer.from_pretrained(folder, use_fast=m["useFast"], **local)
    if tokenizer.is_fast != m["useFast"]:
        raise ValueError("Không nạp được loại tokenizer đã train")
    tokenizer.padding_side = m["paddingSide"]
    tokenizer.truncation_side = m["truncationSide"]
    model, diagnostics = AutoModelForSequenceClassification.from_pretrained(
        folder, use_safetensors=True, output_loading_info=True, **local)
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


def load(folder, manifest):
    preprocess = build_preprocessor(folder, manifest["preprocessing"])
    build = load_bilstm if manifest["modelId"] == "bilstm" else load_transformer
    predict = build(folder, manifest)
    return lambda text: predict(preprocess(text))
