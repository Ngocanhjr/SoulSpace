-- Slugs are the stable link to model labels. Preserve existing category IDs and names.
INSERT INTO public.categories (id, name, slug)
SELECT gen_random_uuid(), name, slug FROM (VALUES
    ('Học tập','hoc-tap'), ('Công việc','cong-viec'), ('Tình cảm','tinh-cam'),
    ('Gia đình','gia-dinh'), ('Sức khỏe','suc-khoe'), ('Cuộc sống','cuoc-song'),
    ('Tài chính','tai-chinh'), ('Công nghệ','cong-nghe'), ('Giải trí','giai-tri'),
    ('Thể thao','the-thao'), ('Du lịch','du-lich'), ('Ẩm thực','am-thuc'),
    ('Làm đẹp','lam-dep'), ('Mua sắm','mua-sam'), ('Xã hội','xa-hoi')
) AS topics(name, slug)
ON CONFLICT (slug) DO NOTHING;

CREATE TABLE public.topic_model_config (
    singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    model_id TEXT CHECK (model_id IN ('bilstm','phobert_large','visobert','xlm_roberta')),
    model_version TEXT CHECK (length(btrim(model_version)) > 0),
    threshold DOUBLE PRECISION CHECK (threshold BETWEEN 0 AND 1),
    activated_at TIMESTAMPTZ,
    CHECK (num_nonnulls(model_id, model_version, threshold, activated_at) IN (0, 4))
);
INSERT INTO public.topic_model_config DEFAULT VALUES;

-- One job per blog. The last successful model/time continue to describe visible AUTO
-- labels during a bulk rerun. A text edit invalidates those labels and that provenance.
CREATE TABLE public.topic_classification_jobs (
    blog_id UUID PRIMARY KEY REFERENCES public.blogs(id) ON DELETE CASCADE,
    generation BIGINT NOT NULL DEFAULT 1 CHECK (generation > 0),
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING','PROCESSING','COMPLETED','FAILED','SKIPPED')),
    content_hash BYTEA NOT NULL CHECK (octet_length(content_hash) = 32),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    failures INTEGER NOT NULL DEFAULT 0 CHECK (failures BETWEEN 0 AND 5),
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    last_error TEXT,
    model_id TEXT,
    model_version TEXT,
    classified_at TIMESTAMPTZ,
    CHECK ((status = 'PROCESSING') = (lease_until IS NOT NULL)),
    CHECK (num_nonnulls(model_id, model_version, classified_at) IN (0, 3)),
    CHECK (status <> 'COMPLETED' OR classified_at IS NOT NULL)
);
CREATE INDEX topic_jobs_due ON public.topic_classification_jobs(available_at, blog_id)
    WHERE status = 'PENDING';
CREATE INDEX topic_jobs_expired ON public.topic_classification_jobs(lease_until, blog_id)
    WHERE status = 'PROCESSING';
CREATE INDEX blog_categories_topic ON public.blog_categories(category_id, category_source, blog_id);

CREATE FUNCTION public.enqueue_blog_topics() RETURNS trigger
LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
DECLARE
    text_changed BOOLEAN := TG_OP = 'INSERT' OR NEW.content IS DISTINCT FROM OLD.content;
BEGIN
    IF NOT text_changed AND NEW.category_mode = OLD.category_mode THEN RETURN NULL; END IF;
    IF TG_OP = 'UPDATE' AND text_changed THEN
        DELETE FROM blog_categories WHERE blog_id = NEW.id AND category_source = 'AUTO';
    END IF;
    INSERT INTO topic_classification_jobs AS j(blog_id, content_hash, status)
    VALUES (NEW.id, sha256(convert_to(NEW.content, 'UTF8')),
            CASE WHEN NEW.category_mode = 'MANUAL' OR NEW.content !~ '[^[:space:]]'
                 THEN 'SKIPPED' ELSE 'PENDING' END)
    ON CONFLICT (blog_id) DO UPDATE SET
        content_hash = excluded.content_hash, status = excluded.status, generation = j.generation + 1,
        available_at = now(), lease_until = NULL, attempts = 0, failures = 0, last_error = NULL,
        model_id = CASE WHEN NOT text_changed THEN j.model_id END,
        model_version = CASE WHEN NOT text_changed THEN j.model_version END,
        classified_at = CASE WHEN NOT text_changed THEN j.classified_at END;
    RETURN NULL;
END;
$$;
CREATE TRIGGER blogs_enqueue_topics
AFTER INSERT OR UPDATE OF content, category_mode ON public.blogs
FOR EACH ROW EXECUTE FUNCTION public.enqueue_blog_topics();

GRANT EXECUTE ON FUNCTION public.enqueue_blog_topics() TO soulspace_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.topic_classification_jobs TO soulspace_runtime;
GRANT SELECT, UPDATE ON public.topic_model_config TO soulspace_runtime;
