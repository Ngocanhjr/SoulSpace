package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.sql.Array;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TopicUserService {
    private static final Set<String> VALID_SLUGS =
            TopicPrediction.LABELS.stream()
                    .map(label -> label.replace('_', '-'))
                    .collect(java.util.stream.Collectors.toUnmodifiableSet());

    private final JdbcTemplate db;
    private final TopicModels models;

    public TopicUserService(JdbcTemplate db, TopicModels models) {
        this.db = db;
        this.models = models;
    }

    public List<PublicTopic> listTopics() {
        return db.query(
                """
                SELECT c.id, c.slug, c.name, count(b.id) AS posts
                FROM categories c
                LEFT JOIN blog_categories bc ON bc.category_id = c.id
                LEFT JOIN blogs b ON b.id = bc.blog_id
                    AND b.published
                    AND b.moderation_status = 'VISIBLE'
                    AND b.category_mode = bc.category_source
                GROUP BY c.id, c.slug, c.name
                ORDER BY posts DESC, c.name ASC
                """,
                (rs, i) -> {
                    String slug = rs.getString("slug");
                    return new PublicTopic(
                            rs.getObject("id", UUID.class),
                            slug,
                            slug.replace('-', '_'),
                            rs.getString("name"),
                            rs.getLong("posts"));
                });
    }

    public Suggestion suggest(String text) {
        TopicPrediction prediction = models.predict(text);
        Map<String, String> namesBySlug = loadCategoryNames();
        List<SuggestedTopic> selected =
                prediction.selected().stream()
                        .map(
                                label -> {
                                    String slug = label.replace('_', '-');
                                    double score = prediction.probabilities().getOrDefault(label, 0.0);
                                    return new SuggestedTopic(
                                            slug,
                                            label,
                                            namesBySlug.getOrDefault(slug, slug),
                                            score);
                                })
                        .sorted(Comparator.comparingDouble(SuggestedTopic::confidence).reversed())
                        .toList();
        return new Suggestion(
                prediction.modelId(),
                prediction.modelVersion(),
                prediction.threshold(),
                prediction.inferenceMs(),
                selected);
    }

    @Transactional
    public void applyOnCreate(UUID blogId, UUID authorId, CreateTopics input) {
        if (input == null) return;
        List<String> finalSlugs = sanitizeSlugs(input.topics());
        List<String> predictedSlugs = sanitizeSlugs(input.suggestedTopics());
        String mode = input.topicMode();

        if ("MANUAL".equals(mode) && !finalSlugs.isEmpty()) {
            db.update(
                    "UPDATE blogs SET category_mode = 'MANUAL' WHERE id = ?",
                    blogId);
            db.update(
                    "DELETE FROM blog_categories WHERE blog_id = ? AND category_source = 'MANUAL'",
                    blogId);
            for (String slug : finalSlugs) {
                db.update(
                        """
                        INSERT INTO blog_categories (blog_id, category_id, category_source)
                        SELECT ?, id, 'MANUAL' FROM categories WHERE slug = ?
                        ON CONFLICT DO NOTHING
                        """,
                        blogId,
                        slug);
            }
        } else if ("AUTO".equals(mode)
                && !finalSlugs.isEmpty()
                && input.suggestedModelId() != null
                && !input.suggestedModelId().isBlank()
                && input.suggestedModelVersion() != null
                && !input.suggestedModelVersion().isBlank()) {
            Map<String, Double> confidences = input.suggestedConfidences() == null
                    ? Map.of()
                    : input.suggestedConfidences();
            db.update(
                    "DELETE FROM blog_categories WHERE blog_id = ? AND category_source = 'AUTO'",
                    blogId);
            for (String slug : finalSlugs) {
                double rawConf = confidences.getOrDefault(slug, 1.0);
                double clamped =
                        Double.isFinite(rawConf) ? Math.max(0.0, Math.min(1.0, rawConf)) : 1.0;
                db.update(
                        """
                        INSERT INTO blog_categories (blog_id, category_id, category_source, confidence)
                        SELECT ?, id, 'AUTO', ? FROM categories WHERE slug = ?
                        ON CONFLICT (blog_id, category_id, category_source)
                        DO UPDATE SET confidence = excluded.confidence
                        """,
                        blogId,
                        clamped,
                        slug);
            }
            db.update(
                    """
                    UPDATE topic_classification_jobs
                    SET status = 'COMPLETED',
                        model_id = ?,
                        model_version = ?,
                        classified_at = clock_timestamp(),
                        lease_until = NULL,
                        last_error = NULL
                    WHERE blog_id = ?
                    """,
                    input.suggestedModelId().strip(),
                    input.suggestedModelVersion().strip(),
                    blogId);
        }

        boolean hasFeedbackSignal =
                (input.suggestedModelId() != null && !input.suggestedModelId().isBlank())
                        || !predictedSlugs.isEmpty()
                        || (input.rating() != null && !input.rating().isBlank());
        if (hasFeedbackSignal) {
            boolean accurate;
            if ("UP".equalsIgnoreCase(input.rating())) {
                accurate = true;
            } else if ("DOWN".equalsIgnoreCase(input.rating())) {
                accurate = false;
            } else {
                accurate = Set.copyOf(predictedSlugs).equals(Set.copyOf(finalSlugs));
            }
            upsertFeedback(
                    blogId,
                    authorId,
                    "AUTHOR_COMPOSE",
                    blankToNull(input.suggestedModelId()),
                    blankToNull(input.suggestedModelVersion()),
                    predictedSlugs,
                    finalSlugs,
                    accurate);
        }
    }

    @Transactional
    public FeedbackReceipt submitReaderFeedback(
            UUID blogId,
            UUID actor,
            boolean accurate,
            List<String> suggestedSlugs,
            boolean applyToPost) {
        var rows =
                db.query(
                        """
                        SELECT b.author_id, b.published, b.category_mode, j.model_id, j.model_version
                        FROM blogs b
                        LEFT JOIN topic_classification_jobs j ON j.blog_id = b.id
                        WHERE b.id = ?
                        """,
                        (rs, i) ->
                                new BlogMeta(
                                        rs.getObject("author_id", UUID.class),
                                        rs.getBoolean("published"),
                                        rs.getString("category_mode"),
                                        rs.getString("model_id"),
                                        rs.getString("model_version")),
                        blogId);
        if (rows.isEmpty()) throw new AppException(ErrorCode.BLOG_NOT_FOUND);
        BlogMeta meta = rows.getFirst();
        boolean isOwner = actor.equals(meta.authorId());
        if (!meta.published() && !isOwner) throw new AppException(ErrorCode.BLOG_NOT_FOUND);

        List<String> currentSlugs =
                db.queryForList(
                        """
                        SELECT c.slug
                        FROM blog_categories bc
                        JOIN categories c ON c.id = bc.category_id
                        WHERE bc.blog_id = ? AND bc.category_source = ?
                        ORDER BY c.slug
                        """,
                        String.class,
                        blogId,
                        meta.categoryMode());

        List<String> finalSlugs;
        if (accurate) {
            finalSlugs = currentSlugs;
        } else {
            finalSlugs = sanitizeSlugs(suggestedSlugs);
            if (finalSlugs.isEmpty() || finalSlugs.size() > 5) {
                throw new AppException(ErrorCode.VALIDATION_FAILED);
            }
        }

        upsertFeedback(
                blogId,
                actor,
                "READER_REVIEW",
                meta.modelId(),
                meta.modelVersion(),
                currentSlugs,
                finalSlugs,
                accurate);

        boolean applied = false;
        if (!accurate && applyToPost && isOwner) {
            db.update("UPDATE blogs SET category_mode = 'MANUAL' WHERE id = ?", blogId);
            db.update(
                    "DELETE FROM blog_categories WHERE blog_id = ? AND category_source = 'MANUAL'",
                    blogId);
            for (String slug : finalSlugs) {
                db.update(
                        """
                        INSERT INTO blog_categories (blog_id, category_id, category_source)
                        SELECT ?, id, 'MANUAL' FROM categories WHERE slug = ?
                        ON CONFLICT DO NOTHING
                        """,
                        blogId,
                        slug);
            }
            applied = true;
        }
        return new FeedbackReceipt(blogId, accurate, finalSlugs, applied);
    }

    @Transactional(readOnly = true)
    public FeedbackSummary adminFeedbackSummary() {
        var totals =
                db.queryForObject(
                        """
                        SELECT count(*) AS total,
                               count(*) FILTER (WHERE accurate) AS accurate_count,
                               count(*) FILTER (WHERE NOT accurate) AS corrected_count,
                               count(*) FILTER (WHERE source = 'AUTHOR_COMPOSE') AS author_count,
                               count(*) FILTER (WHERE source = 'READER_REVIEW') AS reader_count
                        FROM topic_classification_feedback
                        """,
                        (rs, i) ->
                                new long[] {
                                    rs.getLong("total"),
                                    rs.getLong("accurate_count"),
                                    rs.getLong("corrected_count"),
                                    rs.getLong("author_count"),
                                    rs.getLong("reader_count")
                                });
        long total = totals == null ? 0 : totals[0];
        long accurateCount = totals == null ? 0 : totals[1];
        long correctedCount = totals == null ? 0 : totals[2];
        long authorCount = totals == null ? 0 : totals[3];
        long readerCount = totals == null ? 0 : totals[4];
        double accuracyRate = total > 0 ? (double) accurateCount / total : 0.0;

        List<ModelFeedbackStat> byModel =
                db.query(
                        """
                        SELECT coalesce(model_id, 'unknown') AS model_id,
                               count(*) AS total,
                               count(*) FILTER (WHERE accurate) AS accurate_count,
                               count(*) FILTER (WHERE NOT accurate) AS corrected_count
                        FROM topic_classification_feedback
                        GROUP BY coalesce(model_id, 'unknown')
                        ORDER BY total DESC, model_id ASC
                        """,
                        (rs, i) -> {
                            long mTotal = rs.getLong("total");
                            long mAcc = rs.getLong("accurate_count");
                            return new ModelFeedbackStat(
                                    rs.getString("model_id"),
                                    mTotal,
                                    mAcc,
                                    rs.getLong("corrected_count"),
                                    mTotal > 0 ? (double) mAcc / mTotal : 0.0);
                        });

        List<RecentFeedback> recent =
                db.query(
                        """
                        SELECT f.id, f.blog_id, b.content, u.username, f.source,
                               f.model_id, f.model_version, f.predicted_slugs,
                               f.final_slugs, f.accurate, f.updated_at
                        FROM topic_classification_feedback f
                        JOIN blogs b ON b.id = f.blog_id
                        JOIN users u ON u.id = f.user_id
                        ORDER BY f.updated_at DESC, f.id DESC
                        LIMIT 15
                        """,
                        (rs, i) ->
                                new RecentFeedback(
                                        rs.getLong("id"),
                                        rs.getObject("blog_id", UUID.class),
                                        rs.getString("content"),
                                        rs.getString("username"),
                                        rs.getString("source"),
                                        rs.getString("model_id"),
                                        rs.getString("model_version"),
                                        readTextArray(rs.getArray("predicted_slugs")),
                                        readTextArray(rs.getArray("final_slugs")),
                                        rs.getBoolean("accurate"),
                                        rs.getTimestamp("updated_at").toInstant()));

        return new FeedbackSummary(
                total, accurateCount, correctedCount, authorCount, readerCount, accuracyRate, byModel, recent);
    }

    private void upsertFeedback(
            UUID blogId,
            UUID userId,
            String source,
            String modelId,
            String modelVersion,
            List<String> predictedSlugs,
            List<String> finalSlugs,
            boolean accurate) {
        db.update(
                con -> {
                    var ps =
                            con.prepareStatement(
                                    """
                                    INSERT INTO topic_classification_feedback (
                                        blog_id, user_id, source, model_id, model_version,
                                        predicted_slugs, final_slugs, accurate, created_at, updated_at
                                    )
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, clock_timestamp(), clock_timestamp())
                                    ON CONFLICT (blog_id, user_id, source) DO UPDATE SET
                                        model_id = excluded.model_id,
                                        model_version = excluded.model_version,
                                        predicted_slugs = excluded.predicted_slugs,
                                        final_slugs = excluded.final_slugs,
                                        accurate = excluded.accurate,
                                        updated_at = clock_timestamp()
                                    """);
                    ps.setObject(1, blogId);
                    ps.setObject(2, userId);
                    ps.setString(3, source);
                    ps.setString(4, modelId);
                    ps.setString(5, modelVersion);
                    ps.setArray(6, con.createArrayOf("text", predictedSlugs.toArray(String[]::new)));
                    ps.setArray(7, con.createArrayOf("text", finalSlugs.toArray(String[]::new)));
                    ps.setBoolean(8, accurate);
                    return ps;
                });
    }

    private Map<String, String> loadCategoryNames() {
        Map<String, String> names = new LinkedHashMap<>();
        db.query(
                "SELECT slug, name FROM categories",
                rs -> {
                    names.put(rs.getString("slug"), rs.getString("name"));
                });
        return names;
    }

    public static List<String> sanitizeSlugs(List<String> raw) {
        if (raw == null || raw.isEmpty()) return List.of();
        LinkedHashSet<String> clean = new LinkedHashSet<>();
        for (String item : raw) {
            if (item == null) continue;
            String normalized = item.strip().toLowerCase().replace('_', '-');
            if (normalized.isEmpty()) continue;
            if (!VALID_SLUGS.contains(normalized)) {
                throw new AppException(ErrorCode.VALIDATION_FAILED);
            }
            clean.add(normalized);
        }
        return new ArrayList<>(clean);
    }

    public static List<String> parseCsvSlugs(String csv) {
        if (csv == null || csv.isBlank()) return List.of();
        return sanitizeSlugs(Arrays.asList(csv.split(",")));
    }

    public static Map<String, Double> parseConfidences(String csv) {
        if (csv == null || csv.isBlank()) return Map.of();
        Map<String, Double> result = new LinkedHashMap<>();
        for (String entry : csv.split(",")) {
            int sep = entry.indexOf(':');
            if (sep <= 0 || sep == entry.length() - 1) continue;
            String slug = entry.substring(0, sep).strip().toLowerCase().replace('_', '-');
            if (!VALID_SLUGS.contains(slug)) continue;
            try {
                double score = Double.parseDouble(entry.substring(sep + 1).strip());
                if (Double.isFinite(score) && score >= 0.0 && score <= 1.0) {
                    result.put(slug, score);
                }
            } catch (NumberFormatException ignored) {
                // Ignore malformed score entry.
            }
        }
        return result;
    }

    private static String blankToNull(String value) {
        return value == null || value.isBlank() ? null : value.strip();
    }

    private static List<String> readTextArray(Array sqlArray) throws SQLException {
        if (sqlArray == null) return List.of();
        Object raw = sqlArray.getArray();
        if (raw instanceof String[] strings) return List.of(strings);
        return List.of();
    }

    private record BlogMeta(
            UUID authorId, boolean published, String categoryMode, String modelId, String modelVersion) {}

    public record PublicTopic(UUID id, String slug, String label, String name, long posts) {}

    public record SuggestedTopic(String slug, String label, String name, double confidence) {}

    public record Suggestion(
            String modelId,
            String modelVersion,
            double threshold,
            double inferenceMs,
            List<SuggestedTopic> selected) {}

    public record CreateTopics(
            List<String> topics,
            String topicMode,
            List<String> suggestedTopics,
            Map<String, Double> suggestedConfidences,
            String suggestedModelId,
            String suggestedModelVersion,
            String rating) {}

    public record FeedbackReceipt(
            UUID blogId, boolean accurate, List<String> finalSlugs, boolean appliedToPost) {}

    public record ModelFeedbackStat(
            String modelId, long total, long accurateCount, long correctedCount, double accuracyRate) {}

    public record RecentFeedback(
            long id,
            UUID blogId,
            String content,
            String username,
            String source,
            String modelId,
            String modelVersion,
            List<String> predictedSlugs,
            List<String> finalSlugs,
            boolean accurate,
            Instant updatedAt) {}

    public record FeedbackSummary(
            long total,
            long accurateCount,
            long correctedCount,
            long authorCount,
            long readerCount,
            double accuracyRate,
            List<ModelFeedbackStat> byModel,
            List<RecentFeedback> recent) {}
}
