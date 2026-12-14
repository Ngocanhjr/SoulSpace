from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from PIL import Image

WORKSPACE = Path(__file__).resolve().parent
CATALOG = WORKSPACE.parent / "Perfective_Maintenance"
PROJECT = WORKSPACE.parent.parent
CHECKOUT = WORKSPACE / "checkout"
RUNTIME = WORKSPACE / "runtime"
BASE = "959ceccd1b5cbbe299baeac1a7943a76526bb8c0"
FEATURES = ("HT01", "HT02", "HT03")


def git(root, *args, stdin=None):
    return subprocess.check_output(["git", "-C", str(root), *args], input=stdin)


def credential_values():
    fixture = json.loads((RUNTIME / "fixture-identity.json").read_text())
    passwords = [fixture["password"]]
    for name in ("local-db.env", "local-roles.env"):
        for line in (RUNTIME / name).read_text().splitlines():
            key, _, value = line.partition("=")
            if key.endswith("PASSWORD"):
                passwords.append(value)
    return [password.encode() for password in passwords]


def phase_data(folder, phase):
    data = json.loads((folder / phase / "Tests" / "Ket-qua.json").read_text(encoding="utf-8"))
    api_calls = json.loads((folder / phase / "Logs" / "API.json").read_text(encoding="utf-8"))
    system_log = (folder / phase / "Logs" / "Chay-he-thong.txt").read_text(encoding="utf-8")
    assert data["giai_đoạn"] == phase
    assert "Tomcat started" in system_log and "built in" in system_log
    assert "Tests run: 66, Failures: 20, Errors: 0, Skipped: 0" in system_log
    assert "ℹ tests 21" in system_log and "ℹ fail 0" in system_log
    assert "ERROR:  relation \"public.blog_embedding_jobs\" does not exist" in system_log
    assert any(event["path"] == "/api/v1/blogs" and event["status"] == 500 for event in api_calls)
    assert all(event["path"].startswith("/api/v1/") for event in api_calls)
    assert all("Set-Cookie" not in event and "headers" not in event for event in api_calls)
    images = sorted((folder / phase / "Images").glob("*.png"))
    for path in images:
        with Image.open(path) as img:
            assert img.size == (1440, 960)
            img.verify()
    return data, images


def check_feature(feature, expected_images):
    folder = CATALOG / feature
    revision = (folder / "Changes" / "Revision.txt").read_text(encoding="utf-8")
    patch = (folder / "Changes" / f"{feature}.patch").read_bytes()
    branch = f"codex/perfective-{feature.lower()}"
    commit = git(CHECKOUT, "rev-parse", branch).decode().strip()
    parent = git(CHECKOUT, "rev-parse", branch + "^").decode().strip()
    assert parent == BASE and commit in revision and BASE in revision
    assert sha256(patch).hexdigest().upper() in revision
    expected_patch = git(CHECKOUT, "format-patch", "-1", "--stdout", "--no-signature", "--no-stat", branch)
    assert git(CHECKOUT, "patch-id", "--stable", stdin=patch).split()[0] == git(
        CHECKOUT, "patch-id", "--stable", stdin=expected_patch
    ).split()[0]
    assert all(secret not in patch for secret in credential_values())
    git(CHECKOUT, "diff-tree", "--check", parent, commit)
    report = (folder / "Report.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (\d+)\. ", report, flags=re.M) == [str(i) for i in range(1, 12)]
    before, before_images = phase_data(folder, "Before")
    after, after_images = phase_data(folder, "After")
    assert [case["mã"] for case in before["ca"]] == [case["mã"] for case in after["ca"]]
    assert before["môi_trường"] == after["môi_trường"]
    assert len(before_images) == 1 and len(after_images) == expected_images
    for path in before_images + after_images:
        assert f"]({path.relative_to(folder).as_posix()})" in report
    assert all(case["trạng thái"] == "Đạt" for case in after["ca"] if not case["mã"].endswith("-CREATE"))
    return (
        Counter(case["trạng thái"] for case in before["ca"]),
        Counter(case["trạng thái"] for case in after["ca"]),
        commit,
    )


def main():
    assert git(PROJECT, "rev-parse", "master").decode().strip() == BASE
    assert not git(PROJECT, "status", "--short", "--untracked-files=no", "--", "frontend", "soulspace")
    secrets = credential_values()
    for path in CATALOG.rglob("*"):
        if path.is_file() and path.suffix != ".png":
            content = path.read_bytes()
            assert all(secret not in content for secret in secrets)
            if path.suffix == ".md":
                for target in re.findall(r"\]\(([^ )]+)\)", content.decode("utf-8")):
                    if not target.startswith(("https://", "#")):
                        relative, _, anchor = target.partition("#")
                        destination = path.parent / relative
                        assert destination.is_file(), f"Broken link in {path.name}: {target}"
                        if anchor and destination.suffix == ".md":
                            headings = re.findall(r"^#+ (.+)$", destination.read_text(encoding="utf-8"), re.M)
                            slugs = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
                            assert anchor in slugs, f"Broken heading link in {path.name}: {target}"
    before_total, after_total = Counter(), Counter()
    for feature, count in zip(FEATURES, (3, 4, 4), strict=True):
        before, after, commit = check_feature(feature, count)
        before_total.update(before)
        after_total.update(after)
        print(feature, commit[:7], dict(before), "=>", dict(after))
    assert before_total == {"Đạt": 5, "Chưa hỗ trợ": 11, "Không đạt": 3}
    assert after_total == {"Đạt": 16, "Không đạt": 3}
    print("Checked 3 independent commits, 14 PNGs, 6 evidence sets and relative Markdown links.")


if __name__ == "__main__":
    main()

