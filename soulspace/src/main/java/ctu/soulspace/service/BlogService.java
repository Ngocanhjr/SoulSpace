package ctu.soulspace.service;

import ctu.soulspace.classification.TopicPrediction;
import ctu.soulspace.classification.TopicUserService;
import ctu.soulspace.moderation.ModerationService;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.constants.MediaConstants;
import ctu.soulspace.dto.response.BlogCreateResponse;
import ctu.soulspace.dto.response.BlogResponse;
import ctu.soulspace.dto.response.BlogUpdateResponse;
import ctu.soulspace.entities.Blog;
import ctu.soulspace.entities.BlogImage;
import ctu.soulspace.entities.User;
import ctu.soulspace.exception.AppException;
import ctu.soulspace.repositories.BlogRepository;
import ctu.soulspace.repositories.EmbeddingJobRepository;
import ctu.soulspace.repositories.UserRepository;
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.domain.Limit;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.multipart.MultipartFile;

@Service
public class BlogService {
    private static final int MAX_CONTENT_LENGTH = 5_000;
    private static final Logger log = LoggerFactory.getLogger(BlogService.class);
    @PersistenceContext private EntityManager em;
    private final BlogRepository blogs;
    private final UserRepository users;
    private final MediaService media;
    private final EmbeddingJobRepository embeddingJobs;
    private final ModerationService moderation;
    private final TopicUserService topicUsers;
    private final TransactionTemplate transactions;

    public BlogService(
            BlogRepository blogs,
            UserRepository users,
            MediaService media,
            EmbeddingJobRepository embeddingJobs,
            ModerationService moderation,
            TopicUserService topicUsers,
            PlatformTransactionManager transactionManager) {
        this.blogs = blogs;
        this.users = users;
        this.media = media;
        this.embeddingJobs = embeddingJobs;
        this.moderation = moderation;
        this.topicUsers = topicUsers;
        transactions = new WriteTransaction(transactionManager);
    }

    public BlogCreateResponse create(
            UUID actor, String content, boolean published, List<MultipartFile> files) {
        return create(actor, content, published, files, null);
    }

    public BlogCreateResponse create(
            UUID actor,
            String content,
            boolean published,
            List<MultipartFile> files,
            TopicUserService.CreateTopics createTopics) {
        String body = normalizeContent(content == null ? "" : content);
        if (body.isEmpty() && files.isEmpty())
            throw invalid("content", "Add text or at least one image");
        if (!users.existsById(actor)) throw new AppException(ErrorCode.AUTH_REQUIRED);
        List<String> failedFiles = new ArrayList<>();
        List<MediaService.UploadedImage> uploaded = media.upload(actor, files, failedFiles);
        if (body.isEmpty() && uploaded.isEmpty())
            throw new AppException(ErrorCode.MEDIA_PROVIDER_ERROR);
        // Uploads finish first; only the database writes share this short transaction.
        BlogCreateResponse response;
        try {
            response =
                    transactions.execute(
                            status -> {
                                if (em.createNativeQuery(
                                                "SELECT id FROM users WHERE id = :actor FOR KEY SHARE")
                                        .setParameter("actor", actor)
                                        .getResultList()
                                        .isEmpty()) {
                                    throw new AppException(ErrorCode.AUTH_REQUIRED);
                                }
                                Blog blog = new Blog();
                                blog.setAuthorId(actor);
                                blog.setContent(body);
                                blog.setPublished(published);
                                blogs.saveAndFlush(blog);
                                List<String> urls = media.attach(actor, blog.getId(), uploaded);
                                em.flush();
                                embeddingJobs.enqueue(blog.getId());
                                return new BlogCreateResponse(
                                        blog.getId(), urls, List.copyOf(failedFiles));
                            });
        } catch (RuntimeException exception) {
            media.discard(uploaded);
            throw exception;
        }
        if (createTopics != null) {
            try {
                topicUsers.applyOnCreate(response.blogId(), actor, createTopics);
            } catch (RuntimeException topicError) {
                log.warn(
                        "event=blog_create_topics_failed blog_id={} reason={}",
                        response.blogId(),
                        topicError.getMessage());
            }
        }
        ModerationService.Outcome outcome =
                moderation.evaluateBlog(response.blogId(), actor, body);
        log.info(
                "event=blog_created blog_id={} author_id={} published={} image_count={} moderation={}",
                response.blogId(),
                actor,
                published,
                response.successUrls().size(),
                outcome.status());
        return new BlogCreateResponse(
                response.blogId(),
                response.successUrls(),
                response.failedFiles(),
                outcome.status(),
                outcome.caseId(),
                outcome.reason());
    }

