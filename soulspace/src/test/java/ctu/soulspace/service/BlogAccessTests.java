package ctu.soulspace.service;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import ctu.soulspace.constants.ErrorCode;
import ctu.soulspace.entities.Blog;
import ctu.soulspace.exception.AppException;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class BlogAccessTests {
    @Test
    void privatePostsAreVisibleOnlyToTheirAuthor() {
        UUID owner = UUID.randomUUID();
        Blog blog = new Blog();
        blog.setAuthorId(owner);
        blog.setPublished(false);
        assertSame(blog, BlogAccess.requireReadable(blog, owner));
        assertHidden(blog, null);
        assertHidden(blog, UUID.randomUUID());
        assertHidden(null, owner);
        blog.setPublished(true);
        assertSame(blog, BlogAccess.requireReadable(blog, null));
    }

    private void assertHidden(Blog blog, UUID viewer) {
        AppException error = assertThrows(AppException.class, () -> BlogAccess.requireReadable(blog, viewer));
        assertEquals(ErrorCode.BLOG_NOT_FOUND, error.getErrorCode());
    }
}
