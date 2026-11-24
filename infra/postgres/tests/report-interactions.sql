-- Run on the dedicated soulspace_evidence database after applying V1–V5.
BEGIN;
DO
$$
    BEGIN
        IF current_database() <> 'soulspace_evidence' THEN
            RAISE EXCEPTION 'Use the dedicated soulspace_evidence database';
        END IF;
    END;
$$;
SET LOCAL ROLE soulspace_runtime;

CREATE TEMP TABLE report_interactions
(
    test_order INTEGER GENERATED ALWAYS AS IDENTITY,
    test_case  TEXT,
    observed   TEXT,
    expected   TEXT
) ON COMMIT DROP;

DO
$$
    DECLARE
        author       UUID := gen_random_uuid();
        reader       UUID := gen_random_uuid();
        other_reader UUID := gen_random_uuid();
        post         UUID := gen_random_uuid();
        reply        UUID := gen_random_uuid();
        observed     TEXT;
        error_code   TEXT;
    BEGIN
        INSERT INTO users(id, username, password_hash, fullname)
        VALUES (author, 'reportauthor', 'TEST_ONLY', 'Author'),
               (reader, 'reportreader', 'TEST_ONLY', 'Reader'),
               (other_reader, 'reportother', 'TEST_ONLY', 'Other reader');
        INSERT INTO blogs(id, author_id, content, published)
        VALUES (post, author, 'Report fixture', true);
        INSERT INTO comments(id, blog_id, author_id, content)
        VALUES (reply, post, author, 'Report comment');

        BEGIN
            INSERT INTO comments(id, blog_id, author_id, parent_id, content)
            VALUES (gen_random_uuid(), post, reader, gen_random_uuid(), 'Missing parent');
        EXCEPTION
            WHEN foreign_key_violation THEN
                error_code := SQLSTATE;
        END;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('DB01 missing parent: SQLSTATE', error_code, '23503');

        CALL sp_set_blog_like(reader, post, true);
        CALL sp_set_blog_like(reader, post, true);
        SELECT concat_ws(' / ',
                         (SELECT count(*) FROM blog_likes WHERE blog_id = post),
                         (SELECT likes_count FROM blogs WHERE id = post),
                         (SELECT count(*)
                          FROM notifications
                          WHERE blog_id = post
                            AND actor_id = reader
                            AND recipient_id = author
                            AND type = 'BLOG_LIKE'))
        INTO observed;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('SP01 TG02 repeated like: relation / counter / notification', observed, '1 / 1 / 1');

        CALL sp_set_blog_like(reader, post, false);
        CALL sp_set_blog_like(reader, post, false);
        SELECT concat_ws(' / ', (SELECT count(*) FROM blog_likes WHERE blog_id = post),
                         (SELECT likes_count FROM blogs WHERE id = post))
        INTO observed;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('SP02 repeated unlike: relation / counter', observed, '0 / 0');

        CALL sp_set_comment_like(reader, post, reply, true);
        CALL sp_set_comment_like(reader, post, reply, true);
        SELECT concat_ws(' / ', (SELECT count(*) FROM comment_likes WHERE comment_id = reply),
                         (SELECT likes_count FROM comments WHERE id = reply))
        INTO observed;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('SP01 repeated comment like: relation / counter', observed, '1 / 1');

        CALL sp_set_blog_like(author, post, true);
        INSERT INTO report_interactions(test_case, observed, expected)
        SELECT 'TG02 self-like: notifications', count(*)::text, '0'
        FROM notifications
        WHERE blog_id = post
          AND actor_id = author
          AND type = 'BLOG_LIKE';

        CALL sp_share_blog(reader, post);
        error_code := NULL;
        BEGIN
            CALL sp_set_blog_like(other_reader, post, true);
            SELECT concat_ws(' / ',
                             (SELECT count(*) FROM blog_likes WHERE blog_id = post AND user_id = other_reader),
                             (SELECT likes_count FROM blogs WHERE id = post),
                             (SELECT count(*)
                              FROM notifications
                              WHERE blog_id = post
                                AND actor_id = other_reader
                                AND type = 'BLOG_LIKE'))
            INTO observed;
            CALL sp_share_blog(reader, post);
        EXCEPTION
            WHEN unique_violation THEN
                IF SQLERRM <> 'ALREADY_SHARED' THEN RAISE; END IF;
                error_code := SQLSTATE;
        END;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('TX02 before error: relation / counter / notification', observed, '1 / 2 / 1'),
               ('SP03 TX02 duplicate share: SQLSTATE', error_code, '23505');
        SELECT concat_ws(' / ',
                         (SELECT count(*) FROM blog_likes WHERE blog_id = post AND user_id = other_reader),
                         (SELECT likes_count FROM blogs WHERE id = post),
                         (SELECT count(*)
                          FROM notifications
                          WHERE blog_id = post
                            AND actor_id = other_reader
                            AND type = 'BLOG_LIKE'))
        INTO observed;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('TX02 after rollback: relation / counter / notification', observed, '0 / 1 / 0');

        CALL sp_unshare_blog(reader, post);
        CALL sp_unshare_blog(reader, post);
        SELECT concat_ws(' / ', (SELECT count(*) FROM blog_shares WHERE blog_id = post),
                         (SELECT shares_count FROM blogs WHERE id = post))
        INTO observed;
        INSERT INTO report_interactions(test_case, observed, expected)
        VALUES ('SP03 repeated unshare: relation / counter', observed, '0 / 0');

        IF EXISTS (SELECT FROM report_interactions r WHERE r.observed IS DISTINCT FROM r.expected) THEN
            RAISE EXCEPTION 'Report interaction check failed: %',
                (SELECT string_agg(r.test_case, ', ')
                 FROM report_interactions r
                 WHERE r.observed IS DISTINCT FROM r.expected);
        END IF;
    END;
$$;

-- Run deferred integrity checks before showing the result.
SET CONSTRAINTS ALL IMMEDIATE;
SELECT current_database() AS database, current_user AS role, current_setting('server_version') AS version;
SELECT test_case, observed, expected, 'PASS' AS result
FROM report_interactions
ORDER BY test_order;
ROLLBACK;
