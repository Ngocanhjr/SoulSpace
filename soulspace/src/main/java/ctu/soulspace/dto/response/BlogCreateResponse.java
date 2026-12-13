package ctu.soulspace.dto.response;

import java.util.List;
import java.util.UUID;

public record BlogCreateResponse(
        UUID blogId,
        List<String> successUrls,
        List<String> failedFiles,
        String moderationStatus,
        UUID moderationCaseId,
        String moderationReason) {
    public BlogCreateResponse(UUID blogId, List<String> successUrls, List<String> failedFiles) {
        this(blogId, successUrls, failedFiles, "VISIBLE", null, null);
    }
}
