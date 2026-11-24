-- Run the entire file on local soulspace as soulspace_runtime.
-- The new test post, its like and its notification are rolled back at the end.
BEGIN;

DO
$$
BEGIN
    IF
current_database() <> 'soulspace' OR session_user <> 'soulspace_runtime' THEN
        RAISE EXCEPTION 'Connect to local soulspace as soulspace_runtime';
END IF;
END;
$$;

CREATE
TEMP TABLE report_sql_blog_like_input ON COMMIT DROP
AS
SELECT public.uuid_v7() AS blog_id, 'rhnane'::text AS author_username, 'ngocanh'::text AS actor_username;

INSERT INTO public.blogs (id, author_id, content, published)
SELECT input.blog_id, author.id, 'Temporary post for SQL like evidence', true
FROM report_sql_blog_like_input input
JOIN public.users author
ON author.username = input.author_username
    JOIN public.users actor ON actor.username = input.actor_username AND actor.id <> author.id;

CREATE
TEMP VIEW report_sql_blog_like_state AS
SELECT b.id                         AS blog_id,
       author.username              AS author,
       actor.username               AS actor,
       actor.id                     AS actor_id,
       (SELECT count(*)
        FROM public.blog_likes l
        WHERE l.blog_id = b.id
          AND l.user_id = actor.id) AS actor_like_rows,
       b.likes_count,
       (SELECT count(*)
        FROM public.notifications n
        WHERE n.blog_id = b.id
          AND n.actor_id = actor.id
          AND n.recipient_id = author.id
          AND n.type = 'BLOG_LIKE') AS blog_like_notifications
FROM pg_temp.report_sql_blog_like_input input
JOIN public.blogs b
ON b.id = input.blog_id
    JOIN public.users author ON author.id = b.author_id
    JOIN public.users actor ON actor.username = input.actor_username
WHERE b.published AND actor.id <> author.id;

CREATE
TEMP TABLE report_sql_blog_like_before ON COMMIT DROP
AS
SELECT *
FROM report_sql_blog_like_state;

DO
$$
DECLARE
before_state RECORD;
    after_state
RECORD;
BEGIN
SELECT *
INTO before_state
FROM report_sql_blog_like_before;
IF
NOT FOUND THEN
        RAISE EXCEPTION 'Both accounts must exist and the liking account must differ from the author';
END IF;
    IF
before_state.actor_like_rows <> 0 OR before_state.blog_like_notifications <> 0 THEN
        RAISE EXCEPTION 'Use a post and actor with no prior like or like notification';
END IF;

CALL public.sp_set_blog_like(before_state.actor_id, before_state.blog_id, true);

SELECT *
INTO STRICT after_state
FROM report_sql_blog_like_state;
IF
after_state.actor_like_rows <> 1
       OR after_state.likes_count <> before_state.likes_count + 1
       OR after_state.blog_like_notifications <> 1 THEN
        RAISE EXCEPTION 'Expected one like, a counter increase of one and one new notification';
END IF;
END;
$$;

SET CONSTRAINTS ALL IMMEDIATE;

SELECT stage, left (blog_id::text, 8) AS blog_ref, author, actor, actor_like_rows AS like_rows, likes_count, blog_like_notifications AS notices
FROM (
    SELECT 1 AS step, 'BEFORE' AS stage, s.* FROM report_sql_blog_like_before s
    UNION ALL
    SELECT 2, 'AFTER CALL', s.* FROM report_sql_blog_like_state s
    ) AS evidence
ORDER BY step;

ROLLBACK;
