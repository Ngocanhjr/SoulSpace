CREATE TABLE public.admin_activity (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    target TEXT,
    result TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
REVOKE ALL ON public.admin_activity FROM PUBLIC, soulspace_runtime;
GRANT SELECT, INSERT ON public.admin_activity TO soulspace_runtime;

ALTER TABLE public.topic_classification_jobs ADD COLUMN failed_at TIMESTAMPTZ;

CREATE FUNCTION public.mark_topic_job_failure() RETURNS trigger
LANGUAGE plpgsql SET search_path = public, pg_temp AS $$
BEGIN
    IF NEW.status <> 'FAILED' THEN
        NEW.failed_at := NULL;
    ELSIF TG_OP = 'INSERT' OR OLD.status <> 'FAILED' THEN
        NEW.failed_at := clock_timestamp();
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER topic_job_failure_at
BEFORE INSERT OR UPDATE OF status ON public.topic_classification_jobs
FOR EACH ROW EXECUTE FUNCTION public.mark_topic_job_failure();
GRANT EXECUTE ON FUNCTION public.mark_topic_job_failure() TO soulspace_runtime;
