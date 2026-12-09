-- Topic management grants are provisioned by the database operator.
CREATE TABLE topic_admins (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE
);
REVOKE ALL ON topic_admins FROM PUBLIC, soulspace_runtime;
GRANT SELECT ON topic_admins TO soulspace_runtime;
