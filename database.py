"""
database.py
-----------
SQLite connection management and schema initialization for the CCMS.

SQLite is the single source of truth for the application. Excel is used only
as an import source (historical data) and export target (reports). No
business logic should read Excel at runtime except through the Import page.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from contextlib import contextmanager
from typing import Iterator

import config

logger = logging.getLogger("ccms.database")


# --------------------------------------------------------------------------
# Connection handling
# --------------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Return a new SQLite connection with sane defaults (row factory, FKs)."""
    conn = sqlite3.connect(config.DB_PATH, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_cursor() -> Iterator[sqlite3.Cursor]:
    """Context manager yielding a cursor; commits on success, rolls back on error."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Database operation failed; transaction rolled back.")
        raise
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Schema
# --------------------------------------------------------------------------
SCHEMA_STATEMENTS = [
    # -------------------- complaints --------------------
    """
    CREATE TABLE IF NOT EXISTS complaints (
        complaint_id            TEXT PRIMARY KEY,
        complaint_date           TEXT NOT NULL,
        received_date            TEXT,
        customer                 TEXT NOT NULL,
        customer_code             TEXT,
        product                  TEXT NOT NULL,
        product_category          TEXT,
        production_date           TEXT,
        batch_number              TEXT,
        expiry_date               TEXT,
        complaint_type            TEXT,
        complaint_category         TEXT,
        complaint_description       TEXT NOT NULL,
        quantity_complained         REAL,
        quantity_affected          REAL,
        severity                 TEXT,
        source                   TEXT,
        country                  TEXT,
        plant                    TEXT,
        investigation_status        TEXT DEFAULT 'Not Started',
        root_cause                TEXT,
        root_cause_category        TEXT,
        immediate_action           TEXT,
        corrective_action           TEXT,
        preventive_action           TEXT,
        responsible_department      TEXT,
        responsible_person          TEXT,
        target_date               TEXT,
        closure_date              TEXT,
        status                   TEXT NOT NULL DEFAULT 'New',
        verification_status         TEXT,
        customer_response           TEXT,
        final_disposition           TEXT,
        remarks                  TEXT,
        created_at                TEXT NOT NULL,
        updated_at                TEXT NOT NULL,
        created_by                TEXT,
        updated_by                TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_complaints_date ON complaints(complaint_date);",
    "CREATE INDEX IF NOT EXISTS idx_complaints_customer ON complaints(customer);",
    "CREATE INDEX IF NOT EXISTS idx_complaints_product ON complaints(product);",
    "CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);",
    "CREATE INDEX IF NOT EXISTS idx_complaints_severity ON complaints(severity);",
    "CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints(complaint_category);",

    # -------------------- audit_log --------------------
    """
    CREATE TABLE IF NOT EXISTS audit_log (
        log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id  TEXT NOT NULL,
        action       TEXT NOT NULL,
        field_name    TEXT,
        old_value     TEXT,
        new_value     TEXT,
        changed_by    TEXT,
        changed_at    TEXT NOT NULL,
        FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_audit_complaint ON audit_log(complaint_id);",

    # -------------------- production_data --------------------
    """
    CREATE TABLE IF NOT EXISTS production_data (
        id                 INTEGER PRIMARY KEY AUTOINCREMENT,
        date               TEXT NOT NULL,
        customer            TEXT,
        product             TEXT,
        quantity_produced    REAL,
        quantity_delivered   REAL,
        created_at          TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_production_date ON production_data(date);",

    # -------------------- lookup tables (editable via Settings) --------------------
    """
    CREATE TABLE IF NOT EXISTS lookup_customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        code TEXT,
        active INTEGER NOT NULL DEFAULT 1
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS lookup_products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        category TEXT,
        active INTEGER NOT NULL DEFAULT 1
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS lookup_values (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        list_name TEXT NOT NULL,
        value TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1,
        UNIQUE(list_name, value)
    );
    """,

    # -------------------- users --------------------
    """
    CREATE TABLE IF NOT EXISTS users (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        username       TEXT UNIQUE NOT NULL,
        password_hash   TEXT NOT NULL,
        full_name      TEXT,
        role          TEXT NOT NULL,
        active        INTEGER NOT NULL DEFAULT 1,
        created_at     TEXT NOT NULL
    );
    """,

    # -------------------- import log (prevents duplicate imports & tracks history) --------------------
    """
    CREATE TABLE IF NOT EXISTS import_log (
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name       TEXT,
        imported_rows    INTEGER,
        duplicate_rows   INTEGER,
        error_rows      INTEGER,
        imported_by      TEXT,
        imported_at      TEXT NOT NULL
    );
    """,

    # -------------------- complaint counter (per-year sequence for IDs) --------------------
    """
    CREATE TABLE IF NOT EXISTS id_counters (
        year INTEGER PRIMARY KEY,
        last_seq INTEGER NOT NULL DEFAULT 0
    );
    """,
]


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def init_lookup_defaults(cur: sqlite3.Cursor) -> None:
    """Seed default lookup values only if the lists are currently empty."""
    lookup_lists = {
        "complaint_category": config.DEFAULT_COMPLAINT_CATEGORIES,
        "complaint_type": config.DEFAULT_COMPLAINT_TYPES,
        "severity": config.DEFAULT_SEVERITIES,
        "status": config.DEFAULT_STATUSES,
        "investigation_status": config.DEFAULT_INVESTIGATION_STATUSES,
        "root_cause_category": config.DEFAULT_ROOT_CAUSE_CATEGORIES,
        "verification_status": config.DEFAULT_VERIFICATION_STATUSES,
        "final_disposition": config.DEFAULT_FINAL_DISPOSITIONS,
        "department": config.DEFAULT_DEPARTMENTS,
        "source": config.DEFAULT_SOURCES,
        "product_category": config.DEFAULT_PRODUCT_CATEGORIES,
    }
    for list_name, values in lookup_lists.items():
        cur.execute("SELECT COUNT(*) AS c FROM lookup_values WHERE list_name = ?", (list_name,))
        if cur.fetchone()["c"] == 0:
            for v in values:
                cur.execute(
                    "INSERT OR IGNORE INTO lookup_values (list_name, value, active) VALUES (?, ?, 1)",
                    (list_name, v),
                )


def init_default_admin(cur: sqlite3.Cursor) -> None:
    cur.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            """INSERT INTO users (username, password_hash, full_name, role, active, created_at)
               VALUES (?, ?, ?, ?, 1, datetime('now'))""",
            (
                config.DEFAULT_ADMIN_USERNAME,
                _hash_password(config.DEFAULT_ADMIN_PASSWORD),
                "System Administrator",
                config.ROLE_ADMIN,
            ),
        )
        logger.info("Default admin user created (username=%s).", config.DEFAULT_ADMIN_USERNAME)


def init_db() -> None:
    """Create all tables/indexes if they do not already exist, and seed defaults."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        for stmt in SCHEMA_STATEMENTS:
            cur.execute(stmt)
        init_lookup_defaults(cur)
        init_default_admin(cur)
        conn.commit()
        logger.info("Database initialized successfully at %s", config.DB_PATH)
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
    print(f"Database initialized at: {config.DB_PATH}")
