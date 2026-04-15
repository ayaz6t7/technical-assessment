-- Create the application-level database role (non-superuser, subject to RLS)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ledger_app') THEN
        CREATE ROLE ledger_app WITH LOGIN PASSWORD 'ledger_app_secret';
    END IF;
END
$$;

-- Grant connect and usage
GRANT CONNECT ON DATABASE ledger_db TO ledger_app;
GRANT USAGE ON SCHEMA public TO ledger_app;

-- Grant table-level permissions (will apply to tables created later)
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO ledger_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO ledger_app;
