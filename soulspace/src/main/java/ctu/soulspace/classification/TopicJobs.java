package ctu.soulspace.classification;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

@Repository
public class TopicJobs {
    private final JdbcTemplate db;

    public TopicJobs(JdbcTemplate db) {
        this.db = db;
    }

    public Map<String, Long> counts() {
        Map<String, Long> result = new LinkedHashMap<>();
        for (String state : List.of("PENDING", "PROCESSING", "COMPLETED", "FAILED", "SKIPPED")) {
            result.put(state, 0L);
        }
        db.query(
                "SELECT status,count(*) FROM topic_classification_jobs GROUP BY status",
                rs -> {
                    result.put(rs.getString(1), rs.getLong(2));
                });
        return result;
    }

    public record RequeueResult(int queued, int restored) {}

    private record ActiveModelConfig(String modelId, String modelVersion, double threshold) {}

    @Transactional
    public int requeue(String scope, UUID blogId) {
        return requeueWithStats(scope, blogId).queued();
    }

    @Transactional
    public RequeueResult requeueWithStats(String scope, UUID blogId) {
        String filter =
                switch (scope) {
                    case "ALL" -> "";
                    case "ONE" -> "AND b.id = ?";
                    case "FAILED" ->
                            """
                            AND EXISTS (SELECT FROM topic_classification_jobs j
                                        WHERE j.blog_id=b.id AND j.status='FAILED')
                            """;
                    case "UNCLASSIFIED" ->
                            """
                            AND NOT EXISTS (SELECT FROM blog_categories bc
                                            WHERE bc.blog_id=b.id AND bc.category_source=b.category_mode)
                            """;
                    default -> throw new IllegalArgumentException("Unknown reclassification scope");
                };
        if (scope.equals("ONE") != (blogId != null)) {
            throw new IllegalArgumentException("Only ONE takes a blog ID");
        }
        // Provisioning limits ordinary queries to 5 s. Explicit admin bulk operations
        // may scan the full corpus, even before the first model has been installed.
        if (blogId == null) db.execute("SET LOCAL statement_timeout = '2min'");
        if ("ALL".equals(scope)) {
            var active =
                    db.query(
                            """
                            SELECT model_id,model_version,threshold
                            FROM topic_model_config
                            WHERE singleton AND model_id IS NOT NULL
                            """,
                            (rs, i) ->
                                    new ActiveModelConfig(
                                            rs.getString("model_id"),
                                            rs.getString("model_version"),
                                            rs.getDouble("threshold")));
            if (!active.isEmpty()) {
                return requeueAllWithCache(active.getFirst());
            }
        }
        // Lock in blog -> job order, also for edits racing with a bulk request.
        int queued =
                db.update(
                        """
                        INSERT INTO topic_classification_jobs AS j (blog_id,content_hash)
                        SELECT b.id,sha256(convert_to(b.content,'UTF8')) FROM blogs b
                        WHERE b.category_mode='AUTO' AND b.content ~ '[^[:space:]]'
                        """
                                + filter
                                + """

                                ORDER BY b.id FOR NO KEY UPDATE OF b
                                ON CONFLICT (blog_id) DO UPDATE SET status='PENDING', generation=j.generation+1,
                                    content_hash=excluded.content_hash, attempts=0, failures=0, available_at=now(),
                                    lease_until=NULL, last_error=NULL
                                """,
                        blogId == null ? new Object[0] : new Object[] {blogId});
        return new RequeueResult(queued, 0);
    }

