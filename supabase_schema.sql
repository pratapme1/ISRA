-- ISRA CONTROL PLANE SCHEMA
-- Run these statements in the Supabase SQL editor.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS isra;

CREATE TABLE IF NOT EXISTS isra.endpoints (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    hostname TEXT UNIQUE NOT NULL,
    os_info TEXT,
    ip_address TEXT,
    status TEXT DEFAULT 'online',
    last_seen TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    artifact_count INTEGER DEFAULT 0,
    last_sync_requested_at TIMESTAMP WITH TIME ZONE,
    last_sync_started_at TIMESTAMP WITH TIME ZONE,
    last_sync_completed_at TIMESTAMP WITH TIME ZONE,
    last_sync_status TEXT DEFAULT 'idle',
    last_sync_artifact_count INTEGER DEFAULT 0,
    last_sync_error TEXT,
    sync_interval_seconds INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS ip_address TEXT;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS status TEXT DEFAULT 'online';
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_seen TIMESTAMP WITH TIME ZONE DEFAULT NOW();
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS artifact_count INTEGER DEFAULT 0;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_requested_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_started_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_completed_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_status TEXT DEFAULT 'idle';
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_artifact_count INTEGER DEFAULT 0;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS last_sync_error TEXT;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS sync_interval_seconds INTEGER;
ALTER TABLE isra.endpoints ADD COLUMN IF NOT EXISTS created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();
UPDATE isra.endpoints SET last_sync_status = 'idle' WHERE last_sync_status IS NULL;
UPDATE isra.endpoints SET last_sync_artifact_count = 0 WHERE last_sync_artifact_count IS NULL;
ALTER TABLE isra.endpoints DROP CONSTRAINT IF EXISTS endpoints_hostname_key;
CREATE INDEX IF NOT EXISTS idx_endpoints_hostname ON isra.endpoints(hostname);

CREATE TABLE IF NOT EXISTS isra.inventory (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    endpoint_id UUID REFERENCES isra.endpoints(id) ON DELETE CASCADE,
    artifact_id TEXT NOT NULL,
    owner_artifact_id TEXT,
    normalized_name TEXT,
    artifact_role TEXT DEFAULT 'application',
    install_scope TEXT,
    owner_user TEXT,
    name TEXT NOT NULL,
    version TEXT,
    publisher TEXT,
    install_type TEXT,
    install_date DATE,
    size_bytes BIGINT,
    risk_level TEXT DEFAULT 'low',
    status TEXT DEFAULT 'present',
    last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(endpoint_id, artifact_id)
);

ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS artifact_id TEXT;
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS owner_artifact_id TEXT;
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS normalized_name TEXT;
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS artifact_role TEXT DEFAULT 'application';
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS install_scope TEXT;
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS owner_user TEXT;
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS status TEXT DEFAULT 'present';
ALTER TABLE isra.inventory ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();
ALTER TABLE isra.inventory DROP CONSTRAINT IF EXISTS inventory_endpoint_id_name_version_key;
UPDATE isra.inventory SET status = 'present' WHERE status IS NULL;
UPDATE isra.inventory SET last_seen_at = NOW() WHERE last_seen_at IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_inventory_endpoint_artifact ON isra.inventory(endpoint_id, artifact_id);
CREATE INDEX IF NOT EXISTS idx_inventory_endpoint_status ON isra.inventory(endpoint_id, status);
CREATE INDEX IF NOT EXISTS idx_inventory_endpoint_name ON isra.inventory(endpoint_id, normalized_name);

CREATE TABLE IF NOT EXISTS isra.removal_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    endpoint_id UUID REFERENCES isra.endpoints(id) ON DELETE CASCADE,
    artifact_id TEXT,
    artifact_name TEXT NOT NULL,
    status TEXT DEFAULT 'pending', -- pending, executing, succeeded, failed
    log_output TEXT,
    result_summary TEXT,
    issuer TEXT DEFAULT 'Admin',
    claimed_at TIMESTAMP WITH TIME ZONE,
    claimed_by TEXT,
    lease_token TEXT,
    lease_expires_at TIMESTAMP WITH TIME ZONE,
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS artifact_id TEXT;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS result_summary TEXT;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS claimed_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS claimed_by TEXT;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS lease_token TEXT;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS lease_expires_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS started_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS completed_at TIMESTAMP WITH TIME ZONE;
ALTER TABLE isra.removal_tasks ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();

CREATE INDEX IF NOT EXISTS idx_removal_tasks_endpoint_status_created
    ON isra.removal_tasks(endpoint_id, status, created_at);
CREATE INDEX IF NOT EXISTS idx_removal_tasks_endpoint_artifact_status
    ON isra.removal_tasks(endpoint_id, artifact_id, status);

DO $$
BEGIN
    BEGIN
        ALTER PUBLICATION supabase_realtime ADD TABLE isra.endpoints;
    EXCEPTION
        WHEN duplicate_object THEN NULL;
        WHEN undefined_object THEN NULL;
    END;
    BEGIN
        ALTER PUBLICATION supabase_realtime ADD TABLE isra.inventory;
    EXCEPTION
        WHEN duplicate_object THEN NULL;
        WHEN undefined_object THEN NULL;
    END;
    BEGIN
        ALTER PUBLICATION supabase_realtime ADD TABLE isra.removal_tasks;
    EXCEPTION
        WHEN duplicate_object THEN NULL;
        WHEN undefined_object THEN NULL;
    END;
END $$;

ALTER TABLE isra.endpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE isra.inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE isra.removal_tasks ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA isra FROM anon;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA isra FROM anon;
GRANT USAGE ON SCHEMA isra TO authenticated, service_role;
GRANT SELECT ON isra.endpoints TO authenticated;
GRANT SELECT ON isra.inventory TO authenticated;
GRANT SELECT ON isra.removal_tasks TO authenticated;
GRANT ALL ON ALL TABLES IN SCHEMA isra TO service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA isra TO service_role;

DROP POLICY IF EXISTS "Allow All Access Endpoints" ON isra.endpoints;
DROP POLICY IF EXISTS "Allow All Access Inventory" ON isra.inventory;
DROP POLICY IF EXISTS "Allow All Access Removal Tasks" ON isra.removal_tasks;
DROP POLICY IF EXISTS "Authenticated Read Endpoints" ON isra.endpoints;
DROP POLICY IF EXISTS "Authenticated Read Inventory" ON isra.inventory;
DROP POLICY IF EXISTS "Authenticated Read Removal Tasks" ON isra.removal_tasks;

CREATE POLICY "Authenticated Read Endpoints"
ON isra.endpoints FOR SELECT
TO authenticated
USING (true);

CREATE POLICY "Authenticated Read Inventory"
ON isra.inventory FOR SELECT
TO authenticated
USING (true);

CREATE POLICY "Authenticated Read Removal Tasks"
ON isra.removal_tasks FOR SELECT
TO authenticated
USING (true);
