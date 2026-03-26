import sqlite3
import os
import json
from pathlib import Path

DB_PATH = "/var/lib/isra/agent_state.db"

def get_connection():
    """Get a connection to the local SQLite state store."""
    try:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
    except (sqlite3.OperationalError, PermissionError):
        # Fallback for dev mode without root access
        fallback_path = os.path.join(os.getcwd(), "agent_state_dev.db")
        conn = sqlite3.connect(fallback_path)
    
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize the SQLite database schema."""
    conn = get_connection()
    cursor = conn.cursor()

    # Core artifact table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS software_artifacts (
        artifact_id TEXT PRIMARY KEY,
        artifact_type TEXT NOT NULL,
        name TEXT NOT NULL,
        normalized_name TEXT,
        version TEXT,
        version_normalized TEXT,
        publisher TEXT,
        platform TEXT NOT NULL,
        device_id TEXT NOT NULL,
        install_type TEXT NOT NULL,
        primary_path TEXT,
        install_scope TEXT DEFAULT 'system',
        sha256 TEXT,
        owner_user TEXT,
        status TEXT NOT NULL DEFAULT 'present',
        confidence_score REAL DEFAULT 1.0,
        first_seen TIMESTAMP,
        last_seen TIMESTAMP,
        scan_timestamp TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS service_artifacts (
        service_id TEXT PRIMARY KEY,
        owner_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        service_name TEXT NOT NULL,
        display_name TEXT,
        binary_path TEXT,
        binary_path_exists INTEGER DEFAULT 1,
        startup_mode TEXT,
        current_status TEXT,
        run_as_account TEXT,
        platform TEXT NOT NULL
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS persistence_artifacts (
        persistence_id TEXT PRIMARY KEY,
        owner_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        persistence_type TEXT NOT NULL,
        location TEXT NOT NULL,
        target_path TEXT,
        target_exists INTEGER DEFAULT 1,
        enabled INTEGER DEFAULT 1,
        run_as TEXT,
        schedule TEXT,
        status TEXT DEFAULT 'active'
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS usage_evidence (
        artifact_id TEXT PRIMARY KEY REFERENCES software_artifacts(artifact_id),
        running_now INTEGER DEFAULT 0,
        last_seen_running TIMESTAMP,
        last_seen_launch TIMESTAMP,
        execution_frequency TEXT DEFAULT 'unknown',
        network_connections TEXT,
        recent_crash_count INTEGER DEFAULT 0,
        cpu_impact_summary TEXT,
        memory_impact_summary TEXT,
        foreground_usage_known INTEGER DEFAULT 0
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS artifact_relationships (
        relationship_id TEXT PRIMARY KEY,
        source_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        target_artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        relationship_type TEXT NOT NULL
    )
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS policy_decisions (
        decision_id TEXT PRIMARY KEY,
        artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        approval_status TEXT NOT NULL,
        removability_status TEXT NOT NULL,
        risk_level TEXT,
        risk_score REAL,
        decision TEXT NOT NULL,
        decision_reason TEXT,
        confidence_score REAL,
        reasoning_chain TEXT,
        evaluated_at TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS removal_plans (
        plan_id TEXT PRIMARY KEY,
        artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        plan_type TEXT NOT NULL,
        steps_json TEXT NOT NULL,
        risk_level TEXT,
        requires_approval INTEGER DEFAULT 0,
        approval_level INTEGER DEFAULT 1,
        rollback_available INTEGER DEFAULT 0,
        rollback_steps_json TEXT,
        verification_checks_json TEXT,
        pre_flight_checks_json TEXT,
        estimated_duration_seconds INTEGER,
        created_at TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS removal_executions (
        execution_id TEXT PRIMARY KEY,
        plan_id TEXT REFERENCES removal_plans(plan_id),
        artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        device_id TEXT,
        status TEXT NOT NULL,
        initiated_by TEXT,
        approved_by TEXT,
        start_time TIMESTAMP,
        end_time TIMESTAMP,
        step_results TEXT,
        final_outcome TEXT,
        rollback_triggered INTEGER DEFAULT 0,
        rollback_outcome TEXT,
        snapshot_id TEXT
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS verification_results (
        verification_id TEXT PRIMARY KEY,
        artifact_id TEXT REFERENCES software_artifacts(artifact_id),
        execution_id TEXT REFERENCES removal_executions(execution_id),
        artifact_absent INTEGER,
        service_removed INTEGER,
        persistence_removed INTEGER,
        process_not_running INTEGER,
        no_relaunch_detected INTEGER,
        residuals_found TEXT,
        verification_status TEXT NOT NULL,
        verified_at TIMESTAMP,
        notes TEXT
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        event_type TEXT NOT NULL,
        artifact_id TEXT,
        execution_id TEXT,
        actor TEXT,
        details TEXT,
        reasoning_chain TEXT
    )
    ''')

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
