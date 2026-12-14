import json
from collections import Counter
from pathlib import Path
import re
import subprocess
import sys

from PIL import Image

WORK = Path(__file__).resolve().parent
OUT = WORK.parent / "Perfective_Maintenance/Kiem-chung-bo-sung"
RUN = WORK / "runtime/recheck"
VERSIONS = {"Goc": ("959cecc", ("HT01", "HT02", "HT03")),
            "HT01": ("d5a447d", ("HT01",)), "HT02": ("64a49d1", ("HT02",)),
            "HT03": ("9e9e90d", ("HT03",)), "Tich-hop": ("132d353", ("HT01", "HT02", "HT03"))}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def audit():
    checked = {}
    for label, (commit, features) in VERSIONS.items():
        run = read(OUT / label / "Ket-qua-chay.json")
        assert run["commit"].startswith(commit)
        assert run["java"]["exit_code"] == run["frontend"]["exit_code"] == 0
        if label == "Tich-hop":
            assert run["browser_exit_code"] == 1 and run["bridge_retry_exit_code"] == 0
        else:
            assert run["browser_exit_code"] == 0
        assert run["java"]["tests"] == 76
        assert all(run["java"][key] == 0 for key in ("failures", "errors", "skipped"))
        assert run["frontend"]["node"] == {"tests": 21, "pass": 21, "fail": 0, "skipped": 0}
        assert run["frontend"]["vite_build"]
        phase = "Before" if label == "Goc" else "After"
        tally = Counter()
        for feature in features:
            folder = OUT / label / feature / phase
            cases = read(folder / "Tests/Ket-qua.json")
            assert cases["giai_đoạn"] == phase
            tally.update(record["trạng thái"] for record in cases["ca"])
            api = read(folder / "Logs/API.json")
            assert any(record["method"] == "POST" and record["path"] == "/api/v1/blogs" and
                       record["status"] == 200 for record in api)
            assert not any(record["status"] >= 500 for record in api)
        if label == "Goc":
            assert tally == {"Đạt": 8, "Chưa hỗ trợ": 11}
        else:
            assert tally == {"Đạt": {"HT01": 6, "HT02": 7, "HT03": 6, "Tich-hop": 19}[label]}
        checked[label] = dict(tally)
    assert read(OUT / "Tich-hop/Lien-thong/Ket-qua.json")[0]["trạng thái"] == "Đạt"
    assert read(OUT / "Tich-hop/Lien-thong-luot-1/Ket-qua.json")[0]["trạng thái"] == "Không đạt"
    raw = read(OUT / "Moi-truong/Java-thieu-bootstrap.json")
    methods = {(suite["class"].split(".")[-1], method)
               for suite in raw["suites"] for method in suite["failed_methods"]}
    old = (WORK / "runtime/regression-final-Before.log").read_text(encoding="utf-8")
    assert methods == set(re.findall(r"^\[ERROR\]\s+(\w+Tests)\.([A-Za-z0-9_]+):\d+", old, re.M))
    assert len(methods) == raw["failures"] == 20 and raw["errors"] == 0
    for label in ("Goc", "HT02", "Tich-hop"):
        samples = read(OUT / label / "HT02-do-tho.json")["samples"]
        assert len(samples) == 60
        assert set(row["posts"] for row in samples) == {23 if label == "Goc" else 10}
    new_password = read(RUN / "fixture-identity.json")["password"].encode()
    pngs = list(OUT.rglob("*.png"))
    assert len(pngs) == 26
    for screenshot in pngs:
        with Image.open(screenshot) as image:
            assert image.size == (1440, 960)
            image.verify()
    for path in OUT.rglob("*"):
        if path.is_file() and path.suffix != ".png":
            assert new_password not in path.read_bytes(), path
    subprocess.run([sys.executable, str(WORK / "audit-recheck-history.py")], check=True)
    print(json.dumps(checked, ensure_ascii=False))
    print("Five versions covered, 26 additional real PNGs, 180 benchmark samples.")
    print("The 20 failing Java method names match the first run exactly.")


if __name__ == "__main__":
    audit()

