package ctu.soulspace.service;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.nio.charset.StandardCharsets;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.util.Base64;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class NotificationService {
    private static final int DEFAULT_LIMIT = 20;
    private static final int MAX_LIMIT = 50;
    private static final int MAX_CURSOR_LENGTH = 100;
    private static final String VISIBLE =
            """
            JOIN blogs b ON b.id = n.blog_id
            LEFT JOIN comments c ON c.id = n.comment_id AND c.blog_id = n.blog_id
            WHERE n.recipient_id = :recipient
              AND ((b.published AND b.moderation_status <> 'HIDDEN') OR b.author_id = :recipient)
              AND (n.comment_id IS NULL OR (c.id IS NOT NULL AND c.deleted_at IS NULL
                   AND (c.moderation_status <> 'HIDDEN' OR c.author_id = :recipient)))
            """;

    private static final String COMBINED =
            """
            SELECT n.id, n.type, n.actor_id, u.fullname AS actor_fullname,
                   n.blog_id, n.comment_id, NULL::uuid AS case_id,
                   NULL::text AS title, NULL::text AS message,
                   n.created_at, n.read_at
            FROM notifications n
            JOIN users u ON u.id = n.actor_id
            """
                    + VISIBLE
                    + """
            UNION ALL
            SELECT mn.id, mn.type, NULL::uuid AS actor_id, 'Hệ thống kiểm duyệt SoulSpace' AS actor_fullname,
                   mn.blog_id, mn.comment_id, mn.case_id,
                   mn.title, mn.message,
                   mn.created_at, mn.read_at
            FROM moderation_notifications mn
            WHERE mn.recipient_id = :recipient
            """;

    private final JdbcClient jdbc;

    public NotificationService(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page list(UUID recipient, String requestedLimit, String cursor) {
        int limit = limit(requestedLimit);
        Cursor before = cursor == null ? null : Cursor.decode(cursor);
        var query =
                jdbc.sql(
                                "SELECT * FROM (\n"
                                        + COMBINED
                                        + "\n) combined\n"
                                        + (before == null
                                                ? ""
                                                : "WHERE (combined.created_at, combined.id) < (:createdAt, :id)\n")
                                        + "ORDER BY combined.created_at DESC, combined.id DESC LIMIT :limit")
                        .param("recipient", recipient)
                        .param("limit", limit + 1);
        if (before != null) {
            query.param("createdAt", before.createdAt().atOffset(ZoneOffset.UTC))
                    .param("id", before.id());
        }
        List<Item> rows =
                query.query(
                                (rs, row) ->
                                        new Item(
                                                rs.getObject("id", UUID.class),
                                                rs.getString("type"),
                                                new Actor(
                                                        rs.getObject("actor_id", UUID.class),
                                                        rs.getString("actor_fullname")),
                                                rs.getObject("blog_id", UUID.class),
                                                rs.getObject("comment_id", UUID.class),
                                                rs.getObject("case_id", UUID.class),
                                                rs.getString("title"),
                                                rs.getString("message"),
                                                instant(rs, "created_at"),
                                                instant(rs, "read_at")))
                        .list();
        List<Item> items = rows.subList(0, Math.min(rows.size(), limit));
        String nextCursor = null;
        if (rows.size() > limit) {
            Item last = items.getLast();
            nextCursor = new Cursor(last.createdAt(), last.id()).encode();
        }
        long unreadCount =
                jdbc.sql(
                                "SELECT (SELECT count(*) FROM notifications n "
                                        + VISIBLE
                                        + "AND n.read_at IS NULL) + "
                                        + "(SELECT count(*) FROM moderation_notifications mn "
                                        + "WHERE mn.recipient_id = :recipient AND mn.read_at IS NULL)")
                        .param("recipient", recipient)
                        .query(Long.class)
                        .single();
        return new Page(items, nextCursor, unreadCount);
    }

    @Transactional
    public ReadResult markRead(UUID recipient, UUID id) {
        var mod =
                jdbc.sql(
                                """
                                UPDATE moderation_notifications
                                SET read_at = COALESCE(read_at, now())
                                WHERE recipient_id = :recipient AND id = :id
                                RETURNING id, read_at
                                """)
                        .param("recipient", recipient)
                        .param("id", id)
                        .query(
                                (rs, row) ->
                                        new ReadResult(
                                                rs.getObject("id", UUID.class),
                                                instant(rs, "read_at")))
                        .optional();
        if (mod.isPresent()) return mod.get();
        return jdbc.sql(
                        """
                UPDATE notifications
                SET read_at = COALESCE(read_at, now())
                WHERE id = (SELECT n.id FROM notifications n
                """
                                + VISIBLE
                                + "AND n.id = :id) RETURNING id, read_at")
                .param("id", id)
                .param("recipient", recipient)
                .query(
                        (rs, row) ->
                                new ReadResult(
                                        rs.getObject("id", UUID.class), instant(rs, "read_at")))
                .optional()
                .orElseThrow(() -> new AppException(ErrorCode.NOTIFICATION_NOT_FOUND));
    }

    @Transactional
    public ReadAllResult markAllRead(UUID recipient) {
        int updated =
                jdbc.sql(
                                """
                UPDATE notifications target
                SET read_at = now()
                WHERE target.read_at IS NULL
                  AND target.id IN (SELECT n.id FROM notifications n
                """
                                        + VISIBLE
                                        + "AND n.read_at IS NULL)")
                        .param("recipient", recipient)
                        .update();
        updated +=
                jdbc.sql(
                                """
                UPDATE moderation_notifications
                SET read_at = now()
                WHERE recipient_id = :recipient AND read_at IS NULL
                """)
                        .param("recipient", recipient)
                        .update();
        return new ReadAllResult(updated);
    }

    private static int limit(String value) {
        if (value == null) return DEFAULT_LIMIT;
        try {
            int limit = Integer.parseInt(value);
            if (limit >= 1 && limit <= MAX_LIMIT) return limit;
        } catch (NumberFormatException invalid) {
            // Return the same validation error for invalid numbers and out-of-range values.
        }
        throw new AppException(
                ErrorCode.VALIDATION_FAILED, Map.of("limit", "Use 1 to " + MAX_LIMIT));
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        OffsetDateTime value = rs.getObject(column, OffsetDateTime.class);
        return value == null ? null : value.toInstant();
    }

    private record Cursor(Instant createdAt, UUID id) {
        String encode() {
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString((createdAt + "|" + id).getBytes(StandardCharsets.UTF_8));
        }

        static Cursor decode(String value) {
            try {
                if (value.length() > MAX_CURSOR_LENGTH) throw new IllegalArgumentException();
                String decoded =
                        new String(Base64.getUrlDecoder().decode(value), StandardCharsets.UTF_8);
                String[] parts = decoded.split("\\|", -1);
                if (parts.length != 2 || parts[0].indexOf('-') != 4)
                    throw new IllegalArgumentException();
                Cursor cursor = new Cursor(Instant.parse(parts[0]), UUID.fromString(parts[1]));
                if (!cursor.encode().equals(value)) throw new IllegalArgumentException();
                return cursor;
            } catch (IllegalArgumentException | DateTimeParseException invalid) {
                throw new AppException(
                        ErrorCode.VALIDATION_FAILED, Map.of("cursor", "Invalid cursor"));
            }
        }
    }

    public record Actor(UUID id, String fullname) {}

    public record Item(
            UUID id,
            String type,
            Actor actor,
            UUID blogId,
            UUID commentId,
            UUID caseId,
            String title,
            String message,
            Instant createdAt,
            Instant readAt) {}

    public record Page(List<Item> items, String nextCursor, long unreadCount) {}

    public record ReadResult(UUID id, Instant readAt) {}

    public record ReadAllResult(int updatedCount) {}
}
