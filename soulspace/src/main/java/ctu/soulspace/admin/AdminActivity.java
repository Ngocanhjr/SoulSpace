package ctu.soulspace.admin;

import ctu.soulspace.exception.AppException;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.function.Supplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class AdminActivity {
    private static final Logger log = LoggerFactory.getLogger(AdminActivity.class);
    private static final int PAGE_SIZE = 30;
    private final JdbcTemplate db;

    AdminActivity(JdbcTemplate db) {
        this.db = db;
    }

    public <T> T track(String actor, String action, String target, Supplier<T> operation) {
        T value;
        try {
            value = operation.get();
        } catch (RuntimeException failure) {
            record(actor, action, target, failure instanceof AppException app
                    ? app.getErrorCode().name() : "FAILED");
            throw failure;
        }
        record(actor, action, target, "SUCCESS");
        return value;
    }

    private void record(String actor, String action, String target, String result) {
        try {
            db.update("INSERT INTO admin_activity(actor_id, action, target, result) VALUES (?, ?, ?, ?)",
                    UUID.fromString(actor), action, target, result);
        } catch (DataAccessException failure) {
            // The operation has already resolved. Preserve its outcome and report the audit error.
            log.error("event=admin_audit_write_failed actor={} action={} result={} error={}",
                    actor, action, result, failure.getClass().getSimpleName());
        }
    }

    record Entry(long id, String actor, String action, String target, String result, Instant createdAt) {}

    record Page(List<Entry> items, int page, boolean hasNext) {}

    record Notification(String id, String action, String target, String result, Instant createdAt) {}

    Page page(int page) {
        var rows = db.query("""
                SELECT a.id, u.username, a.action, a.target, a.result, a.created_at
                FROM admin_activity a LEFT JOIN users u ON u.id=a.actor_id
                ORDER BY a.id DESC LIMIT ? OFFSET ?
                """, (rs, i) -> new Entry(rs.getLong(1), rs.getString(2), rs.getString(3),
                rs.getString(4), rs.getString(5), rs.getTimestamp(6).toInstant()),
                PAGE_SIZE + 1, (long) page * PAGE_SIZE);
        return new Page(rows.subList(0, Math.min(rows.size(), PAGE_SIZE)), page, rows.size() > PAGE_SIZE);
    }

    List<Notification> notifications() {
        return db.query("""
                (SELECT 'activity-' || id, action, target, result, created_at
                 FROM admin_activity
                 WHERE action='ACTIVATE_MODEL' OR (action='TEST_PREDICTION' AND result='SERVICE_UNAVAILABLE')
                 ORDER BY id DESC LIMIT 30)
                UNION ALL
                (SELECT 'job-' || j.blog_id, 'CLASSIFICATION_FAILED', j.blog_id::text, j.last_error, j.failed_at
                 FROM topic_classification_jobs j JOIN blogs b ON b.id=j.blog_id
                 WHERE j.status='FAILED' AND b.published
                 ORDER BY j.failed_at DESC NULLS LAST, j.blog_id LIMIT 30)
                ORDER BY 5 DESC NULLS LAST, 1 DESC LIMIT 30
                """, (rs, i) -> {
            var at = rs.getTimestamp(5);
            return new Notification(rs.getString(1), rs.getString(2), rs.getString(3),
                    rs.getString(4), at == null ? null : at.toInstant());
        });
    }
}
