package ctu.soulspace.service;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.entities.Blog;
import ctu.soulspace.exception.AppException;
import java.util.UUID;

final class BlogAccess {
    private BlogAccess() {}

    static Blog requireReadable(Blog blog, UUID viewer) {
        if (blog == null
                || ((!blog.isPublished() || "HIDDEN".equals(blog.getModerationStatus()))
                        && !blog.getAuthorId().equals(viewer))) {
            throw new AppException(ErrorCode.BLOG_NOT_FOUND);
        }
        return blog;
    }
}
