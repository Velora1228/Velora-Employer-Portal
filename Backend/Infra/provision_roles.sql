-- One-time role provisioning for Velora. Run ONCE by a superuser (or a role with
-- CREATEROLE + the ability to grant BYPASSRLS) BEFORE running Alembic migrations.
--
-- Why this is not in a migration: the migration connects AS velora_migrate, so
-- that role must already exist; and granting BYPASSRLS requires superuser. Role
-- and password management is an infrastructure concern, kept out of app DDL.
--
-- Passwords below are DEV PLACEHOLDERS. In any shared/staging/prod environment,
-- set real secrets via your secrets manager and do NOT commit them.

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'velora_migrate') THEN
        -- Schema owner. BYPASSRLS so DDL and the seed migration are never blocked
        -- by row-level security.
        CREATE ROLE velora_migrate LOGIN PASSWORD 'velora_migrate' BYPASSRLS;
    END IF;

    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'velora_app') THEN
        -- Runtime role. NOBYPASSRLS is the whole point: application traffic is
        -- always subject to tenant isolation.
        CREATE ROLE velora_app LOGIN PASSWORD 'velora_app' NOBYPASSRLS;
    END IF;
END
$$;

-- Adjust the database name if you did not name it "velora".
GRANT CONNECT ON DATABASE velora TO velora_app;
GRANT CONNECT ON DATABASE velora TO velora_migrate;

-- velora_migrate owns the schema objects, so it needs CREATE on the public
-- schema (PG15+ no longer grants this to non-owners by default). Run while
-- connected to the target database.
GRANT USAGE, CREATE ON SCHEMA public TO velora_migrate;
GRANT USAGE ON SCHEMA public TO velora_app;

-- gen_random_uuid() is core in PG13+. Only needed on older servers; harmless
-- otherwise. Requires superuser, which is why it lives here and not in a
-- migration.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
