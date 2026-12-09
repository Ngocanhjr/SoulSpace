import math
import threading
from dataclasses import dataclass
from time import perf_counter
from typing import Callable

from . import adapters, registry


class ModelError(Exception):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


@dataclass
class Loaded:
    info: dict
    manifest: dict
    forward: Callable

    def predict(self, text):
        started = perf_counter()
        values = self.forward(text)
        labels = self.manifest["labels"]
        if len(values) != len(labels) or not all(math.isfinite(v) for v in values):
            raise ValueError("Đầu ra cần đủ 15 số hữu hạn")
        if self.manifest["output"] == "logits":
            values = [1 / (1 + math.exp(-v)) if v >= 0 else math.exp(v) / (1 + math.exp(v))
                      for v in values]
        if not all(0 <= v <= 1 for v in values):
            raise ValueError("Xác suất nằm ngoài [0,1]")
        scores = dict(zip(labels, values))
        threshold = self.info["threshold"]
        return dict(modelId=self.info["id"], modelVersion=self.info["version"],
                    threshold=threshold, probabilities=scores,
                    selected=[label for label, score in scores.items() if score >= threshold],
                    inferenceMs=(perf_counter() - started) * 1000)


class Manager:
    def __init__(self, root, loader=adapters.load):
        self.root = root
        self.loader = loader
        self._switch = threading.Lock()
        self._state = threading.Lock()
        self._loaded = None
        self._loading = None
        self._errors = {}

    def active(self):
        with self._state:
            return self._loaded.info.copy() if self._loaded else None

    def models(self):
        inventory = [registry.inspect(self.root, item)[0] for item in registry.MODELS]
        with self._state:
            for pos, item in enumerate(inventory):
                key = item["id"]
                if self._loading == key:
                    item["status"] = "LOADING"
                elif self._loaded and self._loaded.info["id"] == key:
                    inventory[pos] = self._loaded.info.copy()
                elif item["status"] == "AVAILABLE" and self._errors.get(key):
                    item.update(status="ERROR", detail=self._errors[key])
        return inventory

    def deactivate(self):
        if not self._switch.acquire(blocking=False):
            raise ModelError(409, "Đang chuyển model")
        try:
            with self._state:
                self._loaded = None
        finally:
            self._switch.release()

    def activate(self, model_id, expected_version=None):
        item = next((entry for entry in registry.MODELS if entry["id"] == model_id), None)
        if item is None:
            raise ModelError(404, "Model không có trong registry")
        if not self._switch.acquire(blocking=False):
            raise ModelError(409, "Đang chuyển model")
        try:
            info, manifest = registry.inspect(self.root, item)
            if manifest is None:
                raise ModelError(409, info["detail"])
            if expected_version is not None and expected_version != info["version"]:
                raise ModelError(409, "Version đã cài khác version yêu cầu")
            with self._state:
                if self._loaded and (model_id, info["version"]) == (
                        self._loaded.info["id"], self._loaded.info["version"]):
                    return self._loaded.info.copy()
                self._loading = model_id
            try:
                candidate = Loaded(info, manifest, self.loader(self.root / item["path"], manifest))
                candidate.predict("Kiểm tra phân loại chủ đề.")
            except Exception as exc:
                # A predictor may include private input or a local path in exceptions.
                message = f"Không nạp hoặc kiểm tra được model ({type(exc).__name__})"
                with self._state:
                    self._errors[model_id] = message
                raise ModelError(500, message) from None
            with self._state:
                info["status"] = "ACTIVE"
                self._loaded = candidate
                self._errors.pop(model_id, None)
                return info.copy()
        finally:
            with self._state:
                self._loading = None
            self._switch.release()

    def predict(self, text, model_id, version):
        # Keep a strong reference for the duration of each in-flight job.
        with self._state:
            loaded = self._loaded
        if not loaded or (loaded.info["id"], loaded.info["version"]) != (model_id, version):
            raise ModelError(409, "Model đang chạy khác model/version yêu cầu")
        try:
            return loaded.predict(text)
        except Exception as exc:
            message = f"Inference thất bại ({type(exc).__name__})"
            with self._state:
                if self._loaded is loaded:
                    self._loaded = None
                    self._errors[model_id] = message
            raise ModelError(500, message) from None
