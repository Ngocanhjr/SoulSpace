package ctu.soulspace.repositories;

import ctu.soulspace.entities.Blog;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.data.domain.Limit;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface BlogRepository extends JpaRepository<Blog, UUID> {
    @Query("""
            select b from Blog b
            where b.published = true and b.moderationStatus <> 'HIDDEN'
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findByPublishedTrueOrderByCreatedAtDescIdDesc();

    @Query("""
            select b from Blog b
            where b.published = true and b.moderationStatus <> 'HIDDEN'
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findByPublishedTrueOrderByCreatedAtDescIdDesc(Limit limit);

    @Query("""
            select b from Blog b
            where b.published = true and b.moderationStatus <> 'HIDDEN'
              and (b.createdAt < :createdAt or (b.createdAt = :createdAt and b.id < :id))
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findFeedBefore(Instant createdAt, UUID id, Limit limit);

    @Query("""
            select b from Blog b
            where b.published = true and b.moderationStatus <> 'HIDDEN'
              and exists (select 1 from BlogCategory bc, Category c
                  where bc.id.blogId = b.id and bc.id.categoryId = c.id
                    and bc.id.categorySource = b.categoryMode and c.slug = :slug)
              and (cast(:createdAt as timestamp) is null or b.createdAt < :createdAt
                   or (b.createdAt = :createdAt and b.id < :id))
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findTopicFeed(String slug, Instant createdAt, UUID id, Limit limit);

    List<Blog> findByAuthorIdOrderByCreatedAtDescIdDesc(UUID authorId);

    @Query("""
            select b from Blog b
            where b.authorId = :authorId and b.published = true and b.moderationStatus <> 'HIDDEN'
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findByAuthorIdAndPublishedTrueOrderByCreatedAtDescIdDesc(UUID authorId);

    @Query("""
            select b from Blog b
            where b.authorId = :author
              and b.published = coalesce(:published, b.published)
              and (:keyword = '' or locate(lower(:keyword), lower(b.content)) > 0)
            order by b.createdAt desc, b.id desc
            """)
    List<Blog> findOwnMatching(UUID author, String keyword, Boolean published);
}
