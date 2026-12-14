import os
from fastapi.testclient import TestClient
from app.main import create_app
from app.manager import Manager
from app.registry import MODULE, LABELS
import unittest

@unittest.skipUnless(os.getenv("TOPIC_TEST_REAL") == "1", "Requires Git LFS weights")
class TrainedModels(unittest.TestCase):
    def test_predict(self):
        client = TestClient(create_app(Manager(MODULE / "models")))
        for mid, threshold in [('bilstm', .35), ('visobert', .4), ('xlm_roberta', .6)]:
            with self.subTest(mid=mid):
                r = client.post('/models/activate', json={'modelId': mid})
                self.assertEqual(r.status_code, 200, r.text)
                self.assertEqual(r.json()['threshold'], threshold)
                for text in ['Mình đang ôn thi cuối kỳ ở trường đại học.', 'Tối nay đá bóng cùng đồng đội trên sân.']:
                    r2 = client.post('/predict/topics', json=dict(modelId=mid, modelVersion=r.json()['version'], text=text))
                    self.assertEqual(r2.status_code, 200, r2.text)
                    data = r2.json()
                    self.assertEqual(set(data['probabilities']), set(LABELS))
                    self.assertEqual(set(data['selected']), {k for k,v in data['probabilities'].items() if v >= threshold})
                    expected = 'hoc_tap' if 'ôn thi' in text else 'the_thao'
                    self.assertIn(expected, data['selected'])
