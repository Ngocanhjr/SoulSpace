-- Test boundary only. Supplies the enqueue relation absent from Flyway V1–V5.
-- The worker stays disabled. This is independent of the deployment schema.
CREATE TABLE public.blog_embedding_jobs (
    blog_id uuid PRIMARY KEY REFERENCES public.blogs(id) ON DELETE CASCADE,
    generation bigint NOT NULL DEFAULT 1,
    status text NOT NULL DEFAULT 'PENDING',
    attempts integer NOT NULL DEFAULT 0,
    available_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    lease_until timestamptz,
    last_error text
);