    private RequeueResult requeueAllWithCache(ActiveModelConfig active) {
        // Lock eligible blogs first in deterministic order (blogs -> jobs/categories)
        // so concurrent edits or worker completions cannot interleave with cache restore.
        db.query(
                """
                SELECT 1 FROM blogs
                WHERE category_mode='AUTO' AND content ~ '[^[:space:]]'
                ORDER BY id FOR NO KEY UPDATE
                """,
                rs -> {});
        int restored =
                db.update(
                        """
                        INSERT INTO topic_classification_jobs AS j (
                            blog_id,content_hash,status,model_id,model_version,classified_at
                        )
                        SELECT b.id,c.content_hash,'COMPLETED',c.model_id,c.model_version,c.classified_at
                        FROM blogs b
                        JOIN topic_prediction_cache c
                          ON c.blog_id=b.id
                         AND c.model_id=?
                         AND c.model_version=?
                         AND c.threshold=?
                         AND c.content_hash=sha256(convert_to(b.content,'UTF8'))
                        WHERE b.category_mode='AUTO'
                          AND b.content ~ '[^[:space:]]'
                        ORDER BY b.id
                        ON CONFLICT (blog_id) DO UPDATE SET
                            status='COMPLETED',
                            generation=j.generation+1,
                            content_hash=excluded.content_hash,
                            attempts=0,
                            failures=0,
                            available_at=now(),
                            lease_until=NULL,
                            last_error=NULL,
                            model_id=excluded.model_id,
                            model_version=excluded.model_version,
                            classified_at=excluded.classified_at
                        """,
                        active.modelId(),
                        active.modelVersion(),
                        active.threshold());
        if (restored > 0) {
            db.update(
                    """
                    DELETE FROM blog_categories bc
                    USING blogs b
                    JOIN topic_prediction_cache c
                      ON c.blog_id=b.id
                     AND c.model_id=?
                     AND c.model_version=?
                     AND c.threshold=?
                     AND c.content_hash=sha256(convert_to(b.content,'UTF8'))
                    WHERE bc.blog_id=b.id
                      AND bc.category_source='AUTO'
                      AND b.category_mode='AUTO'
                      AND b.content ~ '[^[:space:]]'
                    """,
                    active.modelId(),
                    active.modelVersion(),
                    active.threshold());
            db.update(
                    """
                    INSERT INTO blog_categories (blog_id,category_id,category_source,confidence)
                    SELECT b.id,cat.id,'AUTO',(item->>'confidence')::double precision
                    FROM blogs b
                    JOIN topic_prediction_cache c
                      ON c.blog_id=b.id
                     AND c.model_id=?
                     AND c.model_version=?
                     AND c.threshold=?
                     AND c.content_hash=sha256(convert_to(b.content,'UTF8'))
                    CROSS JOIN LATERAL jsonb_array_elements(c.labels) AS item
                    JOIN categories cat ON cat.slug=item->>'slug'
                    WHERE b.category_mode='AUTO'
                      AND b.content ~ '[^[:space:]]'
                    """,
                    active.modelId(),
                    active.modelVersion(),
                    active.threshold());
        }
        int queued =
                db.update(
                        """
                        INSERT INTO topic_classification_jobs AS j (blog_id,content_hash)
                        SELECT b.id,sha256(convert_to(b.content,'UTF8'))
                        FROM blogs b
                        WHERE b.category_mode='AUTO'
                          AND b.content ~ '[^[:space:]]'
                          AND NOT EXISTS (
                              SELECT 1 FROM topic_prediction_cache c
                              WHERE c.blog_id=b.id
                                AND c.model_id=?
                                AND c.model_version=?
                                AND c.threshold=?
                                AND c.content_hash=sha256(convert_to(b.content,'UTF8'))
                          )
                        ORDER BY b.id
                        ON CONFLICT (blog_id) DO UPDATE SET
                            status='PENDING',
                            generation=j.generation+1,
                            content_hash=excluded.content_hash,
                            attempts=0,
                            failures=0,
                            available_at=now(),
                            lease_until=NULL,
                            last_error=NULL
                        """,
                        active.modelId(),
                        active.modelVersion(),
                        active.threshold());
        return new RequeueResult(queued, restored);
    }

    Optional<Job> claim() {
        return db
                .query(
                        """
                        WITH candidate AS (
                            SELECT j.blog_id,b.content FROM topic_classification_jobs j
                            JOIN blogs b ON b.id=j.blog_id
                            WHERE EXISTS (SELECT FROM topic_model_config WHERE model_id IS NOT NULL)
                              AND ((j.status='PENDING' AND j.available_at<=clock_timestamp())
                                OR (j.status='PROCESSING' AND j.lease_until<=clock_timestamp()))
                            ORDER BY j.available_at,j.blog_id LIMIT 1 FOR UPDATE OF j SKIP LOCKED
                        )
                        UPDATE topic_classification_jobs j SET status='PROCESSING', attempts=j.attempts+1,
                            lease_until=clock_timestamp()+interval '4 minutes'
                        FROM candidate c WHERE c.blog_id=j.blog_id
                        RETURNING j.blog_id,j.generation,j.attempts,c.content
                        """,
                        (rs, i) ->
                                new Job(
                                        rs.getObject(1, UUID.class),
                                        rs.getLong(2),
                                        rs.getInt(3),
                                        rs.getString(4)))
                .stream()
                .findFirst();
    }

