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

    @Transactional
    public int requeue(String scope, UUID blogId) {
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
        // Lock in blog -> job order, also for edits racing with a bulk request.
        return db.update(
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
