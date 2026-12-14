package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;

import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicBoolean;

@Service
public class TopicModels {
    static final Set<String> IDS =
            Set.of(
                    "phobert_base_v2",
                    "bilstm_2layer",
                    "textcnn_1d",
                    "tfidf_logreg",
                    "bilstm",
                    "phobert_large",
                    "visobert",
                    "xlm_roberta");
    private static final String CONFIG =
            """
            SELECT model_id, model_version, threshold, activated_at
            FROM topic_model_config WHERE singleton
            """;
    private final TopicClient ml;
    private final TopicJobs jobs;
    private final JdbcTemplate db;
    private final TransactionTemplate tx;
    private final AtomicBoolean restoring = new AtomicBoolean();

    TopicModels(TopicClient ml, TopicJobs jobs, JdbcTemplate db, TransactionTemplate tx) {
        this.ml = ml;
        this.jobs = jobs;
        this.db = db;
        this.tx = tx;
    }

    private record Selection(String id, String version, Double threshold, Instant activatedAt) {
        boolean matches(TopicModel other) {
            return id != null
                    && other != null
                    && id.equals(other.id())
                    && version.equals(other.version())
                    && threshold.equals(other.threshold())
                    && "ACTIVE".equals(other.status());
        }
    }

    private Selection selection(boolean lock) {
        if (lock) {
            // Local inference loading can exceed the runtime role's 30-second idle transaction
            // limit.
            db.execute("SET LOCAL idle_in_transaction_session_timeout = '4min'");
        }
        return db
                .query(
                        CONFIG + (lock ? " FOR UPDATE SKIP LOCKED" : ""),
                        (row, i) -> {
                            var at = row.getTimestamp("activated_at");
                            return new Selection(
                                    row.getString("model_id"),
                                    row.getString("model_version"),
                                    row.getObject("threshold", Double.class),
                                    at == null ? null : at.toInstant());
                        })
                .stream()
                .findFirst()
                .orElseThrow(() -> new AppException(ErrorCode.CONCURRENT_MODIFICATION));
    }

    List<TopicModel> models() {
        Selection s = selection(false);
        return ml.models().stream()
                .map(
                        m -> {
                            if (s.matches(m)) return m.withStatus("ACTIVE", s.activatedAt());
                            return "ACTIVE".equals(m.status())
                                    ? m.withStatus("AVAILABLE", null)
                                    : m;
                        })
                .toList();
    }

    TopicModel active() {
        Selection s = selection(false);
        if (s.id == null) return null;
        var actual = ml.active();
        return s.matches(actual) ? actual.withStatus("ACTIVE", s.activatedAt) : null;
    }

    public TopicModel activate(String id, boolean reclassify) {
        if (id == null || !IDS.contains(id)) throw new AppException(ErrorCode.VALIDATION_FAILED);
        try {
            return tx.execute(
                    status -> {
                        selection(true);
                        TopicModel actual = ml.activate(id, null);
                        Instant at =
                                db.queryForObject(
                                        """
                                        UPDATE topic_model_config SET model_id=?, model_version=?, threshold=?, activated_at=clock_timestamp()
                                        WHERE singleton RETURNING activated_at
                                        """,
                                        (rs, i) -> rs.getTimestamp(1).toInstant(),
                                        id,
                                        actual.version(),
                                        actual.threshold());
                        if (reclassify) jobs.requeue("ALL", null);
                        return actual.withStatus("ACTIVE", at);
                    });
        } catch (RuntimeException failure) {
            // The ML call may have succeeded before SQL, the connection, or the commit failed.
            scheduleRestore();
            throw failure;
        }
    }

    @Scheduled(
            fixedDelayString = "${soulspace.topic.restore-ms:30000}",
            initialDelayString = "${soulspace.topic.restore-ms:30000}")
    public void scheduleRestore() {
        if (!restoring.compareAndSet(false, true)) return;
        Thread.startVirtualThread(
                () -> {
                    try {
                        restore();
                    } catch (RuntimeException failure) {
                        LoggerFactory.getLogger(TopicModels.class)
                                .debug(
                                        "Topic model restore deferred ({})",
                                        failure.getClass().getSimpleName());
                    } finally {
                        restoring.set(false);
                    }
                });
    }

    // Re-read under the Apply lock before changing ML. An earlier observation may be stale.
    void restore() {
        var s = selection(false);
        var actual = ml.active();
        if (s.matches(actual) || (s.id == null && actual == null)) return;
        tx.executeWithoutResult(
                status -> {
                    var committed = selection(true);
                    var live = ml.active();
                    if (committed.matches(live)) return;
                    if (committed.id == null) {
                        if (live != null) ml.deactivate();
                    } else if (!committed.matches(ml.activate(committed.id, committed.version))) {
                        throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
                    }
                });
    }

    public TopicPrediction predict(String text) {
        if (text == null
                || text.isBlank()
                || text.indexOf(0) >= 0
                || text.codePointCount(0, text.length()) > 5000)
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        var model = selection(false);
        if (model.id == null) throw new AppException(ErrorCode.SERVICE_UNAVAILABLE);
        var prediction = ml.predict(text, model.id, model.version);
        if (prediction == null) throw new AppException(ErrorCode.TOPIC_MODEL_ERROR);
        return prediction.checked(model.id, model.version, model.threshold);
    }
}
