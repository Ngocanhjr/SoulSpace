from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .manager import Manager, ModelError
from .registry import MODULE


class Activation(BaseModel):
    modelId: str = Field(min_length=1, max_length=64)
    expectedVersion: str | None = Field(default=None, min_length=1, max_length=100)


class Prediction(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    modelId: str = Field(min_length=1, max_length=64)
    modelVersion: str = Field(min_length=1, max_length=100)

    @field_validator("text")
    @classmethod
    def require_text(cls, value):
        if not value.strip():
            raise ValueError("Văn bản trống")
        return value


def create_app(manager, default_model=None):
    @asynccontextmanager
    async def lifespan(_app):
        if default_model:
            try:
                manager.activate(default_model)
            except ModelError:
                pass
        yield

    api = FastAPI(title="SoulSpace Topic Classification", lifespan=lifespan)

    @api.exception_handler(ModelError)
    async def on_error(request, exc):
        return JSONResponse(status_code=exc.code, content={"detail": str(exc)})

    @api.get("/health")
    def health():
        return {"status": "UP"}

    api.get("/models")(manager.models)
    api.get("/models/active")(manager.active)
    api.post("/models/deactivate", status_code=204)(manager.deactivate)

    @api.post("/models/activate")
    def activate(body: Activation):
        return manager.activate(body.modelId, body.expectedVersion)

    @api.post("/predict/topics")
    def predict(body: Prediction):
        return manager.predict(body.text, body.modelId, body.modelVersion)

    return api


_default_model = (
    os.environ.get("TOPIC_DEFAULT_MODEL", "phobert_base_v2").strip()
    if os.environ.get("TOPIC_AUTO_ACTIVATE", "1") != "0"
    else None
)
app = create_app(
    Manager(Path(os.environ.get("TOPIC_MODELS_DIR", MODULE / "models"))),
    default_model=_default_model or None,
)