    public record Job(UUID blogId, long generation, int attempts, String content) {}

    @Transactional
    public void finish(Job job, TopicPrediction result) {
        // The trigger locks the blog before the job. Follow the same order, and fence
        // lease recovery, reclassification and edit-away/edit-back by attempts + generation.
        if (db.queryForList(
                        """
                        SELECT id FROM blogs WHERE id=? AND category_mode='AUTO' AND content=? FOR UPDATE
                        """,
                        UUID.class,
                        job.blogId(),
                        job.content())
                .isEmpty()) return;
        int owned =
                db.update(
                        """
                        UPDATE topic_classification_jobs SET status='COMPLETED', classified_at=clock_timestamp(),
                            model_id=?,model_version=?,lease_until=NULL,last_error=NULL
                        WHERE blog_id=? AND generation=? AND attempts=? AND status='PROCESSING'
                          AND lease_until>clock_timestamp()
                        """,
                        result.modelId(),
                        result.modelVersion(),
                        job.blogId(),
                        job.generation(),
                        job.attempts());
        if (owned == 0) return;
        db.update(
                "DELETE FROM blog_categories WHERE blog_id=? AND category_source='AUTO'",
                job.blogId());
        for (String label : result.selected()) {
            int inserted =
                    db.update(
                            """
                            INSERT INTO blog_categories(blog_id,category_id,category_source,confidence)
                            SELECT ?,id,'AUTO',? FROM categories WHERE slug=?
                            """,
                            job.blogId(),
                            result.probabilities().get(label),
                            label.replace('_', '-'));
            if (inserted != 1) throw new IllegalStateException("Topic category missing");
        }
        if (result.threshold() != null) {
            db.update(
                    """
                    INSERT INTO topic_prediction_cache (
                        blog_id,model_id,model_version,content_hash,threshold,labels,classified_at
                    )
                    SELECT
                        b.id,
                        ?,
                        ?,
                        sha256(convert_to(b.content,'UTF8')),
                        ?,
                        coalesce(
                            (SELECT jsonb_agg(
                                        jsonb_build_object('slug',cat.slug,'confidence',bc.confidence)
                                        ORDER BY cat.slug
                                    )
                             FROM blog_categories bc
                             JOIN categories cat ON cat.id=bc.category_id
                             WHERE bc.blog_id=b.id AND bc.category_source='AUTO'),
                            '[]'::jsonb
                        ),
                        j.classified_at
                    FROM blogs b
                    JOIN topic_classification_jobs j ON j.blog_id=b.id
                    WHERE b.id=?
                    ON CONFLICT (blog_id,model_id,model_version) DO UPDATE SET
                        content_hash=excluded.content_hash,
                        threshold=excluded.threshold,
                        labels=excluded.labels,
                        classified_at=excluded.classified_at
                    """,
                    result.modelId(),
                    result.modelVersion(),
                    result.threshold(),
                    job.blogId());
        }
    }

    void fail(Job job, boolean unavailable) {
        int increment = unavailable ? 0 : 1;
        db.update(
                """
                UPDATE topic_classification_jobs SET failures=failures+?,
                    status=CASE WHEN failures+? >= 5 THEN 'FAILED' ELSE 'PENDING' END,
                    available_at=clock_timestamp()+least(attempts,30)*interval '10 seconds',
                    lease_until=NULL,last_error=?
                WHERE blog_id=? AND generation=? AND attempts=? AND status='PROCESSING'
                  AND lease_until>clock_timestamp()
                """,
                increment,
                increment,
                unavailable ? "SERVICE_UNAVAILABLE" : "CLASSIFICATION_ERROR",
                job.blogId(),
                job.generation(),
                job.attempts());
    }
}
