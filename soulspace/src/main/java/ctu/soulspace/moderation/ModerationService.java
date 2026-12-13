package ctu.soulspace.moderation;

import ctu.soulspace.admin.AdminActivity;
import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ModerationService {
    private static final int MAX_APPEAL_REASON = 1000;
    private static final int MAX_REVIEW_NOTE = 1000;
    private final JdbcClient jdbc;
    private final ModerationClient client;
    private final AdminActivity activity;

    public ModerationService(
            JdbcClient jdbc, ModerationClient client, AdminActivity activity) {
        this.jdbc = jdbc;
        this.client = client;
        this.activity = activity;
    }

    public Outcome evaluateBlog(UUID blogId, UUID authorId, String content) {
        if (content == null || content.isBlank()) {
            markBlogClean(blogId);
            return Outcome.visible();
        }
        Optional<ModerationClient.Prediction> maybe = client.predictFast(content);
        if (maybe.isEmpty()) {
            jdbc.sql(
                            "UPDATE blogs SET moderation_status = 'PENDING', moderated_at = NULL WHERE id = :id")
                    .param("id", blogId)
                    .update();
            return Outcome.pending();
        }
        return applyBlogPrediction(blogId, authorId, content, maybe.get());
    }

    public Outcome evaluateComment(UUID commentId, UUID blogId, UUID authorId, String content) {
        if (content == null || content.isBlank()) {
            markCommentClean(commentId);
            return Outcome.visible();
        }
        Optional<ModerationClient.Prediction> maybe = client.predictFast(content);
        if (maybe.isEmpty()) {
            jdbc.sql(
                            "UPDATE comments SET moderation_status = 'PENDING', moderated_at = NULL WHERE id = :id")
                    .param("id", commentId)
                    .update();
            return Outcome.pending();
        }
        return applyCommentPrediction(commentId, blogId, authorId, content, maybe.get());
    }

    @Transactional
    protected Outcome applyBlogPrediction(
            UUID blogId, UUID authorId, String content, ModerationClient.Prediction pred) {
        if (pred.label() == 0) {
            jdbc.sql(
                            """
                            UPDATE blogs
                            SET moderation_status = 'VISIBLE',
                                moderation_label = 0,
                                moderation_confidence = :conf,
                                moderation_reason = NULL,
                                moderated_at = now()
                            WHERE id = :id
                            """)
                    .param("id", blogId)
                    .param("conf", pred.confidence())
                    .update();
            return Outcome.visible();
        }
        String reason = reasonForLabel(pred.label());
        jdbc.sql(
                        """
                        UPDATE blogs
                        SET moderation_status = 'HIDDEN',
                            moderation_label = :label,
                            moderation_confidence = :conf,
                            moderation_reason = :reason,
                            moderated_at = now()
                        WHERE id = :id
                        """)
                .param("id", blogId)
                .param("label", pred.label())
                .param("conf", pred.confidence())
                .param("reason", reason)
                .update();

        UUID caseId =
                jdbc.sql(
                                """
                                INSERT INTO moderation_cases
                                    (target_type, blog_id, comment_id, author_id, content_snapshot,
                                     predicted_label, confidence, model_id, model_version, status)
                                VALUES
                                    ('BLOG', :blogId, NULL, :authorId, :content,
                                     :label, :conf, :modelId, :modelVersion, 'AUTO_HIDDEN')
                                RETURNING id
                                """)
                        .param("blogId", blogId)
                        .param("authorId", authorId)
                        .param("content", content)
                        .param("label", pred.label())
                        .param("conf", pred.confidence())
                        .param("modelId", pred.modelId())
                        .param("modelVersion", pred.modelVersion())
                        .query(UUID.class)
                        .single();

        createNotification(
                authorId,
                caseId,
                blogId,
                null,
                "CONTENT_HIDDEN",
                "Bài viết của bạn đã bị ẩn",
                hiddenMessage("Bài viết", pred.label()));
        return Outcome.hidden(caseId, pred.label(), reason);
    }

    @Transactional
    protected Outcome applyCommentPrediction(
            UUID commentId,
            UUID blogId,
            UUID authorId,
            String content,
            ModerationClient.Prediction pred) {
        if (pred.label() == 0) {
            jdbc.sql(
                            """
                            UPDATE comments
                            SET moderation_status = 'VISIBLE',
                                moderation_label = 0,
                                moderation_confidence = :conf,
                                moderation_reason = NULL,
                                moderated_at = now()
                            WHERE id = :id
                            """)
                    .param("id", commentId)
                    .param("conf", pred.confidence())
                    .update();
            return Outcome.visible();
        }
        String reason = reasonForLabel(pred.label());
        jdbc.sql(
                        """
                        UPDATE comments
                        SET moderation_status = 'HIDDEN',
                            moderation_label = :label,
                            moderation_confidence = :conf,
                            moderation_reason = :reason,
                            moderated_at = now()
                        WHERE id = :id
                        """)
                .param("id", commentId)
                .param("label", pred.label())
                .param("conf", pred.confidence())
                .param("reason", reason)
                .update();

        UUID caseId =
                jdbc.sql(
                                """
                                INSERT INTO moderation_cases
                                    (target_type, blog_id, comment_id, author_id, content_snapshot,
                                     predicted_label, confidence, model_id, model_version, status)
                                VALUES
                                    ('COMMENT', :blogId, :commentId, :authorId, :content,
                                     :label, :conf, :modelId, :modelVersion, 'AUTO_HIDDEN')
                                RETURNING id
                                """)
                        .param("blogId", blogId)
                        .param("commentId", commentId)
                        .param("authorId", authorId)
                        .param("content", content)
                        .param("label", pred.label())
                        .param("conf", pred.confidence())
                        .param("modelId", pred.modelId())
                        .param("modelVersion", pred.modelVersion())
                        .query(UUID.class)
                        .single();

        createNotification(
                authorId,
                caseId,
                blogId,
                commentId,
                "CONTENT_HIDDEN",
                "Bình luận của bạn đã bị ẩn",
                hiddenMessage("Bình luận", pred.label()));
        return Outcome.hidden(caseId, pred.label(), reason);
    }

    private void markBlogClean(UUID blogId) {
        jdbc.sql(
                        """
                        UPDATE blogs
                        SET moderation_status = 'VISIBLE',
                            moderation_label = 0,
                            moderation_reason = NULL,
                            moderated_at = now()
                        WHERE id = :id
                        """)
                .param("id", blogId)
                .update();
    }

    private void markCommentClean(UUID commentId) {
        jdbc.sql(
                        """
                        UPDATE comments
                        SET moderation_status = 'VISIBLE',
                            moderation_label = 0,
                            moderation_reason = NULL,
                            moderated_at = now()
                        WHERE id = :id
                        """)
                .param("id", commentId)
                .update();
    }

    private void createNotification(
            UUID recipientId,
            UUID caseId,
            UUID blogId,
            UUID commentId,
            String type,
            String title,
            String message) {
        jdbc.sql(
                        """
                        INSERT INTO moderation_notifications
                            (recipient_id, case_id, blog_id, comment_id, type, title, message)
                        VALUES
                            (:recipientId, :caseId, :blogId, :commentId, :type, :title, :message)
                        """)
                .param("recipientId", recipientId)
                .param("caseId", caseId)
                .param("blogId", blogId)
                .param("commentId", commentId)
                .param("type", type)
                .param("title", title)
                .param("message", message)
                .update();
    }

    @Transactional
    public CaseSummary submitAppeal(UUID actor, UUID caseId, String rawReason) {
        String reason = rawReason == null ? "" : rawReason.strip();
        if (reason.isEmpty() || reason.codePointCount(0, reason.length()) > MAX_APPEAL_REASON) {
            throw new AppException(
                    ErrorCode.VALIDATION_FAILED,
                    Map.of("reason", "Nhập lý do khiếu nại từ 1 đến 1000 ký tự"));
        }
        var row =
                jdbc.sql(
                                """
                                SELECT id, author_id, status
                                FROM moderation_cases
                                WHERE id = :id
                                FOR UPDATE
                                """)
                        .param("id", caseId)
                        .query(
                                (rs, i) ->
                                        new Object[] {
                                            rs.getObject("id", UUID.class),
                                            rs.getObject("author_id", UUID.class),
                                            rs.getString("status")
                                        })
                        .optional()
                        .orElseThrow(() -> new AppException(ErrorCode.MODERATION_CASE_NOT_FOUND));
        UUID authorId = (UUID) row[1];
        String status = (String) row[2];
        if (!actor.equals(authorId)) {
            throw new AppException(ErrorCode.FORBIDDEN);
        }
        if (!"AUTO_HIDDEN".equals(status)) {
            throw new AppException(ErrorCode.APPEAL_ALREADY_SUBMITTED);
        }
        jdbc.sql(
                        """
                        UPDATE moderation_cases
                        SET status = 'APPEALED',
                            appeal_reason = :reason,
                            appealed_at = now(),
                            updated_at = now()
                        WHERE id = :id
                        """)
                .param("id", caseId)
                .param("reason", reason)
                .update();
        return getCase(caseId);
    }

    @Transactional(readOnly = true)
    public List<CaseSummary> userCases(UUID userId) {
        return jdbc.sql(CASE_SELECT + " WHERE mc.author_id = :userId ORDER BY mc.created_at DESC LIMIT 50")
                .param("userId", userId)
                .query(this::mapCase)
                .list();
    }

    @Transactional(readOnly = true)
    public Map<UUID, CaseBrief> latestCasesForBlogs(Collection<UUID> blogIds) {
        if (blogIds == null || blogIds.isEmpty()) return Map.of();
        Map<UUID, CaseBrief> map = new HashMap<>();
        jdbc.sql(
                        """
                        SELECT DISTINCT ON (blog_id)
                            blog_id, id, status, predicted_label, appeal_reason, review_note
                        FROM moderation_cases
                        WHERE target_type = 'BLOG' AND blog_id IN (:ids)
                        ORDER BY blog_id, created_at DESC
                        """)
                .param("ids", blogIds)
                .query(
                        (rs, i) -> {
                            UUID blogId = rs.getObject("blog_id", UUID.class);
                            map.put(
                                    blogId,
                                    new CaseBrief(
                                            rs.getObject("id", UUID.class),
                                            rs.getString("status"),
                                            rs.getInt("predicted_label"),
                                            rs.getString("appeal_reason"),
                                            rs.getString("review_note")));
                            return null;
                        })
                .list();
        return map;
    }

    @Transactional(readOnly = true)
    public Map<UUID, CaseBrief> latestCasesForComments(Collection<UUID> commentIds) {
        if (commentIds == null || commentIds.isEmpty()) return Map.of();
        Map<UUID, CaseBrief> map = new HashMap<>();
        jdbc.sql(
                        """
                        SELECT DISTINCT ON (comment_id)
                            comment_id, id, status, predicted_label, appeal_reason, review_note
                        FROM moderation_cases
                        WHERE target_type = 'COMMENT' AND comment_id IN (:ids)
                        ORDER BY comment_id, created_at DESC
                        """)
                .param("ids", commentIds)
                .query(
                        (rs, i) -> {
                            UUID commentId = rs.getObject("comment_id", UUID.class);
                            map.put(
                                    commentId,
                                    new CaseBrief(
                                            rs.getObject("id", UUID.class),
                                            rs.getString("status"),
                                            rs.getInt("predicted_label"),
                                            rs.getString("appeal_reason"),
                                            rs.getString("review_note")));
                            return null;
                        })
                .list();
        return map;
    }

    @Transactional(readOnly = true)
    public ModerationStats adminStats() {
        return jdbc.sql(
                        """
                        SELECT
                            count(*) FILTER (WHERE status = 'APPEALED') AS appealed,
                            count(*) FILTER (WHERE status = 'AUTO_HIDDEN') AS auto_hidden,
                            count(*) FILTER (WHERE status = 'APPROVED_VISIBLE') AS restored,
                            count(*) FILTER (WHERE status = 'CONFIRMED_HIDDEN') AS confirmed_hidden,
                            count(*) FILTER (WHERE final_label IS NOT NULL) AS feedback_samples
                        FROM moderation_cases
                        """)
                .query(
                        (rs, i) ->
                                new ModerationStats(
                                        rs.getLong("appealed"),
                                        rs.getLong("auto_hidden"),
                                        rs.getLong("restored"),
                                        rs.getLong("confirmed_hidden"),
                                        rs.getLong("feedback_samples")))
                .single();
    }

    @Transactional(readOnly = true)
    public CasePage adminListCases(String status, String targetType, Integer label, int page, int size) {
        int safePage = Math.max(0, page);
        int safeSize = Math.min(Math.max(size, 1), 50);
        StringBuilder where = new StringBuilder(" WHERE 1=1 ");
        Map<String, Object> params = new HashMap<>();
        if (status != null && !status.isBlank() && !"ALL".equalsIgnoreCase(status)) {
            if ("RESOLVED".equalsIgnoreCase(status)) {
                where.append(" AND mc.status IN ('APPROVED_VISIBLE', 'CONFIRMED_HIDDEN') ");
            } else {
                where.append(" AND mc.status = :status ");
                params.put("status", status.toUpperCase());
            }
        }
        if (targetType != null && !targetType.isBlank() && !"ALL".equalsIgnoreCase(targetType)) {
            where.append(" AND mc.target_type = :targetType ");
            params.put("targetType", targetType.toUpperCase());
        }
        if (label != null && (label == 1 || label == 2)) {
            where.append(" AND mc.predicted_label = :label ");
            params.put("label", label);
        }

        var countQuery = jdbc.sql("SELECT count(*) FROM moderation_cases mc " + where);
        for (var e : params.entrySet()) countQuery.param(e.getKey(), e.getValue());
        long total = countQuery.query(Long.class).single();

        String order =
                " ORDER BY CASE WHEN mc.status = 'APPEALED' THEN 0 WHEN mc.status = 'AUTO_HIDDEN' THEN 1 ELSE 2 END, mc.updated_at DESC LIMIT :limit OFFSET :offset ";
        var listQuery = jdbc.sql(CASE_SELECT + where + order);
        for (var e : params.entrySet()) listQuery.param(e.getKey(), e.getValue());
        listQuery.param("limit", safeSize);
        listQuery.param("offset", safePage * safeSize);
        List<CaseSummary> items = listQuery.query(this::mapCase).list();

        return new CasePage(items, safePage, safeSize, total);
    }

    @Transactional(readOnly = true)
    public CaseSummary getCase(UUID caseId) {
        return jdbc.sql(CASE_SELECT + " WHERE mc.id = :id")
                .param("id", caseId)
                .query(this::mapCase)
                .optional()
                .orElseThrow(() -> new AppException(ErrorCode.MODERATION_CASE_NOT_FOUND));
    }

    @Transactional
    public CaseSummary adminReviewCase(
            String adminActor,
            UUID caseId,
            String decision,
            Integer confirmedLabel,
            String rawNote) {
        String action = "RESTORE".equalsIgnoreCase(decision) ? "MODERATION_RESTORE" : "MODERATION_CONFIRM_HIDDEN";
        return activity.track(
                adminActor,
                action,
                caseId.toString(),
                () -> {
                    String note = rawNote == null ? null : rawNote.strip();
                    if (note != null && note.codePointCount(0, note.length()) > MAX_REVIEW_NOTE) {
                        throw new AppException(
                                ErrorCode.VALIDATION_FAILED,
                                Map.of("note", "Ghi chú tối đa 1000 ký tự"));
                    }
                    if (note != null && note.isEmpty()) note = null;

                    CaseSummary current = getCase(caseId);
                    UUID adminId = UUID.fromString(adminActor);

                    if ("RESTORE".equalsIgnoreCase(decision)) {
                        jdbc.sql(
                                        """
                                        UPDATE moderation_cases
                                        SET status = 'APPROVED_VISIBLE',
                                            reviewer_id = :adminId,
                                            review_note = :note,
                                            final_label = 0,
                                            reviewed_at = now(),
                                            updated_at = now()
                                        WHERE id = :id
                                        """)
                                .param("id", caseId)
                                .param("adminId", adminId)
                                .param("note", note)
                                .update();

                        if ("BLOG".equals(current.targetType())) {
                            jdbc.sql(
                                            """
                                            UPDATE blogs
                                            SET moderation_status = 'VISIBLE',
                                                moderation_label = 0,
                                                moderation_reason = NULL,
                                                moderated_at = now()
                                            WHERE id = :id
                                            """)
                                    .param("id", current.blogId())
                                    .update();
                        } else {
                            jdbc.sql(
                                            """
                                            UPDATE comments
                                            SET moderation_status = 'VISIBLE',
                                                moderation_label = 0,
                                                moderation_reason = NULL,
                                                moderated_at = now()
                                            WHERE id = :id
                                            """)
                                    .param("id", current.commentId())
                                    .update();
                        }

                        String targetName = "BLOG".equals(current.targetType()) ? "Bài viết" : "Bình luận";
                        createNotification(
                                current.authorId(),
                                caseId,
                                current.blogId(),
                                current.commentId(),
                                "APPEAL_APPROVED",
                                targetName + " của bạn đã được khôi phục",
                                note != null
                                        ? "Quản trị viên đã xem xét và mở lại nội dung của bạn. Ghi chú: " + note
                                        : "Quản trị viên đã xem xét và xác nhận nội dung phù hợp tiêu chuẩn cộng đồng. Nội dung của bạn đã hiển thị trở lại.");
                    } else if ("CONFIRM_HIDDEN".equalsIgnoreCase(decision)) {
                        int finalLbl =
                                (confirmedLabel != null && (confirmedLabel == 1 || confirmedLabel == 2))
                                        ? confirmedLabel
                                        : current.predictedLabel();
                        String reason = reasonForLabel(finalLbl);
                        jdbc.sql(
                                        """
                                        UPDATE moderation_cases
                                        SET status = 'CONFIRMED_HIDDEN',
                                            reviewer_id = :adminId,
                                            review_note = :note,
                                            final_label = :finalLabel,
                                            reviewed_at = now(),
                                            updated_at = now()
                                        WHERE id = :id
                                        """)
                                .param("id", caseId)
                                .param("adminId", adminId)
                                .param("note", note)
                                .param("finalLabel", finalLbl)
                                .update();

                        if ("BLOG".equals(current.targetType())) {
                            jdbc.sql(
                                            """
                                            UPDATE blogs
                                            SET moderation_status = 'HIDDEN',
                                                moderation_label = :finalLabel,
                                                moderation_reason = :reason,
                                                moderated_at = now()
                                            WHERE id = :id
                                            """)
                                    .param("id", current.blogId())
                                    .param("finalLabel", finalLbl)
                                    .param("reason", reason)
                                    .update();
                        } else {
                            jdbc.sql(
                                            """
                                            UPDATE comments
                                            SET moderation_status = 'HIDDEN',
                                                moderation_label = :finalLabel,
                                                moderation_reason = :reason,
                                                moderated_at = now()
                                            WHERE id = :id
                                            """)
                                    .param("id", current.commentId())
                                    .param("finalLabel", finalLbl)
                                    .param("reason", reason)
                                    .update();
                        }

                        String targetName = "BLOG".equals(current.targetType()) ? "Bài viết" : "Bình luận";
                        createNotification(
                                current.authorId(),
                                caseId,
                                current.blogId(),
                                current.commentId(),
                                "APPEAL_REJECTED",
                                targetName + " vẫn được giữ ẩn",
                                note != null
                                        ? "Quản trị viên xác nhận nội dung vi phạm tiêu chuẩn cộng đồng. Ghi chú: " + note
                                        : "Sau khi xem xét lại, quản trị viên xác nhận nội dung chứa ngôn từ không chuẩn mực nên vẫn được giữ ẩn.");
                    } else {
                        throw new AppException(
                                ErrorCode.VALIDATION_FAILED,
                                Map.of("decision", "Use RESTORE or CONFIRM_HIDDEN"));
                    }
                    return getCase(caseId);
                });
    }

    @Transactional(readOnly = true)
    public List<Map<String, Object>> feedbackSamplesForTraining() {
        return jdbc.sql(
                        """
                        SELECT content_snapshot, final_label
                        FROM moderation_cases
                        WHERE final_label IS NOT NULL
                          AND length(btrim(content_snapshot)) > 0
                        ORDER BY reviewed_at DESC
                        LIMIT 5000
                        """)
                .query(
                        (rs, i) ->
                                Map.<String, Object>of(
                                        "text", rs.getString("content_snapshot"),
                                        "label", rs.getInt("final_label")))
                .list();
    }

    public int processPendingBatch() {
        int processed = 0;
        var pendingBlogs =
                jdbc.sql(
                                """
                                SELECT id, author_id, content
                                FROM blogs
                                WHERE moderation_status = 'PENDING'
                                ORDER BY created_at ASC
                                LIMIT 15
                                """)
                        .query(
                                (rs, i) ->
                                        new Object[] {
                                            rs.getObject("id", UUID.class),
                                            rs.getObject("author_id", UUID.class),
                                            rs.getString("content")
                                        })
                        .list();
        for (Object[] row : pendingBlogs) {
            Outcome outcome = evaluateBlog((UUID) row[0], (UUID) row[1], (String) row[2]);
            if ("PENDING".equals(outcome.status())) return processed;
            processed++;
        }

        var pendingComments =
                jdbc.sql(
                                """
                                SELECT id, blog_id, author_id, content
                                FROM comments
                                WHERE moderation_status = 'PENDING' AND deleted_at IS NULL
                                ORDER BY created_at ASC
                                LIMIT 15
                                """)
                        .query(
                                (rs, i) ->
                                        new Object[] {
                                            rs.getObject("id", UUID.class),
                                            rs.getObject("blog_id", UUID.class),
                                            rs.getObject("author_id", UUID.class),
                                            rs.getString("content")
                                        })
                        .list();
        for (Object[] row : pendingComments) {
            Outcome outcome =
                    evaluateComment(
                            (UUID) row[0], (UUID) row[1], (UUID) row[2], (String) row[3]);
            if ("PENDING".equals(outcome.status())) return processed;
            processed++;
        }
        return processed;
    }

    public static String reasonForLabel(int label) {
        return switch (label) {
            case 2 -> "Nội dung chứa ngôn từ gây thù địch hoặc công kích cá nhân/nhóm (HATE).";
            case 1 -> "Nội dung chứa từ ngữ xúc phạm hoặc không chuẩn mực (OFFENSIVE).";
            default -> null;
        };
    }

    private static String hiddenMessage(String targetName, int label) {
        String detail =
                label == 2
                        ? "ngôn từ gây thù địch hoặc công kích"
                        : "từ ngữ xúc phạm hoặc không chuẩn mực";
        return targetName
                + " của bạn đã bị tạm ẩn do hệ thống phát hiện "
                + detail
                + ". Nếu bạn cho rằng đây là nhầm lẫn, hãy bấm vào thông báo này để gửi khiếu nại cho quản trị viên xem xét lại.";
    }

    private static final String CASE_SELECT =
            """
            SELECT mc.id, mc.target_type, mc.blog_id, mc.comment_id, mc.author_id,
                   u.username AS author_username, u.fullname AS author_fullname,
                   mc.content_snapshot, mc.predicted_label, mc.confidence,
                   mc.model_id, mc.model_version, mc.status,
                   mc.appeal_reason, mc.appealed_at,
                   mc.reviewer_id, r.username AS reviewer_username,
                   mc.review_note, mc.final_label, mc.reviewed_at,
                   mc.created_at, mc.updated_at
            FROM moderation_cases mc
            JOIN users u ON u.id = mc.author_id
            LEFT JOIN users r ON r.id = mc.reviewer_id
            """;

    private CaseSummary mapCase(java.sql.ResultSet rs, int rowNum) throws java.sql.SQLException {
        return new CaseSummary(
                rs.getObject("id", UUID.class),
                rs.getString("target_type"),
                rs.getObject("blog_id", UUID.class),
                rs.getObject("comment_id", UUID.class),
                rs.getObject("author_id", UUID.class),
                rs.getString("author_username"),
                rs.getString("author_fullname"),
                rs.getString("content_snapshot"),
                rs.getInt("predicted_label"),
                rs.getDouble("confidence"),
                rs.getString("model_id"),
                rs.getString("model_version"),
                rs.getString("status"),
                rs.getString("appeal_reason"),
                ts(rs.getTimestamp("appealed_at")),
                rs.getString("reviewer_username"),
                rs.getString("review_note"),
                (Integer) rs.getObject("final_label"),
                ts(rs.getTimestamp("reviewed_at")),
                ts(rs.getTimestamp("created_at")),
                ts(rs.getTimestamp("updated_at")));
    }

    private static Instant ts(Timestamp value) {
        return value == null ? null : value.toInstant();
    }

    public record Outcome(String status, UUID caseId, Integer label, String reason) {
        public static Outcome visible() {
            return new Outcome("VISIBLE", null, 0, null);
        }

        public static Outcome pending() {
            return new Outcome("PENDING", null, null, null);
        }

        public static Outcome hidden(UUID caseId, int label, String reason) {
            return new Outcome("HIDDEN", caseId, label, reason);
        }
    }

    public record CaseBrief(
            UUID caseId,
            String status,
            int predictedLabel,
            String appealReason,
            String reviewNote) {}

    public record ModerationStats(
            long appealed,
            long autoHidden,
            long restored,
            long confirmedHidden,
            long feedbackSamples) {}

    public record CasePage(List<CaseSummary> items, int page, int size, long total) {}

    public record CaseSummary(
            UUID id,
            String targetType,
            UUID blogId,
            UUID commentId,
            UUID authorId,
            String authorUsername,
            String authorFullname,
            String content,
            int predictedLabel,
            double confidence,
            String modelId,
            String modelVersion,
            String status,
            String appealReason,
            Instant appealedAt,
            String reviewerUsername,
            String reviewNote,
            Integer finalLabel,
            Instant reviewedAt,
            Instant createdAt,
            Instant updatedAt) {}
}
