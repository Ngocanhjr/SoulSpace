import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
from tokenizers import Tokenizer, models, pre_tokenizers

from app.adapters import load_bilstm, load_transformer


class AdapterTests(unittest.TestCase):
    def test_transformer_rejects_newly_initialized_head(self):
        model = MagicMock()
        model.config.num_labels = 15
        with patch("transformers.AutoTokenizer.from_pretrained") as tokenizer, patch(
                "transformers.AutoModelForSequenceClassification.from_pretrained") as load:
            tokenizer.return_value.is_fast = True
            load.return_value = model, {"missing_keys": ["classifier.out_proj.weight"]}
            with self.assertRaisesRegex(ValueError, "Checkpoint"):
                load_transformer(Path("unused"), dict(useFast=True, paddingSide="right",
                                                      truncationSide="right"))
            self.assertTrue(load.call_args.kwargs["output_loading_info"])
            self.assertTrue(load.call_args.kwargs["local_files_only"])
            self.assertTrue(load.call_args.kwargs["use_safetensors"])
            self.assertFalse(load.call_args.kwargs["trust_remote_code"])
            model.eval.assert_not_called()

    def test_bilstm_exact_ids_padding_direction_and_mask(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tok = Tokenizer(models.WordLevel({"<unk>": 0, "<pad>": 1, "học": 2}, "<unk>"))
            tok.pre_tokenizer = pre_tokenizers.Whitespace()
            tok.enable_padding(pad_id=1, pad_token="<pad>")
            tok.save(str(folder / "tokenizer.json"))
            with patch("onnxruntime.InferenceSession") as load:
                session = load.return_value
                session.get_inputs.return_value = [SimpleNamespace(name=k, type="tensor(int32)")
                                                   for k in ["input_ids", "attention_mask"]]
                session.get_outputs.return_value = [object()]
                session.run.return_value = [np.full((1, 15), 0.5)]
                forward = load_bilstm(folder, dict(maxLength=3, padding="max_length",
                                                  truncationSide="right", paddingSide="left"))
                self.assertEqual([0.5] * 15, forward("học xyz"))
                feed = session.run.call_args.args[1]
                self.assertEqual([[1, 2, 0]], feed["input_ids"].tolist())
                self.assertEqual([[0, 1, 1]], feed["attention_mask"].tolist())
                self.assertEqual(np.int32, feed["input_ids"].dtype)