    public BlogUpdateResponse update(
            UUID actor,
            UUID id,
            String content,
            Boolean published,
            List<String> removeUrls,
            List<MultipartFile> files) {
        if (content == null && published == null && removeUrls.isEmpty() && files.isEmpty())
            throw invalid("blog", "Provide a change");
        Blog precheck = ownedBlog(actor, id, false);
        if ("HIDDEN".equals(precheck.getModerationStatus())) {
            throw new AppException(ErrorCode.CONTENT_HIDDEN_LOCKED);
        }
        String body = content == null ? null : normalizeContent(content);
        List<BlogImage> before = images(id);
        Set<String> requested = Set.copyOf(removeUrls);
        validateRemoval(before, requested, files.size());
        List<String> failures = new ArrayList<>();
        List<MediaService.UploadedImage> uploaded = media.upload(actor, files, failures);
        try {
            BlogUpdateResponse result =
                    transactions.execute(
                            status -> {
                                lockActor(actor);
                                Blog blog = ownedBlog(actor, id, true);
                                if ("HIDDEN".equals(blog.getModerationStatus())) {
                                    throw new AppException(ErrorCode.CONTENT_HIDDEN_LOCKED);
                                }
                                List<BlogImage> current = images(id);
                                validateRemoval(current, requested, uploaded.size());
                                List<BlogImage> removed =
                                        current.stream()
                                                .filter(
                                                        image ->
                                                                requested.contains(
                                                                        mediaUrl(
                                                                                image
                                                                                        .getAssetId())))
                                                .toList();
                                List<BlogImage> remaining =
                                        current.stream()
                                                .filter(
                                                        image ->
                                                                !requested.contains(
                                                                        mediaUrl(
                                                                                image
                                                                                        .getAssetId())))
                                                .toList();
                                String nextContent = body == null ? blog.getContent() : body;
                                if (nextContent.isBlank()
                                        && remaining.isEmpty()
                                        && uploaded.isEmpty())
                                    throw invalid("content", "Keep text or at least one image");
                                List<UUID> assets =
                                        new ArrayList<>(
                                                current.stream()
                                                        .map(BlogImage::getAssetId)
                                                        .toList());
                                assets.addAll(
                                        uploaded.stream()
                                                .map(MediaService.UploadedImage::id)
                                                .toList());
                                media.lockAssets(actor, assets);
                                em.createNativeQuery("SET CONSTRAINTS blog_image_position DEFERRED")
                                        .executeUpdate();
                                for (BlogImage image : removed) em.remove(image);
                                for (int position = 0; position < remaining.size(); position++)
                                    remaining.get(position).setPosition((short) position);
                                boolean changed =
                                        !nextContent.equals(blog.getContent())
                                                || (published != null
                                                        && published != blog.isPublished())
                                                || !removed.isEmpty()
                                                || !uploaded.isEmpty();
                                blog.setContent(nextContent);
                                if (published != null) blog.setPublished(published);
                                em.flush();
                                List<String> urls =
                                        new ArrayList<>(
                                                remaining.stream()
                                                        .map(image -> mediaUrl(image.getAssetId()))
                                                        .toList());
                                urls.addAll(media.attach(actor, id, uploaded, remaining.size()));
                                em.flush();
                                for (BlogImage image : removed) media.enqueue(image.getAssetId());
                                em.flush();
                                if (changed)
                                    em.createNativeQuery(
                                                    "UPDATE blogs SET updated_at = clock_timestamp() WHERE id = :id")
                                            .setParameter("id", id)
                                            .executeUpdate();
                                em.refresh(blog);
                                return new BlogUpdateResponse(
                                        id,
                                        blog.getContent(),
                                        urls,
                                        List.of(),
                                        List.copyOf(failures),
                                        blog.isPublished(),
                                        blog.getUpdatedAt());
                            });
            ModerationService.Outcome outcome =
                    body != null
                            ? moderation.evaluateBlog(id, actor, result.content())
                            : ModerationService.Outcome.visible();
            log.info(
                    "event=blog_updated blog_id={} actor_id={} moderation={}",
                    id,
                    actor,
                    outcome.status());
            return new BlogUpdateResponse(
                    result.blogId(),
                    result.content(),
                    result.successUrls(),
                    result.failedDeleteFiles(),
                    result.failedUploadFiles(),
                    result.published(),
                    result.updatedAt(),
                    outcome.status(),
                    outcome.caseId(),
                    outcome.reason());
        } catch (RuntimeException failure) {
            media.discard(uploaded);
            throw failure;
        }
    }

