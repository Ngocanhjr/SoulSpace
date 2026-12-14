package ctu.soulspace.classification;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.dto.response.BlogResponse;
import ctu.soulspace.exception.AppException;
import ctu.soulspace.service.BlogService;
import java.util.List;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TopicUserController {
    private final TopicUserService topics;
    private final BlogService blogs;

    public TopicUserController(TopicUserService topics, BlogService blogs) {
        this.topics = topics;
        this.blogs = blogs;
    }

    public record SuggestRequest(String text) {}

    public record FeedbackRequest(boolean accurate, List<String> suggestedSlugs, Boolean applyToPost) {}

    @GetMapping("/api/v1/topics")
    public ResponseEntity<List<TopicUserService.PublicTopic>> listTopics() {
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(topics.listTopics());
    }

    @GetMapping("/api/v1/topics/{slug}/posts")
    public ResponseEntity<List<BlogResponse>> postsByTopic(
            @PathVariable String slug,
            @RequestParam(defaultValue = "30") int limit,
            Authentication authentication) {
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(blogs.feedByTopic(viewer(authentication), slug, limit));
    }

    @PostMapping("/api/v1/topics/suggest")
    public ResponseEntity<TopicUserService.Suggestion> suggest(
            @RequestBody SuggestRequest request, Authentication authentication) {
        requireActor(authentication);
        if (request == null || request.text() == null) {
            throw new AppException(ErrorCode.VALIDATION_FAILED);
        }
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(topics.suggest(request.text()));
    }

    @PostMapping("/api/v1/blogs/{id}/topic-feedback")
    public ResponseEntity<TopicUserService.FeedbackReceipt> submitFeedback(
            @PathVariable UUID id,
            @RequestBody FeedbackRequest request,
            Authentication authentication) {
        UUID actor = requireActor(authentication);
        if (request == null) throw new AppException(ErrorCode.VALIDATION_FAILED);
        return ResponseEntity.ok()
                .header("Cache-Control", "no-store")
                .body(
                        topics.submitReaderFeedback(
                                id,
                                actor,
                                request.accurate(),
                                request.suggestedSlugs(),
                                Boolean.TRUE.equals(request.applyToPost())));
    }

    private UUID requireActor(Authentication authentication) {
        UUID actor = viewer(authentication);
        if (actor == null) throw new AppException(ErrorCode.AUTH_REQUIRED);
        return actor;
    }

    private UUID viewer(Authentication authentication) {
        return authentication == null
                        || !authentication.isAuthenticated()
                        || authentication instanceof AnonymousAuthenticationToken
                ? null
                : UUID.fromString(authentication.getName());
    }
}
