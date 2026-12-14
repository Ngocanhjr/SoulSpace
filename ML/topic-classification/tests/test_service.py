import json
import math
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.main import create_app
from app.manager import Manager, ModelError
from app.registry import LABELS


class TopicServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.loader = Mock(return_value=lambda text: [-9] * 13 + [0, 1])
        self.manager = Manager(self.root, self.loader)
        self.http = TestClient(create_app(self.manager))

    def install(self, mid="bilstm", **changes):
        folder = self.root / mid
        folder.mkdir(exist_ok=True)
        manifest = dict(modelId=mid, version="v1", labels=list(reversed(LABELS)),
                        threshold={"bilstm": 0.35, "xlm_roberta": 0.60}.get(mid, 0.4),
                        output="logits", preprocessing=[], maxLength=64, useFast=True,
                        padding="max_length", paddingSide="right", truncationSide="right")
        manifest.update(changes)
        (folder / "manifest.json").write_text(json.dumps(manifest))
        # Sentinels test the inventory only. No generated weights or runtime fallback.
        names = ["model.onnx", "tokenizer.json"] if mid == "bilstm" else [
            "model.safetensors", "tokenizer.json", "tokenizer_config.json", "config.json"]
        for name in names:
            (folder / name).write_text("{}")
        return folder

    def activate(self, mid="bilstm"):
        return self.http.post("/models/activate", json={"modelId": mid})

    def predict(self, **data):
        return self.http.post("/predict/topics", json=dict(
            {"text": "Bài mới", "modelId": "bilstm", "modelVersion": "v1"}, **data))

    def by_id(self, mid):
        return next(m for m in self.manager.models() if m["id"] == mid)

    def test_clean_install(self):
        self.assertEqual(200, self.http.get("/health").status_code)
        models = self.http.get("/models").json()
        self.assertEqual(
            ["phobert_base_v2", "bilstm_2layer", "textcnn_1d", "tfidf_logreg", "bilstm", "phobert_large", "visobert", "xlm_roberta"],
            [m["id"] for m in models],
        )
        self.assertTrue(all(m["status"] == "NOT_INSTALLED" for m in models))
        self.assertTrue(all(m["artifactsReady"] is False for m in models))
        self.assertIsNone(self.by_id("phobert_large")["threshold"])
        self.assertIsNone(self.http.get("/models/active").json())
        self.assertEqual(409, self.activate().status_code)
        self.assertEqual(409, self.predict().status_code)
        self.loader.assert_not_called()

    def test_incomplete_or_inconsistent_artifacts(self):
        folder = self.install()
        (folder / "tokenizer.json").unlink()
        self.assertEqual("NOT_INSTALLED", self.by_id("bilstm")["status"])
        self.install(labels=[LABELS[0]] * 15)
        self.assertEqual("ERROR", self.by_id("bilstm")["status"])
        self.assertFalse(self.by_id("bilstm")["artifactsReady"])
        self.install(threshold=0.8)
        self.assertEqual("ERROR", self.by_id("bilstm")["status"])
        self.install("phobert_large", threshold=None)
        self.assertEqual("ERROR", self.by_id("phobert_large")["status"])
        self.install("visobert", labels=list(LABELS))
        (self.root / "visobert/config.json").write_text(json.dumps(
            {"id2label": dict(enumerate(reversed(LABELS)))}))
        self.assertEqual("ERROR", self.by_id("visobert")["status"])
        self.loader.assert_not_called()

    def test_multilabel_uses_artifact_order_and_sigmoid(self):
        self.install()
        self.assertEqual("AVAILABLE", self.by_id("bilstm")["status"])
        self.assertEqual("ACTIVE", self.activate().json()["status"])
        result = self.predict().json()
        self.assertEqual([LABELS[1], LABELS[0]], result["selected"])
        self.assertEqual(15, len(result["probabilities"]))
        self.assertAlmostEqual(result["probabilities"][LABELS[0]], 1 / (1 + math.exp(-1)))
        self.assertEqual("v1", result["modelVersion"])
        self.assertGreaterEqual(result["inferenceMs"], 0)
        self.assertEqual(409, self.predict(modelVersion="v0").status_code)
        self.assertEqual(422, self.predict(text="   ").status_code)

    def test_calibrated_probabilities_and_no_label(self):
        self.install(output="probabilities")
        self.loader.return_value = lambda _: [0.34] * 15
        self.activate()
        self.assertEqual([], self.predict().json()["selected"])

    def test_failed_probe_keeps_active_and_releases_switch(self):
        self.install()
        self.activate()
        self.install("xlm_roberta", labels=list(LABELS))
        self.loader.return_value = lambda _: [float("nan")] * 15
        self.assertEqual(500, self.activate("xlm_roberta").status_code)
        self.assertEqual("ERROR", self.by_id("xlm_roberta")["status"])
        self.assertTrue(self.by_id("xlm_roberta")["artifactsReady"])
        self.assertEqual("bilstm", self.manager.active()["id"])
        self.assertEqual(200, self.predict().status_code)
        self.loader.return_value = lambda _: [0] * 15
        self.assertEqual("ACTIVE", self.activate("xlm_roberta").json()["status"])
        self.assertEqual("AVAILABLE", self.by_id("bilstm")["status"])

    def test_version_pinned_restore_after_restart(self):
        self.install()
        self.activate()
        restarted = Manager(self.root, self.loader)
        self.assertIsNone(restarted.active())
        with self.assertRaises(ModelError):
            restarted.activate("bilstm", "retired")
        self.assertIsNone(restarted.active())
        self.assertEqual("v1", restarted.activate("bilstm", "v1")["version"])

    def test_loading_visible_old_model_serves_concurrent_switch_rejected(self):
        self.install()
        self.activate()
        self.install("visobert", labels=list(LABELS))
        entered = threading.Event()
        release = threading.Event()
        def load(*_):
            entered.set()
            if not release.wait(5):
                raise TimeoutError()
            return lambda text: [0] * 15
        self.loader.side_effect = load
        with patch("threading.excepthook") as failure:
            thread = threading.Thread(target=self.manager.activate, args=("visobert",))
            thread.start()
            try:
                self.assertTrue(entered.wait(5))
                self.assertEqual("LOADING", self.by_id("visobert")["status"])
                self.assertEqual(409, self.activate().status_code)
                self.assertEqual(409, self.http.post("/models/deactivate").status_code)
                self.assertEqual(200, self.predict().status_code)
            finally:
                release.set()
                thread.join(5)
            failure.assert_not_called()
        self.assertEqual("visobert", self.manager.active()["id"])

    def test_deactivate_for_compensation_keeps_inflight_prediction(self):
        self.install()
        entered = threading.Event()
        release = threading.Event()
        def forward(text):
            if text == "Bài mới":
                entered.set()
                if not release.wait(5):
                    raise TimeoutError()
            return [0] * 15
        self.loader.return_value = forward
        self.activate()
        results = []
        thread = threading.Thread(target=lambda: results.append(self.predict().status_code))
        thread.start()
        try:
            self.assertTrue(entered.wait(5))
            self.assertEqual(204, self.http.post("/models/deactivate").status_code)
            self.assertEqual(204, self.http.post("/models/deactivate").status_code)
            self.assertIsNone(self.manager.active())
            self.assertEqual(409, self.predict().status_code)
        finally:
            release.set()
            thread.join(5)
        self.assertEqual([200], results)

    def test_fault_at_runtime_marks_error(self):
        self.install()
        outputs = iter([[0] * 15, [0] * 14])
        self.loader.return_value = lambda _: next(outputs)
        self.activate()
        self.assertEqual(500, self.predict().status_code)
        self.assertIsNone(self.manager.active())
        self.assertEqual("ERROR", self.by_id("bilstm")["status"])
