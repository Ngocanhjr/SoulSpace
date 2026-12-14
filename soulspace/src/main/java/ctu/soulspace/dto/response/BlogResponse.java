package ctu.soulspace.dto.response;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record BlogResponse(
        UUID id,
        UUID userId,
        String username,
        String userAvatarUrl,
        String content,
        List<String> imageContentUrls,
        long likesCount,
        long commentsCount,
        long sharesCount,
        boolean sharedByMe,
        List<UUID> likedUserIds,
        boolean published,
        Instant createdAt,
        Instant updatedAt,
        String moderationStatus,
        Integer moderationLabel,
        String moderationReason,
        UUID moderationCaseId,
        String appealStatus,
        String reviewNote,
        List<TopicTag> topics,
        String categoryMode) {
    public record TopicTag(String slug, String name) {}
}
