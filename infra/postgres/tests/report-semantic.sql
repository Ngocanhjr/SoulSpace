-- Run after setup-embeddings.sql. Vectors are synthetic and use no Jina quota.
BEGIN;
DO
$$
BEGIN
    IF
current_database() <> 'soulspace_evidence' THEN
        RAISE EXCEPTION 'Use the dedicated soulspace_evidence database';
END IF;
END;
$$;
SET LOCAL ROLE soulspace_runtime;

CREATE
TEMP TABLE report_vectors ON COMMIT DROP
AS
SELECT fixture,
       gen_random_uuid() AS blog_id,
       published,
       (ARRAY[x, y] || array_fill(0::real, ARRAY[1022])) ::vector(1024) AS embedding
FROM (VALUES ('public_near', true, 1::real, 0::real),
             ('public_far', true, 0::real, 1::real),
             ('private', false, 1::real, 0::real),
             ('stale_hash', true, 1::real, 0::real)) AS examples(fixture, published, x, y);

INSERT INTO users(id, username, password_hash, fullname)
VALUES (gen_random_uuid(), 'reportvector', 'TEST_ONLY', 'Vector fixture');

INSERT INTO blogs(id, author_id, content, published)
SELECT blog_id, u.id, fixture, published
FROM report_vectors
         CROSS JOIN users u
WHERE u.username = 'reportvector';

INSERT INTO blog_embeddings(blog_id, embedding, content_sha256)
SELECT blog_id, embedding, encode(sha256(convert_to(fixture, 'UTF8')), 'hex')
FROM report_vectors;

UPDATE blogs
SET content = 'Changed after embedding'
WHERE id = (SELECT blog_id FROM report_vectors WHERE fixture = 'stale_hash');

-- Same public view, content hash and cosine scoring as SearchRepository.
CREATE
TEMP TABLE report_rank ON COMMIT DROP
AS
SELECT f.fixture, 1 - (e.embedding <=> q.embedding) AS similarity
FROM blog_embeddings e
         JOIN v_public_blog_feed p USING (blog_id)
         JOIN report_vectors f USING (blog_id)
         CROSS JOIN (SELECT embedding FROM report_vectors WHERE fixture = 'public_near') q
WHERE e.content_sha256 = encode(sha256(convert_to(p.content, 'UTF8')), 'hex')
ORDER BY similarity DESC, p.blog_id LIMIT 10;

DO
$$
BEGIN
    IF
(
SELECT count(*)
FROM report_rank) <> 2
       OR NOT EXISTS (SELECT FROM report_rank WHERE fixture = 'public_near' AND similarity = 1)
       OR NOT EXISTS (SELECT FROM report_rank WHERE fixture = 'public_far' AND similarity = 0) THEN
        RAISE EXCEPTION 'Semantic filter or cosine ranking check failed';
END IF;
END;
$$;

SET CONSTRAINTS ALL IMMEDIATE;
SELECT current_setting('server_version') AS postgres, extversion AS pgvector
FROM pg_extension
WHERE extname = 'vector';

SELECT f.fixture,
       b.published,
       e.content_sha256 = encode(sha256(convert_to(b.content, 'UTF8')), 'hex') AS hash_matches,
       r.fixture IS NOT NULL                                                   AS returned,
       round(r.similarity::numeric, 4)                                         AS cosine_similarity
FROM report_vectors f
         JOIN blogs b ON b.id = f.blog_id
         JOIN blog_embeddings e ON e.blog_id = f.blog_id
         LEFT JOIN report_rank r USING (fixture)
ORDER BY r.similarity DESC NULLS LAST, f.fixture;
ROLLBACK;
