import json
import os
import pathlib
import subprocess
import sys
import uuid

import requests

ROOT = pathlib.Path(__file__).resolve().parent
RUNTIME = pathlib.Path(os.environ.get("SS_PM_RUN_DIR", ROOT / "runtime"))
BASE = "http://127.0.0.1:18083"
A, B = "smfixturea", "smfixtureb"


def checked(response):
    if not response.ok:
        raise RuntimeError(f"{response.request.method} {response.request.path_url}: HTTP {response.status_code} {response.text[:250]}")
    return response.json()


def sql(statement):
    result = subprocess.run(
        ["docker", "exec", "-i", "soulspace-sm-ht-pg", "psql", "-U", "maintenance",
         "-d", os.environ.get("SS_PM_LIVE_DB", "soulspace_sm"), "-v", "ON_ERROR_STOP=1", "-Atq"],
        input=statement, text=True, encoding="utf-8", stdout=subprocess.PIPE, check=True,
    )
    return result.stdout.strip()


def csrf(session):
    return checked(session.get(f"{BASE}/api/v1/auth/csrf", timeout=15))["token"]


def login(actor, password):
    session = requests.Session()
    user = checked(session.post(f"{BASE}/api/v1/auth/log-in", json={
        "username": actor, "password": password,
    }, headers={"X-CSRF-TOKEN": csrf(session)}, timeout=15))["user"]
    return session, user["id"]


def blog(i):
    return str(uuid.UUID(int=0x40100000000000000000000000000000 + i))


def notification(i):
    return str(uuid.UUID(int=0x40300000000000000000000000000000 + i))


def reset():
    sql(f"""UPDATE notifications SET read_at = CASE
      WHEN id='{notification(24)}' THEN TIMESTAMPTZ '2025-01-26 00:00:00+00'
      ELSE NULL END WHERE id::text LIKE '40300000-%';""")


def seed():
    identity = RUNTIME / "fixture-identity.json"
    if identity.exists():
        reset()
        return
    password = uuid.uuid4().hex
    ids = []
    for actor, fullname in [(A, "Demo A"), (B, "Demo B")]:
        session = requests.Session()
        checked(session.post(f"{BASE}/api/v1/users/sign-up", json={
            "username": actor, "password": password, "fullname": fullname,
        }, headers={"X-CSRF-TOKEN": csrf(session)}, timeout=15))
        _, user_id = login(actor, password)
        ids.append(user_id)
    a, b = ids
    values = []
    for i in range(1, 26):
        owner = a if i <= 22 or i == 24 else b
        title = f"Feed demo {i:02}"
        if i == 22:
            title += " — Aurora 100%_ demo"
        if i == 24:
            title = "Aurora 100%_ — private A"
        if i == 25:
            title = "Aurora 100%_ — private B"
        visible = "true" if i <= 23 else "false"
        values.append(f"('{blog(i)}','{owner}','{title}',{visible},"
                      f"'2025-01-01 00:00:00+00','2025-01-01 00:00:00+00')")
    rows = ",\n".join(values)
    notes = []
    for i in range(1, 27):
        recipient, actor = (b, a) if i == 26 else (a, b)
        post = i if i <= 22 else {23: 21, 24: 22, 25: 25, 26: 23}[i]
        kind = "BLOG_SHARE" if i in (23, 24) else "BLOG_LIKE"
        notes.append(f"('{notification(i)}','{recipient}','{actor}','{blog(post)}','{kind}',"
                     f"'2025-01-{i:02} 00:00:00+00')")
    note_rows = ",\n".join(notes)
    sql(f"""BEGIN;
    INSERT INTO blogs(id,author_id,content,published,created_at,updated_at) VALUES {rows};
    INSERT INTO notifications(id,recipient_id,actor_id,blog_id,type,created_at) VALUES {note_rows};
    COMMIT;""")
    reset()
    identity.write_text(json.dumps({"password": password, "A": a, "B": b}), encoding="utf-8")
    print("Fixture seeded: 23 public, 2 private; A 23 visible unread + 1 read + 1 hidden; B 1 unread.")


if __name__ == "__main__":
    if sys.argv[1:] == ["reset"]:
        reset()
    else:
        seed()

