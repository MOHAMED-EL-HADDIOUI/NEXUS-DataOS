-- Least-privilege sandbox role + scratch schema (spec §15.3).
-- Runs once on first volume creation.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sandbox') THEN
    CREATE ROLE sandbox NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION LOGIN PASSWORD 'sandboxpw';
  END IF;
END
$$;
CREATE SCHEMA IF NOT EXISTS scratch AUTHORIZATION sandbox;
GRANT CONNECT ON DATABASE nexus_demo TO sandbox;
GRANT USAGE, CREATE ON SCHEMA scratch TO sandbox;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO sandbox;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO sandbox;
