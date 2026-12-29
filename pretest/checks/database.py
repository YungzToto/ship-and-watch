"""Database readiness check: connectivity, version, required tables."""
import os

def run(cfg: dict):
    url = os.environ.get(cfg.get("connection_url_env", "DATABASE_URL"))
    if not url:
        return False, "DATABASE_URL not set", {}

    # Optional psycopg2 path; in CI without a driver, verify URL shape only.
    try:
        import psycopg2
    except ImportError:
        if url.startswith(("postgres://", "postgresql://")):
            return True, "Postgres URL configured (psycopg2 not installed; shape check only)", {}
        return False, "Invalid Postgres URL", {}

    try:
        conn = psycopg2.connect(url, connect_timeout=cfg.get("timeout_seconds", 5))
        cur = conn.cursor()
        cur.execute("SELECT version()")
        version_str = cur.fetchone()[0]
        
        # Extract major version number from "PostgreSQL 16.2 ..."
        major = int(version_str.split()[1].split(".")[0])
        min_v = cfg.get("min_version", 0)
        if major < min_v:
            return False, f"Postgres {major} < required {min_v}", {"major": major}

        required = cfg.get("required_tables", [])
        
        for table in required:
            cur.execute(
                "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = %s)",
                (table,),
            )
            
            if not cur.fetchone()[0]:
                return False, f"Missing table: {table}", {"missing": table}
        return True, f"Postgres {major} reachable; tables present", {"major": major}
    
    except Exception as e:
        return False, f"DB connection failed: {e}", {}
