import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

import requests

import fixture

WORK = Path(__file__).resolve().parent
PROJECT = WORK.parent.parent
CHECKOUT = WORK / "checkout"
RUN = WORK / "runtime/recheck"
CATALOG = WORK.parent / "Perfective_Maintenance"
OUT = CATALOG / "Kiem-chung-bo-sung"
PW = shutil.which("pwsh.exe")
SCHEMA = runpy.run_path(str(WORK / "check-db-recheck.py"))
LIVE_DB = "ss_pm_r2_live"
TEMPLATE_DB = "ss_pm_r2_template"
BASE = "959cecc"
VERSIONS = {
    "Goc": (BASE, ["HT01", "HT02", "HT03"], "Before", "goc"),
    "HT01": ("d5a447d", ["HT01"], "After", "ht01_retry"),
    "HT02": ("64a49d1", ["HT02"], "After", "ht02"),
    "HT03": ("9e9e90d", ["HT03"], "After", "ht03"),
    "Tich-hop": ("codex/perfective-integration", ["HT01", "HT02", "HT03"], "After", "tich_hop"),
}
ENV = os.environ | {"SS_PM_RUN_DIR": str(RUN), "SS_PM_LIVE_DB": LIVE_DB,
                    "TEMP": str(RUN), "TMP": str(RUN), "PYTHONUTF8": "1"}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def dump(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def git(*args, capture=False):
    return subprocess.run(["git", "-C", str(CHECKOUT), *args], check=True,
                          text=True, capture_output=capture).stdout


def cmd_ps(script, *args):
    return [PW, "-NoLogo", "-NoProfile", "-File", str(WORK / script), *args]


@contextmanager
def child(command, name, env=ENV, cwd=PROJECT):
    with (RUN / (name + ".log")).open("wb") as output:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=output,
                                   stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        try:
            yield process
        finally:
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                process.wait(timeout=15)


def wait_web(process, url, *, backend=False):
    for _ in range(80):
        if process.poll() is not None:
            raise RuntimeError(f"Process stopped before {url}, exit {process.returncode}")
        try:
            response = requests.get(url, timeout=2)
            if response.ok and (not backend or response.json().get("status") == "UP"):
                return
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError(f"Timeout waiting for {url}")


def watch(command, name, env=ENV, cwd=PROJECT, timeout=240):
    with child(command, name, env, cwd) as process:
        return process.wait(timeout=timeout)


def provision(database):
    source = (PROJECT / "infra/postgres/provision.sql").read_bytes()
    pairs = dict(line.strip().split("=", 1) for line in
                 (WORK / "runtime/local-roles.env").read_text().splitlines() if line.strip())
    return SCHEMA["docker"]("-i", "-e", "DB_PASSWORD=" + pairs["DB_PASSWORD"], "-e",
                            "FLYWAY_PASSWORD=" + pairs["FLYWAY_PASSWORD"], SCHEMA["CONTAINER"],
                            "psql", "-X", "-U", "maintenance", "-d", database,
                            "-v", "ON_ERROR_STOP=1", input_bytes=source)


def clone_db(source, target):
    SCHEMA["docker"](SCHEMA["CONTAINER"], "createdb", "-U", "maintenance", "-T", source, target)
    provision(target)


def template():
    assert git("rev-parse", "--short", "HEAD", capture=True).strip() == BASE
    with child(cmd_ps("backend.ps1"), "java-template-start", ENV | {
        "SS_PM_LIVE_DB": TEMPLATE_DB, "SS_PM_APP_PORT": "18084",
    }) as process:
        wait_web(process, "http://127.0.0.1:18084/actuator/health", backend=True)
        before = SCHEMA["pg"](TEMPLATE_DB, SCHEMA["CATALOG_SQL"])
    # Closing the process releases all sessions so PostgreSQL can clone the template.
    clone_db(TEMPLATE_DB, "ss_pm_r2_java_raw")
    commands, checksum = SCHEMA["bootstrap"](TEMPLATE_DB)
    after = SCHEMA["pg"](TEMPLATE_DB, SCHEMA["CATALOG_SQL"])
    for _, _, _, label in VERSIONS.values():
        clone_db(TEMPLATE_DB, f"ss_pm_r2_java_{label}")
    (OUT / "Moi-truong/Template-Java.txt").write_text(
        "Clean Java database template. Raw control cloned before bootstrap.\n\n" + before +
        f"\nBootstrap SHA-256: {checksum}\n" + commands + "\n" + after,
        encoding="utf-8")
    print("Java databases ready: one raw control and five provisioned copies.", flush=True)


def java_suite(name, database):
    started = time.time()
    code = watch(cmd_ps("backend.ps1", "test-recheck"), f"junit-{name}",
                 ENV | {"SS_PM_JAVA_DB": database}, timeout=260)
    surefire = CHECKOUT / "soulspace/target/surefire-reports"
    suites = []
    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    for path in sorted(surefire.glob("TEST-*.xml")):
        if path.stat().st_mtime < started - 1:
            continue
        root = ET.parse(path).getroot()
        counts = {field: int(root.attrib.get(field, "0")) for field in totals}
        for field, number in counts.items():
            totals[field] += number
        methods = []
        for case in root.findall("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                methods.append(case.get("name"))
        suites.append({"class": root.get("name"), **counts, "failed_methods": methods})
    return {"exit_code": code, "database": database, **totals, "suites": suites}


def benchmark(version_folder, label, expected):
    identity = json.loads((RUN / "fixture-identity.json").read_text(encoding="utf-8"))
    session, _ = fixture.login(fixture.A, identity["password"])
    path = "/api/v1/soulspaces" if label == "Goc" else "/api/v1/soulspaces?limit=10"
    session.headers.update({"Accept-Encoding": "identity"})
    rows = []
    for phase in range(0, 4):
        for index in range(1, (10 if phase == 0 else 20) + 1):
            start = time.perf_counter_ns()
            response = session.get(fixture.BASE + path, timeout=12)
            elapsed = (time.perf_counter_ns() - start) / 1_000_000
            body = response.json()
            items = body if isinstance(body, list) else body["items"]
            assert response.status_code == 200 and len(items) == expected
            assert response.headers.get("Content-Encoding", "identity") == "identity"
            if phase:
                rows.append({"block": phase, "request": index, "status": 200, "posts": len(items),
                             "bytes": len(response.content), "ms": round(elapsed, 3)})
    dump(version_folder / "HT02-do-tho.json", {"route": path, "actor": "Demo A", "warmup": 10,
                                              "blocks": 3, "samples_per_block": 20, "samples": rows})


def front_results(name, code):
    lines = (RUN / f"node-r2-{name}.log").read_text(encoding="utf-8", errors="replace").splitlines()
    counts = {match[1]: int(match[2]) for line in lines
              if (match := re.fullmatch(r"\S+ (tests|pass|fail|skipped) (\d+)", line))}
    build = (RUN / f"build-r2-{name}.log").read_text(encoding="utf-8", errors="replace")
    return {"exit_code": code, "node": counts,
            "vite_build": next((line[line.index("built in"):] for line in build.splitlines() if "built in" in line), None)}


def run_version(label):
    ref, features, phase, db_suffix = VERSIONS[label]
    destination = OUT / label
    destination.mkdir(exist_ok=False)
    git("switch", "--detach", ref)
    sha = git("rev-parse", "HEAD", capture=True).strip()
    print(f"{label}: {sha[:7]} startup", flush=True)
    with child(cmd_ps("backend.ps1"), f"backend-{label}") as backend:
        wait_web(backend, fixture.BASE + "/actuator/health", backend=True)
        # Benchmarks run with no Vite or JUnit jobs, directly against the API.
        if label in ("Goc", "HT02", "Tich-hop"):
            benchmark(destination, label, 23 if label == "Goc" else 10)
        print(f"{label}: Java, UI/API and frontend checks", flush=True)
        vite = ["node", "node_modules/vite/bin/vite.js", "--config", "../../vite-maintenance.config.mjs",
                "--host", "127.0.0.1", "--port", "15173", "--strictPort"]
        with child(vite, f"vite-{label}", cwd=CHECKOUT / "frontend") as frontend:
            wait_web(frontend, "http://127.0.0.1:15173/")
            option = ["--integration"] if label == "Tich-hop" else []
            ui_code = watch([sys.executable, "-u", str(WORK / "evidence.py"), phase, *features,
                "--output", str(destination), *option], f"browser-{label}", timeout=140)
        # JUnit points to its own fresh copy of the provisioned schema.
        java = java_suite(label, f"ss_pm_r2_java_{db_suffix}")
    front_code = watch(cmd_ps("frontend-checks.ps1", f"r2-{label}"), f"frontend-{label}", timeout=120)
    front = front_results(label, front_code)
    dump(destination / "Ket-qua-chay.json", {"commit": sha, "browser_exit_code": ui_code,
        "java": java, "frontend": front})
    print(f"{label}: UI/API={ui_code}, Java={java['tests']}/{java['failures']}, frontend={front_code}", flush=True)


def retry_bridge():
    import evidence
    from playwright.sync_api import sync_playwright

    branch = "codex/perfective-integration"
    git("switch", branch)
    folder = OUT / "Tich-hop"
    summary = folder / "Ket-qua-chay.json"
    run = json.loads(summary.read_text(encoding="utf-8"))
    assert run["browser_exit_code"] == 1
    assert run["commit"] == git("rev-parse", "HEAD", capture=True).strip()
    (folder / "Lien-thong").rename(folder / "Lien-thong-luot-1")
    vite = ["node", "node_modules/vite/bin/vite.js", "--config", "../../vite-maintenance.config.mjs",
            "--host", "127.0.0.1", "--port", "15173", "--strictPort"]
    with child(cmd_ps("backend.ps1"), "backend-Tich-hop-lien-thong") as backend:
        wait_web(backend, fixture.BASE + "/actuator/health", backend=True)
        with child(vite, "vite-Tich-hop-lien-thong", cwd=CHECKOUT / "frontend") as frontend:
            wait_web(frontend, "http://127.0.0.1:15173/")
            identity = json.loads((RUN / "fixture-identity.json").read_text(encoding="utf-8"))
            a, aid = fixture.login(fixture.A, identity["password"])
            b, bid = fixture.login(fixture.B, identity["password"])
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                context = browser.new_context(viewport={"width": 1440, "height": 960},
                                              timezone_id="Asia/Ho_Chi_Minh", locale="en-US")
                page = context.new_page()
                page.set_default_timeout(12000)
                evidence.sign_in(page, identity["password"])
                failed = evidence.integration_flow(folder, page, a, b, aid, bid)
                context.close()
                browser.close()
    run["bridge_retry_exit_code"] = int(failed)
    dump(summary, run)
    return int(failed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["template", "control", "versions", "bridge"])
    parser.add_argument("versions", nargs="*", metavar="VERSION")
    args = parser.parse_args()
    if any(label not in VERSIONS for label in args.versions):
        parser.error(f"Choose one of {', '.join(VERSIONS)}")
    if args.action == "template":
        template()
    elif args.action == "control":
        assert git("rev-parse", "--short", "HEAD", capture=True).strip() == BASE
        result = java_suite("Goc-thieu-bootstrap", "ss_pm_r2_java_raw")
        dump(OUT / "Moi-truong/Java-thieu-bootstrap.json", result)
        print(f"Raw Java control: {result['tests']} tests, {result['failures']} failures", flush=True)
    elif args.action == "bridge":
        sys.exit(retry_bridge())
    else:
        for label in args.versions or VERSIONS:
            run_version(label)
        git("switch", "codex/perfective-integration")


if __name__ == "__main__":
    main()