    public void delete(UUID actor, UUID id) {
        transactions.executeWithoutResult(
                status -> {
                    lockActor(actor);
                    Blog blog = ownedBlog(actor, id, true);
                    List<UUID> assets = images(id).stream().map(BlogImage::getAssetId).toList();
                    media.lockAssets(actor, assets);
                    em.remove(blog);
                    em.flush();
                    for (UUID asset : assets) media.enqueue(asset);
                    em.flush();
                });
        log.info("event=blog_deleted blog_id={} actor_id={}", id, actor);
    }

    private void lockActor(UUID actor) {
        if (actor == null
                || em.createNativeQuery("SELECT id FROM users WHERE id = :actor FOR KEY SHARE")
                        .setParameter("actor", actor)
                        .getResultList()
                        .isEmpty()) throw new AppException(ErrorCode.AUTH_REQUIRED);
    }

    private Blog ownedBlog(UUID actor, UUID id, boolean lock) {
        Blog blog =
                lock
                        ? em.find(Blog.class, id, LockModeType.PESSIMISTIC_WRITE)
                        : em.find(Blog.class, id);
        BlogAccess.requireReadable(blog, actor);
        if (!blog.getAuthorId().equals(actor)) throw new AppException(ErrorCode.FORBIDDEN);
        return blog;
    }

    private List<BlogImage> images(UUID id) {
        return em.createQuery(
                        "select i from BlogImage i where i.blogId = :id order by i.position",
                        BlogImage.class)
                .setParameter("id", id)
                .getResultList();
    }

    private void validateRemoval(List<BlogImage> images, Set<String> requested, int additions) {
        if (!images.stream()
                .map(image -> mediaUrl(image.getAssetId()))
                .collect(Collectors.toSet())
                .containsAll(requested)) {
            throw new AppException(ErrorCode.INVALID_MEDIA_REFERENCE);
        }
        ImageValidator.validateCount(images.size() - requested.size() + additions);
    }

    private String mediaUrl(UUID id) {
        return "/api/v1/media/" + id;
    }

    @Transactional(readOnly = true)
    public List<BlogResponse> feed(UUID viewer, String topic) {
        return responses(topic == null ? blogs.findByPublishedTrueOrderByCreatedAtDescIdDesc()
                : blogs.findTopicFeed(topicSlug(topic), null, null, Limit.unlimited()), viewer);
    }

    @Transactional(readOnly = true)
    public List<BlogResponse> feedByTopic(UUID viewer, String slugOrLabel, int pageSize) {
        if (pageSize < 1 || pageSize > 50) throw invalid("limit", "Use 1 to 50");
        if (slugOrLabel == null || slugOrLabel.isBlank()) throw invalid("topic", "Unknown topic");
        String label = slugOrLabel.strip().toLowerCase().replace('-', '_');
        return responses(
                blogs.findTopicFeed(topicSlug(label), null, null, Limit.of(pageSize)), viewer);
    }

    private String topicSlug(String topic) {
        if (!TopicPrediction.LABELS.contains(topic))
            throw invalid("topic", "Unknown topic");
        return topic.replace('_', '-');
    }

    @Transactional(readOnly = true)
    public FeedPage feedPage(UUID viewer, int pageSize, String cursor, String topic) {
        if (pageSize < 1 || pageSize > 50) throw invalid("limit", "Use 1 to 50");
        Limit limit = Limit.of(pageSize + 1);
        FeedCursor before = cursor == null ? null : FeedCursor.decode(cursor);
        List<Blog> rows;
        if (topic != null) {
            rows = blogs.findTopicFeed(topicSlug(topic), before == null ? null : before.createdAt(),
                    before == null ? null : before.id(), limit);
        } else {
            rows = before == null ? blogs.findByPublishedTrueOrderByCreatedAtDescIdDesc(limit)
                    : blogs.findFeedBefore(before.createdAt(), before.id(), limit);
        }
        List<Blog> page = rows.subList(0, Math.min(pageSize, rows.size()));
        String nextCursor = null;
        if (rows.size() > pageSize) {
            Blog last = page.getLast();
            nextCursor = new FeedCursor(last.getCreatedAt(), last.getId()).encode();
        }
        return new FeedPage(responses(page, viewer), nextCursor);
    }

