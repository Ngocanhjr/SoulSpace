-- Per-model topic prediction cache so switching between models (e.g. A -> B -> A)
-- restores previously computed AUTO labels immediately when content, model version,
-- and threshold are unchanged, and only runs ML inference on new or edited posts.
CREATE TABLE public.topic_prediction_cache (
    blog_id       UUID             NOT NULL REFERENCES public.blogs(id) ON DELETE CASCADE,
    model_id      TEXT             NOT NULL CHECK (length(btrim(model_id)) > 0),
    model_version TEXT             NOT NULL CHECK (length(btrim(model_version)) > 0),
    content_hash  BYTEA            NOT NULL CHECK (octet_length(content_hash) = 32),
    threshold     DOUBLE PRECISION NOT NULL CHECK (threshold >= 0 AND threshold <= 1),
    labels        JSONB            NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(labels) = 'array'),
    classified_at TIMESTAMPTZ      NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (blog_id, model_id, model_version)
);

CREATE INDEX idx_topic_prediction_cache_lookup
    ON public.topic_prediction_cache (model_id, model_version, threshold, blog_id);

REVOKE ALL ON public.topic_prediction_cache FROM PUBLIC, soulspace_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.topic_prediction_cache TO soulspace_runtime;

-- Backfill cache from posts already completed under the currently active model configuration.
INSERT INTO public.topic_prediction_cache (
    blog_id, model_id, model_version, content_hash, threshold, labels, classified_at
)
SELECT
    b.id,
    j.model_id,
    j.model_version,
    j.content_hash,
    cfg.threshold,
    coalesce(
        (SELECT jsonb_agg(
                    jsonb_build_object('slug', cat.slug, 'confidence', bc.confidence)
                    ORDER BY cat.slug
                )
         FROM public.blog_categories bc
         JOIN public.categories cat ON cat.id = bc.category_id
         WHERE bc.blog_id = b.id AND bc.category_source = 'AUTO'),
        '[]'::jsonb
    ),
    j.classified_at
FROM public.topic_classification_jobs j
JOIN public.blogs b ON b.id = j.blog_id
JOIN public.topic_model_config cfg
  ON cfg.singleton
 AND cfg.model_id = j.model_id
 AND cfg.model_version = j.model_version
WHERE b.category_mode = 'AUTO'
  AND j.status = 'COMPLETED'
  AND j.content_hash = sha256(convert_to(b.content, 'UTF8'))
ON CONFLICT (blog_id, model_id, model_version) DO NOTHING;
