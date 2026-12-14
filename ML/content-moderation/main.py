import json
import logging
import os
import unicodedata
from functools import lru_cache
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoConfig, AutoModelForSeq2SeqLM, AutoModelForSequenceClassification, AutoTokenizer
import torch

from catalog import LABELS, MAX_TOKENS, MODELS, MODELS_DIR, SEGMENTER_DIR, is_installed

app = FastAPI(title="SoulSpace Moderation Model Demo")
inference_lock = Lock()
logger = logging.getLogger(__name__)


class PredictionRequest(BaseModel):
    modelId: str
    text: str = Field(max_length=10_000)


@lru_cache(maxsize=1)
def word_segmenter():
    from py_vncorenlp import VnCoreNLP

    working_dir = os.getcwd()
    try:
        return VnCoreNLP(annotators=["wseg"], save_dir=str(SEGMENTER_DIR))
    finally:
        os.chdir(working_dir)


@lru_cache(maxsize=1)
def load_model(model_id):
    folder = MODELS_DIR / model_id
    config = AutoConfig.from_pretrained(folder, local_files_only=True, trust_remote_code=False)
    if tuple(config.id2label.get(i) for i in range(len(LABELS))) != LABELS:
        raise ValueError("Thứ tự nhãn checkpoint không hợp lệ.")
    is_t5 = model_id == "visocial-t5-advanced-la"
    tokenizer = AutoTokenizer.from_pretrained(
        folder, local_files_only=True, trust_remote_code=False, use_fast=model_id == "videberta-baseline"
    )
    loader = AutoModelForSeq2SeqLM if is_t5 else AutoModelForSequenceClassification
    model = loader.from_pretrained(
        folder, config=config, local_files_only=True, trust_remote_code=False, use_safetensors=True
    ).eval()
    adjustment = None
    if is_t5:
        adjustment = json.loads(
            (folder / "logit_adjustment/logit_adjustment_config.json").read_text(encoding="utf-8")
        )
        if tuple(adjustment["labels"]) != LABELS:
            raise ValueError("Thứ tự nhãn Logit Adjustment không hợp lệ.")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return tokenizer, model.to(device), adjustment


def adjusted_label_scores(model, inputs, adjustment):
    encoder_outputs = model.get_encoder()(**inputs, return_dict=True)
    scores = []
    for class_tokens in model.config.hsd_label_tokens:
        target = torch.tensor([class_tokens], device=model.device)
        logits = model(
            encoder_outputs=encoder_outputs,
            attention_mask=inputs["attention_mask"],
            labels=target,
            use_cache=False,
        ).logits.float()
        scores.append(logits.log_softmax(dim=-1).gather(-1, target.unsqueeze(-1)).sum())
    bias = torch.tensor(adjustment["bias"], device=model.device)
    return torch.stack(scores) / adjustment["temperature"] + bias


@app.get("/api/admin/moderation/models")
def list_models():
    return [
        {
            "id": model_id,
            "name": spec["name"],
            "repo": spec["repo"],
            "available": is_installed(model_id),
            "accuracy": spec["accuracy"],
            "macroF1": spec["macro_f1"],
        }
        for model_id, spec in MODELS.items()
    ]


@app.post("/api/admin/moderation/predict")
def predict(request: PredictionRequest):
    model_id = request.modelId
    text = " ".join(unicodedata.normalize("NFC", request.text).split())
    if not text:
        raise HTTPException(422, "Vui lòng nhập nội dung cần kiểm tra.")
    if model_id not in MODELS:
        raise HTTPException(404, "Không tìm thấy mô hình.")
    if not is_installed(model_id):
        raise HTTPException(503, "Chưa tải đủ tệp của mô hình.")

    try:
        with inference_lock, torch.inference_mode():
            if model_id == "phobert-v2-baseline":
                text = " ".join(word_segmenter().word_segment(text)) or text
            tokenizer, model, adjustment = load_model(model_id)
            inputs = tokenizer(text, max_length=MAX_TOKENS, truncation=True, return_tensors="pt").to(model.device)
            if adjustment is None:
                scores = model(**inputs).logits[0].float()
            else:
                scores = adjusted_label_scores(model, inputs, adjustment)
            probabilities = scores.softmax(dim=-1).tolist()
    except Exception as error:
        logger.exception("Prediction failed for %s", model_id)
        raise HTTPException(503, "Không thể chạy mô hình. Xem log dịch vụ kiểm duyệt.") from error

    return {
        "modelId": model_id,
        "label": LABELS[probabilities.index(max(probabilities))],
        "probabilities": dict(zip(LABELS, probabilities, strict=True)),
    }
