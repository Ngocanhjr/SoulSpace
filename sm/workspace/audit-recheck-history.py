import hashlib
import json
from pathlib import Path
import subprocess
import sys

WORKSPACE = Path(__file__).resolve().parent
CATALOG = WORKSPACE.parent / "Perfective_Maintenance"
OUT = CATALOG / "Kiem-chung-bo-sung"
FEATURES = ("HT01", "HT02", "HT03")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def old_evidence():
    original = []
    for feature in FEATURES:
        for phase in ("Before", "After", "Changes"):
            original.extend(path for path in sorted((CATALOG / feature / phase).rglob("*")) if path.is_file())
    return {path.relative_to(CATALOG).as_posix(): sha(path) for path in original}


def main():
    manifest = OUT / "SHA256-minh-chung-ban-dau.json"
    actual = old_evidence()
    if not manifest.exists():
        manifest.write_text(json.dumps(actual, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert json.loads(manifest.read_text(encoding="utf-8")) == actual
    subprocess.run([sys.executable, str(WORKSPACE / "audit.py")], check=True)
    print(f"{len(actual)} initial evidence files with unchanged SHA-256.")


if __name__ == "__main__":
    main()