    @Transactional(readOnly = true)
    public List<BlogResponse> byAuthor(UUID author, UUID viewer, boolean includePrivate) {
        requireAuthor(author, viewer, includePrivate);
        return responses(
                includePrivate
                        ? blogs.findByAuthorIdOrderByCreatedAtDescIdDesc(author)
                        : blogs.findByAuthorIdAndPublishedTrueOrderByCreatedAtDescIdDesc(author),
                viewer);
    }

    @Transactional(readOnly = true)
    public List<BlogResponse> own(UUID author, UUID viewer, String requestedKeyword, String requestedPublished) {
        requireAuthor(author, viewer, true);
        String keyword = requestedKeyword.strip();
        if (keyword.codePointCount(0, keyword.length()) > 200) {
            throw invalid("q", "Use at most 200 characters");
        }
        if (requestedPublished != null && !Set.of("true", "false").contains(requestedPublished)) {
            throw invalid("published", "Use true or false");
        }
        if (keyword.isEmpty() && requestedPublished == null) {
            return responses(blogs.findByAuthorIdOrderByCreatedAtDescIdDesc(author), viewer);
        }
        Boolean published = requestedPublished == null ? null : Boolean.valueOf(requestedPublished);
        return responses(blogs.findOwnMatching(author, keyword, published), viewer);
    }

    private void requireAuthor(UUID author, UUID viewer, boolean includePrivate) {
        if (includePrivate && !author.equals(viewer)) throw new AppException(ErrorCode.FORBIDDEN);
        if (!users.existsById(author)) throw new AppException(ErrorCode.USER_NOT_FOUND);
    }

    @Transactional(readOnly = true)
    public BlogResponse find(UUID id, UUID viewer) {
        Blog blog = blogs.findById(id).orElse(null);
        BlogAccess.requireReadable(blog, viewer);
        return responses(List.of(blog), viewer).getFirst();
    }

