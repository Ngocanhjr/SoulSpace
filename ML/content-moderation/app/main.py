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


class ImportRequest(BaseModel):
    repo: str = Field(..., min_length=3, max_length=300)
    name: str | None = None


class SensitivityRequest(BaseModel):
    sensitivity: str


@app.get("/health")
def health() -> dict[str, Any]:
    active = manager.active_model()
    return {
        "status": "UP",
        "activeModelId": active["id"] if active else None,
        "runtime": manager.runtime_info(),
    }


@app.get("/models")
def models() -> dict[str, Any]:
    return manager.list_models()


@app.get("/models/active")
def active_model() -> dict[str, Any]:
    active = manager.active_model()
    if not active:
        raise HTTPException(
            status_code=404, detail="Chưa có mô hình kiểm duyệt nào đang hoạt động."
        )
    return active


@app.post("/models/import")
def import_model(req: ImportRequest) -> dict[str, Any]:
    try:
        return manager.import_from_huggingface(req.repo, req.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Không thể tải mô hình từ Hugging Face: {exc}")


@app.delete("/models/{model_id}")
def delete_model(model_id: str) -> dict[str, Any]:
    try:
        manager.delete_model(model_id)
        return {"deleted": model_id}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/models/activate")
def activate(req: ActivateRequest) -> dict[str, Any]:
    try:
        return manager.activate(req.modelId, req.sensitivity)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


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
                detail="Chưa có mô hình kiểm duyệt nào được kích hoạt. Hãy nạp và áp dụng một mô hình trước.",
            )
        raise HTTPException(status_code=500, detail=str(exc))
