ALTER TABLE public.blogs
    ADD COLUMN moderation_status VARCHAR(16) NOT NULL DEFAULT 'VISIBLE'
        CHECK (moderation_status IN ('VISIBLE', 'HIDDEN', 'PENDING')),
    ADD COLUMN moderation_label SMALLINT CHECK (moderation_label IN (0, 1, 2)),
    ADD COLUMN moderation_confidence DOUBLE PRECISION
        CHECK (moderation_confidence >= 0 AND moderation_confidence <= 1),
    ADD COLUMN moderation_reason TEXT,
    ADD COLUMN moderated_at TIMESTAMPTZ;

ALTER TABLE public.comments
    ADD COLUMN moderation_status VARCHAR(16) NOT NULL DEFAULT 'VISIBLE'
        CHECK (moderation_status IN ('VISIBLE', 'HIDDEN', 'PENDING')),
    ADD COLUMN moderation_label SMALLINT CHECK (moderation_label IN (0, 1, 2)),
    ADD COLUMN moderation_confidence DOUBLE PRECISION
        CHECK (moderation_confidence >= 0 AND moderation_confidence <= 1),
    ADD COLUMN moderation_reason TEXT,
    ADD COLUMN moderated_at TIMESTAMPTZ;

CREATE OR REPLACE VIEW public.v_public_blog_feed WITH (security_invoker = true) AS
SELECT b.id AS blog_id,
       b.author_id,
       u.username,
       u.fullname,
       u.avatar_media_id,
       b.content,
       b.likes_count,
       b.comments_count,
       b.shares_count,
       b.created_at,
       b.updated_at
FROM public.blogs b
         JOIN public.users u ON u.id = b.author_id
WHERE b.published = true
  AND b.moderation_status <> 'HIDDEN';

REVOKE ALL ON TABLE public.v_public_blog_feed FROM PUBLIC, soulspace_runtime;
GRANT SELECT ON TABLE public.v_public_blog_feed TO soulspace_runtime;

CREATE TABLE public.moderation_cases (
    id UUID PRIMARY KEY DEFAULT uuid_v7(),
    target_type VARCHAR(10) NOT NULL CHECK (target_type IN ('BLOG', 'COMMENT')),
    blog_id UUID NOT NULL REFERENCES public.blogs(id) ON DELETE CASCADE,
    comment_id UUID,
    author_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    content_snapshot TEXT NOT NULL,
    predicted_label SMALLINT NOT NULL CHECK (predicted_label IN (1, 2)),
    confidence DOUBLE PRECISION NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    model_id TEXT,
    model_version TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'AUTO_HIDDEN'
        CHECK (status IN ('AUTO_HIDDEN', 'APPEALED', 'APPROVED_VISIBLE', 'CONFIRMED_HIDDEN')),
    appeal_reason TEXT,
    appealed_at TIMESTAMPTZ,
    reviewer_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    review_note TEXT,
    final_label SMALLINT CHECK (final_label IN (0, 1, 2)),
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (comment_id, blog_id) REFERENCES public.comments(id, blog_id) ON DELETE CASCADE,
    CONSTRAINT moderation_case_target CHECK (
        (target_type = 'BLOG' AND comment_id IS NULL)
        OR (target_type = 'COMMENT' AND comment_id IS NOT NULL)
    )
);

CREATE TABLE public.moderation_notifications (
    id UUID PRIMARY KEY DEFAULT uuid_v7(),
    recipient_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    case_id UUID REFERENCES public.moderation_cases(id) ON DELETE CASCADE,
    blog_id UUID NOT NULL REFERENCES public.blogs(id) ON DELETE CASCADE,
    comment_id UUID,
    type VARCHAR(24) NOT NULL CHECK (type IN (
        'CONTENT_HIDDEN', 'APPEAL_APPROVED', 'APPEAL_REJECTED'
    )),
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    read_at TIMESTAMPTZ,
    FOREIGN KEY (comment_id, blog_id) REFERENCES public.comments(id, blog_id) ON DELETE CASCADE
);

CREATE INDEX idx_blogs_moderation_pending
    ON public.blogs (created_at) WHERE moderation_status = 'PENDING';
CREATE INDEX idx_comments_moderation_pending
    ON public.comments (created_at) WHERE moderation_status = 'PENDING' AND deleted_at IS NULL;
CREATE INDEX idx_moderation_cases_status
    ON public.moderation_cases (status, created_at DESC);
CREATE INDEX idx_moderation_cases_target
    ON public.moderation_cases (target_type, blog_id, comment_id, created_at DESC);
CREATE INDEX idx_moderation_notifications_recipient
    ON public.moderation_notifications (recipient_id, created_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.moderation_cases TO soulspace_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.moderation_notifications TO soulspace_runtime;
