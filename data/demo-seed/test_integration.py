"""Tự tạo PostgreSQL 17 tạm, chỉ dùng trong bài kiểm tra này, không dùng .env dự án."""
import concurrent.futures
import importlib.util
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import unittest
import uuid

import psycopg
from psycopg import sql

import generate


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


class SeedIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.container = "soulspace-demo-seed-test-" + uuid.uuid4().hex[:10]
        cls.password = secrets.token_urlsafe(24)
        cls.data = generate.build_dataset()
        subprocess.run([
            "docker", "run", "--rm", "-d", "--name", cls.container,
            "--label", "purpose=soulspace-demo-seed-test",
            "--tmpfs", "/var/lib/postgresql/data",
            "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
            "-p", "127.0.0.1::5432", "postgres:17.11-bookworm",
        ], check=True, capture_output=True)
        try:
            info = json.loads(subprocess.check_output(["docker", "inspect", cls.container]))[0]
            port = info["NetworkSettings"]["Ports"]["5432/tcp"][0]["HostPort"]
            cls.admin = f"host=127.0.0.1 port={port} dbname=postgres user=postgres"
            for _ in range(60):
                try:
                    with psycopg.connect(cls.admin, autocommit=True) as conn:
                        conn.execute("SELECT 1")
                    break
                except psycopg.OperationalError:
                    time.sleep(0.5)
            else:
                raise RuntimeError("PostgreSQL tạm chưa sẵn sàng")
            with psycopg.connect(cls.admin, autocommit=True) as conn:
                conn.execute("CREATE ROLE soulspace_runtime LOGIN")
                conn.execute("CREATE ROLE soulspace_migrator LOGIN")
            spec = importlib.util.spec_from_file_location("demo_seed", ROOT / "seed.py")
            cls.seed_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.seed_module)
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        subprocess.run(["docker", "rm", "-f", cls.container], capture_output=True, check=False)

    def setUp(self):
        self.database = "demo_" + uuid.uuid4().hex[:12]
        with psycopg.connect(self.admin, autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database)))
        self.dsn = self.admin.replace("dbname=postgres", "dbname=" + self.database)
        with psycopg.connect(self.dsn, autocommit=True) as conn:
            conn.execute("ALTER SCHEMA public OWNER TO soulspace_migrator")
            conn.execute("GRANT USAGE ON SCHEMA public TO soulspace_runtime")
            conn.execute("SET ROLE soulspace_migrator")
            for file in sorted((REPO / "soulspace/src/main/resources/db/migration").glob("V[1-5]__*.sql")):
                with conn.transaction():
                    conn.execute(file.read_text(encoding="utf-8"))
        self.runtime = self.dsn.replace("user=postgres", "user=soulspace_runtime")

    def seed(self, phase=3, verify=False):
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            return self.seed_module.run(conn, self.data, self.password, phase=phase,
                                        verify_only=verify, all_phases=phase == 3)

    def migrate_topics(self, last=7):
        with psycopg.connect(self.dsn) as conn:
            conn.execute("SET ROLE soulspace_migrator")
            for version in range(6, last + 1):
                folder = REPO / "soulspace/src/main/resources/db/migration"
                conn.execute(next(folder.glob(f"V{version}__*.sql")).read_text(encoding="utf-8"))

    def test_seed_after_topic_migrations_uses_existing_catalog_ids(self):
        self.migrate_topics()
        with psycopg.connect(self.runtime) as conn:
            catalog = dict(conn.execute("SELECT slug,id FROM categories"))
            db_url = f"postgresql://127.0.0.1:{conn.info.port}/{self.database}"
        self.assertEqual(len(catalog), 15)
        self.assertEqual(self.seed()["status"], "seeded")
        verified = subprocess.run(
            [sys.executable, str(ROOT / "seed.py"), "--verify", "--target-database", self.database],
            env=dict(os.environ, DB_URL=db_url, DB_USER="soulspace_runtime",
                     DB_PASSWORD=self.password, DEMO_USER_PASSWORD=self.password),
            check=True, capture_output=True,
        )
        self.assertEqual(json.loads(verified.stdout)["status"], "verified")
        self.assertEqual(self.seed()["status"], "already-seeded")
        with psycopg.connect(self.runtime) as conn:
            seeded = dict(conn.execute("SELECT slug,id FROM categories"))
            self.assertEqual(len(seeded), 16)
            self.assertEqual(catalog, {slug: seeded[slug] for slug in catalog})
            conn.execute("UPDATE categories SET name='Đã sửa' WHERE slug='hoc-tap'")
        with self.assertRaises(ValueError):
            self.seed(verify=True)

    def test_topic_migration_preserves_old_demo(self):
        self.seed()
        self.migrate_topics(last=6)
        self.assertEqual(self.seed(verify=True)["status"], "verified")
        with psycopg.connect(self.runtime) as conn:
            rows = conn.execute("SELECT slug,id FROM categories")
            self.assertEqual({r["slug"]: r["id"] for r in self.data["categories"]},
                             {slug: str(id_) for slug, id_ in rows})

    def test_all_then_rerun_preserves_ids_hashes_and_counts(self):
        result = self.seed(3)
        self.assertEqual(result["phase"], 3)
        print("\nSeed counts:", result["counts"])
        with psycopg.connect(self.runtime) as conn:
            before = conn.execute("SELECT id,password_hash FROM users ORDER BY id").fetchall()
            notices = conn.execute("SELECT id FROM notifications ORDER BY id").fetchall()
        self.assertEqual(self.seed(3)["status"], "already-seeded")
        self.assertEqual(self.seed(3, verify=True)["status"], "verified")
        with psycopg.connect(self.runtime) as conn:
            self.assertEqual(before, conn.execute("SELECT id,password_hash FROM users ORDER BY id").fetchall())
            self.assertEqual(notices, conn.execute("SELECT id FROM notifications ORDER BY id").fetchall())

    def test_demo01_extension_upgrades_existing_seed_and_can_rerun(self):
        self.seed()
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            original = conn.execute("SELECT id FROM blogs").fetchall()
            def run_extension(verify=False):
                return self.seed_module.run(conn, self.data, self.password,
                                            extend_demo01=True, verify_only=verify)

            with self.assertRaisesRegex(ValueError, "mở rộng"):
                run_extension(verify=True)
            self.assertEqual(run_extension()["status"], "seeded")
            self.assertEqual(run_extension()["status"], "already-seeded")
            self.assertEqual(run_extension(verify=True)["status"], "verified")
            rows = conn.execute("""
                SELECT published, count(*) FROM blogs JOIN users ON users.id=blogs.author_id
                WHERE users.id=%s GROUP BY published
            """, (self.data["users"][0]["id"],)).fetchall()
            self.assertEqual(dict(rows), {True: 1000, False: 300})
            self.assertEqual(conn.execute("SELECT count(*) FROM blogs").fetchone()[0], 1684)
            self.assertTrue(set(original) <= set(conn.execute("SELECT id FROM blogs").fetchall()))
            self.assertEqual(conn.execute("SELECT count(*) FROM v_public_blog_feed").fetchone()[0], 1338)

    def test_adds_demo41_to_existing_seed_without_changing_accounts(self):
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            self.seed_module.run(conn, self.data, self.password, extend_demo01=True)
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE username='demo41'")
            before = conn.execute("SELECT id,password_hash FROM users ORDER BY id").fetchall()
            self.assertEqual(len(before), 40)
            result = self.seed_module.run(conn, self.data, self.password, extend_demo41=True)
            self.assertEqual(result["status"], "seeded")
            self.assertEqual(result["counts"]["users"], 41)
            self.assertEqual(result["counts"]["blogs"], 2984)
            self.assertEqual(conn.execute(
                "SELECT id,password_hash FROM users WHERE username<>'demo41' ORDER BY id"
            ).fetchall(), before)
            posts = conn.execute("""
                SELECT username,published,count(*) FROM blogs JOIN users ON users.id=blogs.author_id
                WHERE username IN (%s,'demo41') GROUP BY username,published
            """, (self.data["users"][0]["username"],)).fetchall()
            first_username = self.data["users"][0]["username"]
            self.assertCountEqual(posts, [(first_username, True, 1000), (first_username, False, 300),
                                         ("demo41", True, 1000), ("demo41", False, 300)])
            self.assertEqual(self.seed_module.run(
                conn, self.data, self.password, extend_demo41=True
            )["status"], "already-seeded")

    def test_phases_resume_and_order(self):
        with self.assertRaises(ValueError):
            self.seed(verify=True)
        with self.assertRaises(ValueError):
            self.seed(2)
        for phase in (1, 2, 3):
            self.assertEqual(self.seed(phase)["phase"], phase)
            self.assertEqual(self.seed(phase)["status"], "already-seeded")

    def test_semantic_assignment_keeps_original_40_authors(self):
        script = (REPO / "semantic-search/scripts/assign-demo-users.sql").read_text(encoding="utf-8")
        user_import = script.split("CREATE TEMP TABLE incoming_semantic_posts", 1)[0]
        create, after_copy = user_import[user_import.index("CREATE TEMP TABLE incoming_demo_users"):].split("\\copy", 1)
        after_copy = after_copy.split("\n", 1)[1].strip()
        with psycopg.connect(self.dsn) as conn:
            conn.execute(create)
            with conn.cursor().copy("COPY incoming_demo_users FROM STDIN WITH (FORMAT csv, HEADER true)") as copy:
                copy.write((ROOT / "users.csv").read_bytes())
            if after_copy:
                conn.execute(after_copy)
            users = conn.execute("SELECT id FROM incoming_demo_users ORDER BY id").fetchall()
            self.assertEqual([str(row[0]) for row in users],
                             [user["id"] for user in self.data["users"][:40]])

    def test_changed_content_or_password_is_not_overwritten(self):
        self.seed()
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            with self.assertRaises(ValueError):
                self.seed_module.run(conn, self.data, self.password + "different")
            blog_id = self.data["blogs"][0]["id"]
            conn.execute("UPDATE blogs SET content='Nội dung nhóm đã sửa' WHERE id=%s", (blog_id,))
        with self.assertRaises(ValueError):
            self.seed()
        with psycopg.connect(self.runtime) as conn:
            self.assertEqual(conn.execute("SELECT content FROM blogs WHERE id=%s", (blog_id,)).fetchone()[0],
                             "Nội dung nhóm đã sửa")

    def test_existing_user_is_preserved_and_seed_refused(self):
        with psycopg.connect(self.runtime, autocommit=True) as conn:
            conn.execute("INSERT INTO users(id,username,fullname) VALUES (%s,'someoneelse','Dữ liệu có sẵn')", (uuid.uuid4(),))
        with self.assertRaises(ValueError):
            self.seed()
        with psycopg.connect(self.runtime) as conn:
            self.assertEqual(conn.execute("SELECT username FROM users").fetchall(), [("someoneelse",)])
            self.assertEqual(conn.execute("SELECT count(*) FROM blogs").fetchone()[0], 0)

    def test_failure_in_last_phase_rolls_back_everything(self):
        with psycopg.connect(self.dsn, autocommit=True) as conn:
            conn.execute("""CREATE FUNCTION seed_test_fail() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'injected seed failure'; END; $$;
                CREATE TRIGGER zz_seed_test_fail BEFORE INSERT ON blog_shares
                FOR EACH ROW EXECUTE FUNCTION seed_test_fail();""")
        with self.assertRaises(psycopg.Error) as error:
            self.seed()
        self.assertEqual(error.exception.sqlstate, "P0001")
        with psycopg.connect(self.runtime) as conn:
            for table in self.seed_module.TABLES:
                self.assertEqual(conn.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(table))).fetchone()[0], 0)

    def test_two_seeders_do_not_duplicate(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.seed(), range(2)))
        self.assertEqual(sorted(r["status"] for r in results), ["already-seeded", "seeded"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
