import sqlite3
import json
from datetime import datetime
from core.config import AUDIT_DB_PATH


def init_db():
    """Create the audit table if it doesn't exist."""
    conn = sqlite3.connect(AUDIT_DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            agent     TEXT,
            action    TEXT,
            detail    TEXT,
            status    TEXT
        )
    """)
    conn.commit()
    conn.close()


def persist_log(entries: list):
    """Write all audit entries from state to SQLite."""
    init_db()
    conn = sqlite3.connect(AUDIT_DB_PATH)
    for entry in entries:
        conn.execute(
            "INSERT INTO audit_log (timestamp, agent, action, detail, status) VALUES (?,?,?,?,?)",
            (entry["timestamp"], entry["agent"], entry["action"], entry["detail"], entry["status"])
        )
    conn.commit()
    conn.close()


def fetch_all_logs() -> list:
    """Read all logs — used by Streamlit UI."""
    init_db()
    conn = sqlite3.connect(AUDIT_DB_PATH)
    rows = conn.execute(
        "SELECT timestamp, agent, action, detail, status FROM audit_log ORDER BY id"
    ).fetchall()
    conn.close()
    return [
        {"timestamp": r[0], "agent": r[1], "action": r[2], "detail": r[3], "status": r[4]}
        for r in rows
    ]


def clear_logs():
    """Clear logs between demo runs."""
    init_db()
    conn = sqlite3.connect(AUDIT_DB_PATH)
    conn.execute("DELETE FROM audit_log")
    conn.commit()
    conn.close()