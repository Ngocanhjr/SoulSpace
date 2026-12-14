package ctu.soulspace.admin;

import ctu.soulspace.classification.TopicJobs;
import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.exception.AppException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AdminContent {
    private static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");
    private static final List<String> JOB_STATES =
            List.of("PENDING", "PROCESSING", "COMPLETED", "FAILED", "SKIPPED");
    private static final Pattern SLUG = Pattern.compile("[a-z0-9]+(?:-[a-z0-9]+)*");
    private static final String HAS_TOPICS =
            """
            EXISTS (SELECT 1 FROM blog_categories bc
                    WHERE bc.blog_id=b.id AND bc.category_source=b.category_mode)
            """;
    private static final String POST_FIELDS =
            """
            SELECT b.id,b.content,u.fullname,u.username,b.created_at,b.likes_count,b.comments_count,
                   b.category_mode,b.published,j.status,j.model_id,j.model_version,j.classified_at
            """;
    private static final String PUBLIC_POSTS =
            """
            FROM blogs b JOIN users u ON u.id=b.author_id
            LEFT JOIN topic_classification_jobs j ON j.blog_id=b.id
            WHERE b.published
            """;
    private static final String POST_PERIOD =
            " AND b.created_at >= :start AND b.created_at < :end ";

    private final NamedParameterJdbcTemplate db;
    private final TopicJobs jobs;

    AdminContent(NamedParameterJdbcTemplate db, TopicJobs jobs) {
        this.db = db;
        this.jobs = jobs;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Dashboard dashboard(int days) {
        if (days < 1 || days > 365) throw new AppException(ErrorCode.VALIDATION_FAILED);
        LocalDate end = LocalDate.now(REPORT_ZONE).plusDays(1);
        LocalDate start = end.minusDays(days);
        var period =
                Map.of(
                        "start", start.atStartOfDay(REPORT_ZONE).toOffsetDateTime(),
                        "end", end.atStartOfDay(REPORT_ZONE).toOffsetDateTime(),
                        "firstDay", start,
                        "days", days,
                        "zone", REPORT_ZONE.getId());
        var series =
                db.query(
                        """
                WITH activity(day,users,posts,comments) AS (
                    SELECT (u.created_at AT TIME ZONE :zone)::date,count(*),0,0
                    FROM users u WHERE u.created_at >= :start AND u.created_at < :end GROUP BY 1
                    UNION ALL
                    SELECT (b.created_at AT TIME ZONE :zone)::date,0,count(*),0
                    FROM blogs b WHERE b.published
                """
                                + POST_PERIOD
                                + """
                     GROUP BY 1
                    UNION ALL
                    SELECT (c.created_at AT TIME ZONE :zone)::date,0,0,count(*)
                    FROM comments c JOIN blogs b ON b.id=c.blog_id AND b.published
                    WHERE c.deleted_at IS NULL AND c.created_at >= :start AND c.created_at < :end
                    GROUP BY 1
                ), calendar AS (
                    SELECT cast(:firstDay AS date)+n AS day FROM generate_series(0,:days-1) g(n)
                )
                SELECT d.day,coalesce(sum(a.users),0) users,coalesce(sum(a.posts),0) posts,
                       coalesce(sum(a.comments),0) comments
                FROM calendar d LEFT JOIN activity a USING (day) GROUP BY d.day ORDER BY d.day
                """,
                        period,
                        (row, i) ->
                                new Day(
                                        row.getObject("day", LocalDate.class),
                                        row.getLong("users"),
                                        row.getLong("posts"),
                                        row.getLong("comments")));
        long posted = series.stream().mapToLong(Day::posts).sum();
        long classified =
                db.queryForObject(
                        "SELECT count(*) FROM blogs b WHERE b.published "
                                + POST_PERIOD
                                + " AND "
                                + HAS_TOPICS,
                        period,
                        Long.class);
        Map<String, Long> jobCounts = new LinkedHashMap<>();
        JOB_STATES.forEach(state -> jobCounts.put(state, 0L));
        db.query(
                """
                SELECT j.status,count(*) AS jobs
                FROM topic_classification_jobs j JOIN blogs b ON b.id=j.blog_id
                WHERE b.published
                """
                        + POST_PERIOD
                        + " GROUP BY j.status",
                period,
                row -> {
                    jobCounts.put(row.getString("status"), row.getLong("jobs"));
                });
        var active =
                db.query(
                        """
                SELECT model_id,model_version,threshold,activated_at FROM topic_model_config
                WHERE singleton AND model_id IS NOT NULL
                """,
                        (row, i) ->
                                new ActiveModel(
                                        row.getString("model_id"), row.getString("model_version"),
                                        row.getDouble("threshold"), instant(row, "activated_at")));
        Totals totals = db.queryForObject("""
                SELECT (SELECT count(*) FROM users),
                       (SELECT count(*) FROM blogs WHERE published),
                       (SELECT count(*) FROM comments c JOIN blogs b ON b.id=c.blog_id
                        WHERE b.published AND c.deleted_at IS NULL)
                """, Map.of(), (row, i) -> new Totals(row.getLong(1), row.getLong(2), row.getLong(3)));
        return new Dashboard(
                totals,
                series.stream().mapToLong(Day::users).sum(),
                posted,
                series.stream().mapToLong(Day::comments).sum(),
                classified,
                posted - classified,
                jobCounts,
                active.isEmpty() ? null : active.getFirst(),
                series,
                topics(POST_PERIOD, period));
    }

    public List<Topic> topics() {
        return topics("", Map.of());
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public LiveResults liveResults(int limit, String range) {
        if (limit < 1 || limit > 100 || range == null) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        Instant since =
                switch (range) {
                    case "all" -> null;
                    case "1h" -> Instant.now().minus(Duration.ofHours(1));
                    case "today" ->
                            LocalDate.now(REPORT_ZONE).atStartOfDay(REPORT_ZONE).toInstant();
                    case "3d" ->
                            LocalDate.now(REPORT_ZONE)
                                    .minusDays(2)
                                    .atStartOfDay(REPORT_ZONE)
                                    .toInstant();
                    case "7d" ->
                            LocalDate.now(REPORT_ZONE)
                                    .minusDays(6)
                                    .atStartOfDay(REPORT_ZONE)
                                    .toInstant();
                    case "30d" ->
                            LocalDate.now(REPORT_ZONE)
                                    .minusDays(29)
                                    .atStartOfDay(REPORT_ZONE)
                                    .toInstant();
                    case "90d" ->
                            LocalDate.now(REPORT_ZONE)
                                    .minusDays(89)
                                    .atStartOfDay(REPORT_ZONE)
                                    .toInstant();
                    default -> throw new AppException(ErrorCode.VALIDATION_FAILED);
                };
        var activeRows =
                db.query(
                        """
                        SELECT model_id,model_version,threshold,activated_at FROM topic_model_config
                        WHERE singleton AND model_id IS NOT NULL
                        """,
                        (row, i) ->
                                new ActiveModel(
                                        row.getString("model_id"),
                                        row.getString("model_version"),
                                        row.getDouble("threshold"),
                                        instant(row, "activated_at")));
        ActiveModel activeModel = activeRows.isEmpty() ? null : activeRows.getFirst();
        long totalPosts =
                db.queryForObject(
                        "SELECT count(*) FROM blogs WHERE published", Map.of(), Long.class);
        long totalEligible =
                db.queryForObject(
                        """
                        SELECT count(*) FROM blogs
                        WHERE published AND category_mode='AUTO' AND content ~ '[^[:space:]]'
                        """,
                        Map.of(),
                        Long.class);
        long classifiedTotal =
                db.queryForObject(
                        "SELECT count(*) FROM blogs b WHERE b.published AND " + HAS_TOPICS,
                        Map.of(),
                        Long.class);
        long classifiedByActiveModel =
                activeModel == null
                        ? 0L
                        : db.queryForObject(
                                """
                                SELECT count(*) FROM topic_classification_jobs j
                                JOIN blogs b ON b.id=j.blog_id
                                WHERE b.published AND b.category_mode='AUTO'
                                  AND j.status='COMPLETED'
                                  AND j.model_id=:modelId
                                  AND j.model_version=:modelVersion
                                """,
                                Map.of(
                                        "modelId", activeModel.id(),
                                        "modelVersion", activeModel.version()),
                                Long.class);
        Map<String, Long> jobCounts = new LinkedHashMap<>();
        JOB_STATES.forEach(state -> jobCounts.put(state, 0L));
        db.query(
                """
                SELECT j.status,count(*) AS jobs
                FROM topic_classification_jobs j JOIN blogs b ON b.id=j.blog_id
                WHERE b.published
                GROUP BY j.status
                """,
                Map.of(),
                row -> {
                    jobCounts.put(row.getString("status"), row.getLong("jobs"));
                });
        String rangeFilter = since == null ? "" : " AND b.created_at >= :since ";
        Map<String, Object> recentParams = new HashMap<>();
        recentParams.put("limit", limit);
        if (since != null) {
            recentParams.put("since", since.atOffset(ZoneOffset.UTC));
        }
        long recentPostsTotal =
                db.queryForObject(
                        "SELECT count(*) " + PUBLIC_POSTS + rangeFilter, recentParams, Long.class);
        var recent =
                db.query(
                        POST_FIELDS
                                + PUBLIC_POSTS
                                + rangeFilter
                                + """
                                 ORDER BY coalesce(j.classified_at, b.created_at) DESC,
                                          b.created_at DESC, b.id DESC
                                 LIMIT :limit
                                """,
                        recentParams,
                        AdminContent::postRow);
        return new LiveResults(
                Instant.now(),
                activeModel,
                totalPosts,
                totalEligible,
                classifiedTotal,
                classifiedByActiveModel,
                jobCounts,
                topics("", Map.of()),
                recentPostsTotal,
                withTopics(recent));
    }

    private List<Topic> topics(String period, Map<String, ?> parameters) {
        return db.query(
                """
                WITH scoped AS (
                    SELECT b.id,b.category_mode,b.comments_count FROM blogs b WHERE b.published
                """
                        + period
                        + """
                ), results AS (
                    SELECT c.id,c.slug,c.name,count(b.id) posts,coalesce(sum(b.comments_count),0) comments
                    FROM categories c
                    LEFT JOIN blog_categories bc ON bc.category_id=c.id
                    LEFT JOIN scoped b ON b.id=bc.blog_id AND b.category_mode=bc.category_source
                    GROUP BY c.id
                    UNION ALL
                    SELECT NULL,'unclassified','Chưa phân loại',count(*),coalesce(sum(b.comments_count),0)
                    FROM scoped b WHERE NOT
                """
                        + HAS_TOPICS
                        + """
                )
                SELECT * FROM results ORDER BY (id IS NULL),name,slug
                """,
                parameters,
                (row, i) ->
                        new Topic(
                                row.getObject("id", UUID.class),
                                row.getString("slug"),
                                row.getString("name"),
                                row.getLong("posts"),
                                row.getLong("comments")));
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Page posts(String topic, String q, String state, String sort, int page, int size) {
        if (page < 0
                || size < 1
                || size > 100
                || q.length() > 200
                || q.indexOf(0) >= 0
                || topic.length() > 100
                || (!topic.isEmpty() && !SLUG.matcher(topic).matches())
                || !(state.equals("ALL")
                        || state.equals("UNCLASSIFIED")
                        || JOB_STATES.contains(state))) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        String order =
                switch (sort) {
                    case "newest" -> "b.created_at DESC,b.id DESC";
                    case "oldest" -> "b.created_at,b.id";
                    case "likes" -> "b.likes_count DESC,b.created_at DESC,b.id DESC";
                    case "comments" -> "b.comments_count DESC,b.created_at DESC,b.id DESC";
                    default -> throw new AppException(ErrorCode.VALIDATION_FAILED);
                };
        String categoryFilter =
                switch (topic) {
                    case "" -> "";
                    case "unclassified" -> " AND NOT " + HAS_TOPICS;
                    default ->
                            """
                    AND EXISTS (SELECT 1 FROM blog_categories bc JOIN categories c ON c.id=bc.category_id
                                WHERE bc.blog_id=b.id AND bc.category_source=b.category_mode AND c.slug=:topic)
                    """;
                };
        String stateFilter =
                switch (state) {
                    case "ALL" -> "";
                    case "UNCLASSIFIED" -> " AND NOT " + HAS_TOPICS;
                    default -> " AND j.status=:status ";
                };
        q = q.strip();
        String searchFilter =
                q.isEmpty()
                        ? ""
                        : """
                 AND (strpos(lower(b.content),lower(:q))>0 OR strpos(lower(u.fullname),lower(:q))>0
                      OR strpos(lower(u.username),lower(:q))>0)
                """;
        var parameters =
                Map.of(
                        "topic",
                        topic,
                        "status",
                        state,
                        "q",
                        q,
                        "size",
                        size,
                        "offset",
                        (long) page * size);
        String from = PUBLIC_POSTS + categoryFilter + stateFilter + searchFilter;
        long total = db.queryForObject("SELECT count(*) " + from, parameters, Long.class);
        var rows =
                db.query(
                        POST_FIELDS + from + " ORDER BY " + order + " LIMIT :size OFFSET :offset",
                        parameters,
                        AdminContent::postRow);
        return new Page(withTopics(rows), page, size, total);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Detail detail(UUID id) {
        var post = find(id);
        var comments =
                db.query(
                        """
                SELECT c.id,c.parent_id,c.content,c.created_at,c.likes_count,c.deleted_at IS NOT NULL deleted,
                       CASE WHEN c.deleted_at IS NULL THEN u.fullname END AS author
                FROM comments c LEFT JOIN users u ON u.id=c.author_id WHERE c.blog_id=:id
                ORDER BY c.created_at,c.id
                """,
                        Map.of("id", id),
                        (row, i) ->
                                new Comment(
                                        row.getObject("id", UUID.class),
                                        row.getObject("parent_id", UUID.class),
                                        row.getString("content"),
                                        row.getString("author"),
                                        instant(row, "created_at"),
                                        row.getLong("likes_count"),
                                        row.getBoolean("deleted")));
        var images =
                db.query(
                        "SELECT asset_id FROM blog_images WHERE blog_id=:id ORDER BY position",
                        Map.of("id", id),
                        (row, i) -> "/api/v1/media/" + row.getObject("asset_id", UUID.class));
        return new Detail(post, comments, images);
    }

    @Transactional
    public Post assign(UUID id, List<UUID> categories) {
        if (categories == null
                || categories.isEmpty()
                || categories.size() > 15
                || categories.stream().anyMatch(c -> c == null)
                || new HashSet<>(categories).size() != categories.size()) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        lockPublicPost(id);
        var parameters = Map.of("id", id, "ids", categories);
        int found =
                db.queryForObject(
                        "SELECT count(*) FROM categories WHERE id IN (:ids)",
                        parameters,
                        Integer.class);
        if (found != categories.size()) throw new AppException(ErrorCode.VALIDATION_FAILED);
        db.update(
                "DELETE FROM blog_categories WHERE blog_id=:id AND category_source='MANUAL'",
                parameters);
        db.update(
                """
                INSERT INTO blog_categories(blog_id,category_id,category_source)
                SELECT :id,id,'MANUAL' FROM categories WHERE id IN (:ids)
                """,
                parameters);
        db.update(
                "UPDATE blogs SET category_mode='MANUAL' WHERE id=:id AND category_mode='AUTO'",
                parameters);
        return find(id);
    }

    @Transactional
    public int reclassify(UUID id) {
        lockPublicPost(id);
        return jobs.requeue("ONE", id);
    }

    private void lockPublicPost(UUID id) {
        // Use the worker's blog-before-job lock order while rechecking visibility.
        if (db.queryForList(
                        "SELECT id FROM blogs WHERE id=:id AND published FOR NO KEY UPDATE",
                        Map.of("id", id),
                        UUID.class)
                .isEmpty()) {
            throw new AppException(ErrorCode.BLOG_NOT_FOUND);
        }
    }

    private Post find(UUID id) {
        var rows =
                db.query(
                        POST_FIELDS + PUBLIC_POSTS + " AND b.id=:id",
                        Map.of("id", id),
                        AdminContent::postRow);
        if (rows.isEmpty()) throw new AppException(ErrorCode.BLOG_NOT_FOUND);
        return withTopics(rows).getFirst();
    }

    private List<Post> withTopics(List<Post> posts) {
        if (posts.isEmpty()) return posts;
        Map<UUID, List<Label>> byPost = new HashMap<>();
        db.query(
                """
                SELECT bc.blog_id,c.id,c.slug,c.name,bc.confidence
                FROM blog_categories bc JOIN blogs b ON b.id=bc.blog_id AND b.category_mode=bc.category_source
                JOIN categories c ON c.id=bc.category_id
                WHERE b.published AND b.id IN (:ids) ORDER BY c.name,c.slug
                """,
                Map.of("ids", posts.stream().map(Post::id).toList()),
                row -> {
                    var label =
                            new Label(
                                    row.getObject("id", UUID.class),
                                    row.getString("slug"),
                                    row.getString("name"),
                                    row.getObject("confidence", Double.class));
                    byPost.computeIfAbsent(
                                    row.getObject("blog_id", UUID.class),
                                    ignored -> new ArrayList<>())
                            .add(label);
                });
        return posts.stream()
                .map(p -> p.withTopics(byPost.getOrDefault(p.id(), List.of())))
                .toList();
    }

    private static Post postRow(ResultSet row, int index) throws SQLException {
        String categoryMode = row.getString("category_mode");
        boolean auto = "AUTO".equals(categoryMode);
        return new Post(
                row.getObject("id", UUID.class),
                row.getString("content"),
                row.getString("fullname"),
                row.getString("username"),
                instant(row, "created_at"),
                row.getLong("likes_count"),
                row.getLong("comments_count"),
                List.of(),
                categoryMode,
                row.getString("status"),
                auto ? row.getString("model_id") : null,
                auto ? row.getString("model_version") : null,
                auto ? instant(row, "classified_at") : null,
                row.getBoolean("published"));
    }

    private static Instant instant(ResultSet row, String field) throws SQLException {
        var value = row.getTimestamp(field);
        return value == null ? null : value.toInstant();
    }

    public record Dashboard(
            Totals totals,
            long users,
            long posts,
            long comments,
            long classified,
            long unclassified,
            Map<String, Long> jobs,
            ActiveModel activeModel,
            List<Day> series,
            List<Topic> topics) {}

    public record Day(LocalDate date, long users, long posts, long comments) {}

    public record Totals(long users, long posts, long comments) {}

    public record ActiveModel(String id, String version, double threshold, Instant activatedAt) {}

    public record Topic(UUID id, String slug, String name, long posts, long comments) {}

    public record Label(UUID id, String slug, String name, Double confidence) {}

    public record Page(List<Post> items, int page, int size, long total) {}

    public record Post(
            UUID id,
            String content,
            String author,
            String username,
            Instant createdAt,
            long likes,
            long comments,
            List<Label> categories,
            String categoryMode,
            String status,
            String modelId,
            String modelVersion,
            Instant classifiedAt,
            boolean published) {
        private Post withTopics(List<Label> labels) {
            return new Post(
                    id,
                    content,
                    author,
                    username,
                    createdAt,
                    likes,
                    comments,
                    labels,
                    categoryMode,
                    status,
                    modelId,
                    modelVersion,
                    classifiedAt,
                    published);
        }
    }

    public record LiveResults(
            Instant fetchedAt,
            ActiveModel activeModel,
            long totalPosts,
            long totalEligible,
            long classifiedTotal,
            long classifiedByActiveModel,
            Map<String, Long> jobs,
            List<Topic> topics,
            long recentPostsTotal,
            List<Post> recentPosts) {}

    public record Detail(Post post, List<Comment> comments, List<String> imageUrls) {}

    public record Comment(
            UUID id,
            UUID parentId,
            String content,
            String author,
            Instant createdAt,
            long likes,
            boolean deleted) {}
}
