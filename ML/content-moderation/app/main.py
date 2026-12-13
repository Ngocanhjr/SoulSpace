from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .service import ModerationManager

app = FastAPI(title="SoulSpace Content Moderation Service", version="1.0.0")
manager = ModerationManager()


class PredictRequest(BaseModel):
    text: str = Field(..., max_length=10000)


class ActivateRequest(BaseModel):
    modelId: str = Field(..., min_length=1, max_length=120)
    sensitivity: str | None = None


class SensitivityRequest(BaseModel):
    sensitivity: str


class FeedbackSample(BaseModel):
    text: str
    label: int = Field(..., ge=0, le=2)


class TrainRequest(BaseModel):
    architecture: str = "visobert"
    trainingPreset: str = "STANDARD"
    displayName: str | None = None
    useDefaultDataset: bool = True
    feedbackSamples: list[FeedbackSample] = Field(default_factory=list)
    extraCsv: str | None = None
    autoActivate: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    active = manager.active_model()
    return {
        "status": "UP",
        "activeModelId": active["id"] if active else None,
        "datasetAvailable": manager.dataset_info()["available"],
    }


@app.get("/models")
def models() -> dict[str, Any]:
    return manager.list_models()


@app.get("/models/active")
def active_model() -> dict[str, Any]:
    active = manager.active_model()
    if not active:
        raise HTTPException(status_code=404, detail="Chưa có mô hình kiểm duyệt nào đang hoạt động.")
    return active


@app.post("/models/activate")
def activate(req: ActivateRequest) -> dict[str, Any]:
    try:
        return manager.activate(req.modelId, req.sensitivity)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/settings/sensitivity")
def update_sensitivity(req: SensitivityRequest) -> dict[str, Any]:
    try:
        return manager.set_sensitivity(req.sensitivity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/predict")
def predict(req: PredictRequest) -> dict[str, Any]:
    try:
        return manager.predict(req.text)
    except RuntimeError as exc:
        if str(exc) == "NO_ACTIVE_MODEL":
            raise HTTPException(
                status_code=503,
                detail="Chưa có mô hình kiểm duyệt nào được kích hoạt. Hãy huấn luyện và áp dụng một mô hình trước.",
            )
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/dataset/info")
def dataset_info() -> dict[str, Any]:
    return manager.dataset_info()


@app.post("/train")
def start_train(req: TrainRequest) -> dict[str, Any]:
    try:
        return manager.start_training(
            architecture=req.architecture,
            training_preset=req.trainingPreset,
            display_name=req.displayName,
            use_default_dataset=req.useDefaultDataset,
            feedback_samples=[s.model_dump() for s in req.feedbackSamples],
            extra_csv=req.extraCsv,
            auto_activate=req.autoActivate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/train/jobs")
def list_jobs() -> list[dict[str, Any]]:
    return manager.list_jobs()


@app.get("/train/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    job = manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tiến trình huấn luyện.")
    return job