    List<BlogResponse> responses(List<Blog> rows, UUID viewer) {
        if (rows.isEmpty()) return List.of();
        List<UUID> ids = rows.stream().map(Blog::getId).toList();
        Map<UUID, User> authors =
                users.findAllById(rows.stream().map(Blog::getAuthorId).distinct().toList()).stream()
                        .collect(Collectors.toMap(User::getId, Function.identity()));
        Map<UUID, List<String>> images = new HashMap<>();
        em.createQuery(
                        "select i from BlogImage i where i.blogId in :ids order by i.position",
                        BlogImage.class)
                .setParameter("ids", ids)
                .getResultList()
                .forEach(
                        image ->
                                images.computeIfAbsent(
                                                image.getBlogId(), ignored -> new ArrayList<>())
                                        .add("/api/v1/media/" + image.getAssetId()));
        Set<UUID> liked =
                viewer == null
                        ? Set.of()
                        : Set.copyOf(
                                em.createQuery(
                                                "select l.id.blogId from BlogLike l where l.id.userId = :viewer and l.id.blogId in :ids",
                                                UUID.class)
                                        .setParameter("viewer", viewer)
                                        .setParameter("ids", ids)
                                        .getResultList());
        Set<UUID> shared =
                viewer == null
                        ? Set.of()
                        : Set.copyOf(
                                em.createQuery(
                                                "select s.id.blogId from BlogShare s where s.id.userId = :viewer and s.id.blogId in :ids",
                                                UUID.class)
                                        .setParameter("viewer", viewer)
                                        .setParameter("ids", ids)
                                        .getResultList());
        List<UUID> authorHiddenIds =
                viewer == null
                        ? List.of()
                        : rows.stream()
                                .filter(
                                        b ->
                                                viewer.equals(b.getAuthorId())
                                                        && "HIDDEN".equals(b.getModerationStatus()))
                                .map(Blog::getId)
                                .toList();
        Map<UUID, ModerationService.CaseBrief> cases =
                moderation.latestCasesForBlogs(authorHiddenIds);
        Map<UUID, List<BlogResponse.TopicTag>> topicsByBlog = new HashMap<>();
        @SuppressWarnings("unchecked")
        List<Object[]> topicRows =
                em.createNativeQuery(
                                """
                                SELECT bc.blog_id, c.slug, c.name
                                FROM blog_categories bc
                                JOIN blogs b ON b.id = bc.blog_id AND b.category_mode = bc.category_source
                                JOIN categories c ON c.id = bc.category_id
                                WHERE b.id IN (:ids)
                                ORDER BY c.name, c.slug
                                """)
                        .setParameter("ids", ids)
                        .getResultList();
        for (Object[] row : topicRows) {
            UUID blogId = (UUID) row[0];
            String slug = (String) row[1];
            String name = (String) row[2];
            topicsByBlog
                    .computeIfAbsent(blogId, ignored -> new ArrayList<>())
                    .add(new BlogResponse.TopicTag(slug, name));
        }
        return rows.stream()
                .filter(blog -> authors.containsKey(blog.getAuthorId()))
                .map(
                        blog -> {
                            User author = authors.get(blog.getAuthorId());
                            String avatar =
                                    author.getAvatarMediaId() == null
                                            ? MediaConstants.DEFAULT_AVATAR_URL
                                            : "/api/v1/media/" + author.getAvatarMediaId();
                            boolean isOwner = viewer != null && viewer.equals(blog.getAuthorId());
                            boolean isHidden = "HIDDEN".equals(blog.getModerationStatus());
                            ModerationService.CaseBrief c =
                                    isOwner && isHidden ? cases.get(blog.getId()) : null;
                            return new BlogResponse(
                                    blog.getId(),
                                    author.getId(),
                                    author.getUsername(),
                                    avatar,
                                    blog.getContent(),
                                    images.getOrDefault(blog.getId(), List.of()),
                                    count(blog.getLikesCount()),
                                    count(blog.getCommentsCount()),
                                    count(blog.getSharesCount()),
                                    shared.contains(blog.getId()),
                                    liked.contains(blog.getId()) ? List.of(viewer) : List.of(),
                                    blog.isPublished(),
                                    blog.getCreatedAt(),
                                    blog.getUpdatedAt(),
                                    blog.getModerationStatus(),
                                    isOwner && blog.getModerationLabel() != null
                                            ? blog.getModerationLabel().intValue()
                                            : null,
                                    isOwner && isHidden ? blog.getModerationReason() : null,
                                    c == null ? null : c.caseId(),
                                    c == null ? null : c.status(),
                                    c == null ? null : c.reviewNote(),
                                    topicsByBlog.getOrDefault(blog.getId(), List.of()),
                                    blog.getCategoryMode());
                        })
                .toList();
    }

    private String normalizeContent(String content) {
        String body = content.strip();
        if (body.codePointCount(0, body.length()) > MAX_CONTENT_LENGTH || body.indexOf('\0') >= 0) {
            throw invalid("content", "Use at most 5000 characters without NUL");
        }
        return body;
    }

    private long count(Long value) {
        return value == null ? 0 : value;
    }

    private AppException invalid(String field, String message) {
        return new AppException(ErrorCode.VALIDATION_FAILED, Map.of(field, message));
    }

    public record FeedPage(List<BlogResponse> items, String nextCursor) {}

    private record FeedCursor(Instant createdAt, UUID id) {
        String encode() {
            return Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString((createdAt + "|" + id).getBytes(StandardCharsets.UTF_8));
        }

        static FeedCursor decode(String value) {
            try {
                if (value.length() > 100) throw new IllegalArgumentException();
                String decoded =
                        new String(Base64.getUrlDecoder().decode(value), StandardCharsets.UTF_8);
                String[] parts = decoded.split("\\|", -1);
                if (parts.length != 2 || parts[0].indexOf('-') != 4)
                    throw new IllegalArgumentException();
                FeedCursor cursor = new FeedCursor(Instant.parse(parts[0]), UUID.fromString(parts[1]));
                if (!cursor.encode().equals(value)) throw new IllegalArgumentException();
                return cursor;
            } catch (IllegalArgumentException | DateTimeParseException invalid) {
                throw new AppException(
                        ErrorCode.VALIDATION_FAILED, Map.of("cursor", "Invalid cursor"));
            }
        }
    }
}
