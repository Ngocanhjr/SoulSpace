-- Store human-in-the-loop topic classification feedback from authors and readers.
CREATE TABLE public.topic_classification_feedback (
    id BIGSERIAL PRIMARY KEY,
    blog_id UUID NOT NULL REFERENCES public.blogs(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source TEXT NOT NULL CHECK (source IN ('AUTHOR_COMPOSE', 'READER_REVIEW')),
    model_id TEXT,
    model_version TEXT,
    predicted_slugs TEXT[] NOT NULL DEFAULT '{}',
    final_slugs TEXT[] NOT NULL DEFAULT '{}',
    accurate BOOLEAN NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (blog_id, user_id, source)
);

CREATE INDEX topic_feedback_model_idx
    ON public.topic_classification_feedback(model_id, created_at DESC);
CREATE INDEX topic_feedback_created_idx
    ON public.topic_classification_feedback(created_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.topic_classification_feedback TO soulspace_runtime;
GRANT USAGE, SELECT ON SEQUENCE public.topic_classification_feedback_id_seq TO soulspace_runtime;
