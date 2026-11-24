-- Browser-to-PostgreSQL evidence. Run this same SELECT before and after clicking Like.
-- In IntelliJ, use the soulspace database that the running backend connects to.
-- Current fixture: rhnane's public post and ngocanh as the liking account.
WITH input (blog_id, actor_username) AS (VALUES ('01a1df73-e46b-7471-8318-12c6cfdfb79d'::uuid, 'ngocanh'))
SELECT b.id                         AS blog_id,
       author.username              AS author,
       actor.username               AS actor,
       (SELECT count(*)
        FROM public.blog_likes AS l
        WHERE l.blog_id = b.id
          AND l.user_id = actor.id) AS actor_like_rows,
       b.likes_count,
       (SELECT count(*)
        FROM public.notifications AS n
        WHERE n.blog_id = b.id
          AND n.actor_id = actor.id
          AND n.recipient_id = author.id
          AND n.type = 'BLOG_LIKE') AS blog_like_notifications
FROM input
         JOIN public.blogs AS b ON b.id = input.blog_id
         JOIN public.users AS author ON author.id = b.author_id
         JOIN public.users AS actor ON actor.username = input.actor_username
WHERE b.published
  AND actor.id <> author.id;
