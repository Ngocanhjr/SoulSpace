-- TX03. Open two SQL consoles on the same local database as soulspace_runtime.
-- Use soulspace (existing IntelliJ connection) or soulspace_evidence.
-- Use separate connections, with explicit BEGIN/COMMIT as below.
-- Run only the indicated block, never the whole file.
-- If retrying after B times out, roll back B and rerun block 2 while A is open.

-- BLOCK 1A | SESSION A | Prepare this fixture once.
BEGIN;
DO
$$
    BEGIN
        IF current_database() NOT IN ('soulspace', 'soulspace_evidence')
            OR session_user <> 'soulspace_runtime' THEN
            RAISE EXCEPTION 'Use soulspace_runtime on local soulspace or soulspace_evidence';
        END IF;
    END;
$$;
INSERT INTO users (id, username, password_hash, fullname)
VALUES ('e4000000-0000-0000-0000-000000000011', 'reporttxauthor02', 'TEST_ONLY', 'Author'),
       ('e4000000-0000-0000-0000-000000000012', 'reporttxreader02', 'TEST_ONLY', 'Reader');
INSERT INTO blogs (id, author_id, content, published)
VALUES ('e4100000-0000-0000-0000-000000000011', 'e4000000-0000-0000-0000-000000000011',
        'Concurrent share fixture for SQL consoles', true);
COMMIT;

SELECT current_database() AS db, current_user AS role, pg_backend_pid() AS pid;

-- BLOCK 1B | SESSION A | Share while keeping this transaction open.
SET application_name = 'evidence_share_a_sql';
BEGIN;
SET LOCAL idle_in_transaction_session_timeout = '180s';
CALL sp_share_blog('e4000000-0000-0000-0000-000000000012',
                   'e4100000-0000-0000-0000-000000000011');

-- CHECK A FROM B | Run here before block 2. A must be idle in transaction with a write_xid.
SELECT pid AS session_a_pid, state, backend_xid AS write_xid
FROM pg_stat_activity
WHERE datname = current_database()
  AND application_name = 'evidence_share_a_sql';

-- BLOCK 2 | SESSION B | Repeat the same share. Switch to A while this is running.
SET application_name = 'evidence_share_b_sql';
BEGIN;
SET LOCAL lock_timeout = '120s';
SET LOCAL statement_timeout = '125s';
CALL sp_share_blog('e4000000-0000-0000-0000-000000000012',
                   'e4100000-0000-0000-0000-000000000011');

-- BLOCK 3 | SESSION A | Capture wait_event_type = Lock and blocked_by_a = true.
SELECT pg_stat_clear_snapshot();
SELECT pg_backend_pid()                               AS session_a_pid,
       pid                                            AS session_b_pid,
       state                                          AS session_b_state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid)                          AS blockers,
       pg_backend_pid() = ANY (pg_blocking_pids(pid)) AS blocked_by_a
FROM pg_stat_activity
WHERE datname = current_database()
  AND application_name = 'evidence_share_b_sql';

-- BLOCK 4 | SESSION A | Run after capturing the lock, within B's timeout.
COMMIT;

-- BLOCK 5 | SESSION B | After 23505 ALREADY_SHARED, capture the error and 1 / 1 / 1.
ROLLBACK;
SELECT (SELECT count(*) FROM blog_shares WHERE blog_id = b.id) AS share_rows,
       b.shares_count,
       (SELECT count(*)
        FROM notifications
        WHERE blog_id = b.id
          AND type = 'BLOG_SHARE')                             AS share_notifications
FROM blogs b
WHERE b.id = 'e4100000-0000-0000-0000-000000000011';

-- BLOCK 6 | SESSION A | Optional cleanup after capture. Only the two test accounts.
DELETE
FROM users
WHERE current_database() IN ('soulspace', 'soulspace_evidence')
  AND session_user = 'soulspace_runtime'
  AND password_hash = 'TEST_ONLY'
  AND (id, username) IN (
                         ('e4000000-0000-0000-0000-000000000011'::uuid, 'reporttxauthor02'),
                         ('e4000000-0000-0000-0000-000000000012'::uuid, 'reporttxreader02')
    )
RETURNING username AS removed_test_account;
