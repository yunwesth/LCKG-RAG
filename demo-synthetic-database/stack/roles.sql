-- The read-only role the nv-live API connects as (same name and grants as a real deployment). Safe to run twice.
-- The password is passed in by run.sh as psql variable app_pw.
\set ON_ERROR_STOP on
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_reader') THEN
    CREATE ROLE app_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
  END IF;
END $$;
ALTER ROLE app_reader PASSWORD :'app_pw';
SELECT format('GRANT CONNECT ON DATABASE %I TO app_reader', current_database()) \gexec
GRANT USAGE ON SCHEMA canvas_sync, mastery TO app_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA canvas_sync, mastery TO app_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA canvas_sync, mastery GRANT SELECT ON TABLES TO app_reader;
