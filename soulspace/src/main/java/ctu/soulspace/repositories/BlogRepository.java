package ctu.soulspace.repositories;

import ctu.soulspace.entities.Blog;
import java.util.List;
import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface BlogRepository extends JpaRepository<Blog, UUID> {
    List<Blog> findByPublishedTrueOrderByCreatedAtDescIdDesc();

    List<Blog> findByAuthorIdOrderByCreatedAtDescIdDesc(UUID authorId);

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
