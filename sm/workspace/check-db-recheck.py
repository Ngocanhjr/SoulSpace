import hashlib
import json
import os
import pathlib
import subprocess
import time
from datetime import datetime, timezone

import requests

import fixture

WORKSPACE = pathlib.Path(__file__).resolve().parent
PROJECT = WORKSPACE.parent.parent
OUTPUT = WORKSPACE.parent / "Perfective_Maintenance" / "Kiem-chung-bo-sung"
SQL_FILE = PROJECT / "semantic-search/scripts/setup-embeddings.sql"
CONTAINER = "soulspace-sm-ht-pg"
CATALOG_SQL = """
SELECT current_database() AS database, version() AS server;
SELECT version, description, checksum, success FROM public.flyway_schema_history ORDER BY installed_rank;
SELECT to_regclass('public.blogs') AS blogs, to_regclass('public.blog_embedding_jobs') AS jobs;
SELECT extname, extversion FROM pg_extension ORDER BY extname;
SELECT tablename, tableowner FROM pg_tables
 WHERE schemaname = 'public' AND tablename IN ('blogs','blog_embedding_jobs','blog_embeddings')
 ORDER BY tablename;
SELECT has_schema_privilege('soulspace_runtime','public','CREATE') AS runtime_can_create;
SELECT has_table_privilege('soulspace_runtime', oid, 'INSERT') AS runtime_can_enqueue
  FROM pg_class WHERE oid = to_regclass('public.blog_embedding_jobs');
"""


def docker(*args, input_bytes=None):
    return subprocess.run(["docker", "exec", *args], input=input_bytes, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode("utf-8")


def pg(database, statement):
    return docker("-i", CONTAINER, "psql", "-X", "-U", "maintenance",
                  "-d", database, "-v", "ON_ERROR_STOP=1", "-P", "pager=off",
                  input_bytes=statement.encode("utf-8"))


def bootstrap(database):
    committed = subprocess.check_output(["git", "-C", str(PROJECT), "show",
                                        "959cecc:semantic-search/scripts/setup-embeddings.sql"])
    working = SQL_FILE.read_bytes()
    assert committed.replace(b"\r\n", b"\n") == working.replace(b"\r\n", b"\n")
    return pg(database, committed.decode("utf-8")), hashlib.sha256(committed).hexdigest()


def wait_api():
    for _ in range(60):
        try:
            response = requests.get(fixture.BASE + "/actuator/health", timeout=2)
            if response.ok and response.json()["status"] == "UP":
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError("Maintenance application did not become healthy")


def create(session, content):
    path = "/api/v1/blogs"
    response = session.post(fixture.BASE + path,
        files={"content": (None, content), "published": (None, "true")},
        headers={"X-CSRF-TOKEN": fixture.csrf(session)}, timeout=15)
    return {"method": "POST", "path": path, "status": response.status_code, "response": response.json()}


def main():
    database = os.environ["SS_PM_LIVE_DB"]
    assert database == "ss_pm_r2_live"
    folder = OUTPUT / "Moi-truong"
    folder.mkdir(parents=True, exist_ok=True)
    wait_api()
    fixture.seed()
    identity = json.loads((fixture.RUNTIME / "fixture-identity.json").read_text(encoding="utf-8"))
    session, _ = fixture.login(fixture.A, identity["password"])
    label = "Maintenance schema control"
    start = datetime.now(timezone.utc).isoformat()
    before = pg(database, CATALOG_SQL)
    before_api = create(session, label)
    assert before_api["status"] == 500 and before_api["response"]["status"] == 500
    before_rows = pg(database, f"SELECT count(*) FROM blogs WHERE content = '{label}';")
    assert "\n     0\n" in before_rows
    postgres = subprocess.run(["docker", "logs", "--since", start, CONTAINER], capture_output=True, check=True)
    lines = (postgres.stdout + postgres.stderr).decode("utf-8").splitlines()
    sql_error = [line for line in lines if 'ERROR:' in line and '"public.blog_embedding_jobs"' in line]
    assert sql_error
    commands, checksum = bootstrap(database)
    after = pg(database, CATALOG_SQL)
    after_api = create(session, label)
    assert after_api["status"] == 200
    post = after_api["response"]["blogId"]
    rows = pg(database, f"SELECT b.id, j.status FROM public.blogs b JOIN public.blog_embedding_jobs j "
                        f"ON j.blog_id = b.id WHERE b.id = '{post}';")
    assert "PENDING" in rows
    deleted = session.delete(f"{fixture.BASE}/api/v1/blogs/{post}",
        headers={"X-CSRF-TOKEN": fixture.csrf(session)}, timeout=15)
    assert deleted.status_code == 200
    finished = pg(database, f"SELECT count(*) FROM public.blog_embedding_jobs WHERE blog_id = '{post}';")
    assert "\n     0\n" in finished
    (folder / "Flyway-va-schema.txt").write_text(
        "Fresh configured demo database. Baseline 959cecc.\n\n"
        "Before project bootstrap:\n" + before + "\n" +
        "Rows left after the HTTP 500:\n" + before_rows + "\n" + "\n".join(sql_error) +
        "\n\nApplied git blob 959cecc:semantic-search/scripts/setup-embeddings.sql\n" +
        f"SHA-256 (Git blob bytes): {checksum}\n" + commands + "\nAfter project bootstrap:\n" + after +
        "\nNew post and queued job:\n" + rows + "\nRemaining job rows after API delete:\n" + finished,
        encoding="utf-8",
    )
    (folder / "API-doi-chung.json").write_text(json.dumps(
        {"commit": "959cecc", "before": before_api, "after": after_api, "deleteStatus": deleted.status_code},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Baseline control: 500 before stock bootstrap, 200 after, new post and job verified, cleanup 200.")


if __name__ == "__main__":
    main()

