"""
crud.py
-------
Create / Read / Update / Delete operations for complaints, with automatic
audit-trail logging on every change. This is the ONLY module that should
write to the `complaints` and `audit_log` tables — all pages must go through
these functions so behaviour (validation, ID generation, audit logging)
stays consistent everywhere.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

import pandas as pd

import models
from database import db_cursor, get_connection
from utils import ValidationError, generate_complaint_id, validate_complaint_data

logger = logging.getLogger("ccms.crud")


# --------------------------------------------------------------------------
# Create
# --------------------------------------------------------------------------
def create_complaint(data: dict, username: str = "system") -> str:
    """
    Validate and insert a new complaint. Returns the generated complaint_id.
    Raises ValidationError if the data is invalid.
    """
    errors = validate_complaint_data(data)
    if errors:
        raise ValidationError("; ".join(errors))

    now = datetime.now().isoformat(timespec="seconds")

    with db_cursor() as cur:
        complaint_id = generate_complaint_id(cur, data["complaint_date"])
        row = {f: data.get(f) for f in models.COMPLAINT_FIELDS if f != "complaint_id"}
        row["complaint_id"] = complaint_id
        row["created_at"] = now
        row["updated_at"] = now

        columns = list(row.keys()) + ["created_by", "updated_by"]
        values = list(row.values()) + [username, username]
        placeholders = ", ".join(["?"] * len(columns))
        col_sql = ", ".join(columns)
        cur.execute(f"INSERT INTO complaints ({col_sql}) VALUES ({placeholders})", values)

        cur.execute(
            """INSERT INTO audit_log (complaint_id, action, field_name, old_value, new_value, changed_by, changed_at)
               VALUES (?, 'CREATE', NULL, NULL, 'Complaint created', ?, ?)""",
            (complaint_id, username, now),
        )

        # Auto-register new customer/product names into lookup tables.
        if data.get("customer"):
            cur.execute(
                "INSERT OR IGNORE INTO lookup_customers (name, code, active) VALUES (?, ?, 1)",
                (data["customer"], data.get("customer_code")),
            )
        if data.get("product"):
            cur.execute(
                "INSERT OR IGNORE INTO lookup_products (name, category, active) VALUES (?, ?, 1)",
                (data["product"], data.get("product_category")),
            )

    logger.info("Complaint created: %s by %s", complaint_id, username)
    return complaint_id


# --------------------------------------------------------------------------
# Read
# --------------------------------------------------------------------------
def get_complaint(complaint_id: str) -> Optional[dict]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM complaints WHERE complaint_id = ?", (complaint_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_all_complaints_df() -> pd.DataFrame:
    """Return the entire complaints table as a DataFrame (used by dashboard/analytics)."""
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM complaints", conn)
        return df
    finally:
        conn.close()


def get_audit_log(complaint_id: str) -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM audit_log WHERE complaint_id = ? ORDER BY changed_at DESC", (complaint_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Update
# --------------------------------------------------------------------------
def update_complaint(complaint_id: str, new_data: dict, username: str = "system") -> None:
    """
    Update an existing complaint. complaint_id itself is never editable.
    Every changed field is logged individually into audit_log.
    """
    current = get_complaint(complaint_id)
    if current is None:
        raise ValueError(f"Complaint {complaint_id} not found.")

    merged = {**current, **new_data}
    errors = validate_complaint_data(merged)
    if errors:
        raise ValidationError("; ".join(errors))

    now = datetime.now().isoformat(timespec="seconds")

    with db_cursor() as cur:
        changes = []
        set_clauses = []
        values = []
        for field in models.COMPLAINT_FIELDS:
            if field == "complaint_id":
                continue
            if field in new_data and str(new_data[field]) != str(current.get(field)):
                changes.append((field, current.get(field), new_data[field]))
                set_clauses.append(f"{field} = ?")
                values.append(new_data[field])

        if not set_clauses:
            return  # nothing changed

        set_clauses.append("updated_at = ?")
        values.append(now)
        set_clauses.append("updated_by = ?")
        values.append(username)
        values.append(complaint_id)

        cur.execute(
            f"UPDATE complaints SET {', '.join(set_clauses)} WHERE complaint_id = ?",
            values,
        )

        for field, old_val, new_val in changes:
            cur.execute(
                """INSERT INTO audit_log (complaint_id, action, field_name, old_value, new_value, changed_by, changed_at)
                   VALUES (?, 'UPDATE', ?, ?, ?, ?, ?)""",
                (complaint_id, field, str(old_val) if old_val is not None else "",
                 str(new_val) if new_val is not None else "", username, now),
            )

    logger.info("Complaint updated: %s by %s (%d fields changed)", complaint_id, username, len(changes))


def close_complaint(complaint_id: str, closure_date: str, verification_status: str,
                     customer_response: str, final_disposition: str, username: str = "system") -> None:
    update_complaint(
        complaint_id,
        {
            "status": "Closed",
            "closure_date": closure_date,
            "verification_status": verification_status,
            "customer_response": customer_response,
            "final_disposition": final_disposition,
        },
        username=username,
    )


# --------------------------------------------------------------------------
# Delete
# --------------------------------------------------------------------------
def delete_complaint(complaint_id: str, username: str = "system") -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO audit_log (complaint_id, action, field_name, old_value, new_value, changed_by, changed_at)
               VALUES (?, 'DELETE', NULL, NULL, 'Complaint deleted', ?, ?)""",
            (complaint_id, username, now),
        )
        cur.execute("DELETE FROM complaints WHERE complaint_id = ?", (complaint_id,))
    logger.info("Complaint deleted: %s by %s", complaint_id, username)


# --------------------------------------------------------------------------
# Production data CRUD (for complaint-rate KPI)
# --------------------------------------------------------------------------
def add_production_record(data: dict) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO production_data (date, customer, product, quantity_produced, quantity_delivered, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (data.get("date"), data.get("customer"), data.get("product"),
             data.get("quantity_produced"), data.get("quantity_delivered"), now),
        )


def get_production_df() -> pd.DataFrame:
    conn = get_connection()
    try:
        return pd.read_sql_query("SELECT * FROM production_data", conn)
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Users
# --------------------------------------------------------------------------
def get_user(username: str) -> Optional[dict]:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_all_users() -> list[dict]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT id, username, full_name, role, active, created_at FROM users ORDER BY username").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def create_user(username: str, password_hash: str, full_name: str, role: str) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    with db_cursor() as cur:
        cur.execute(
            """INSERT INTO users (username, password_hash, full_name, role, active, created_at)
               VALUES (?, ?, ?, ?, 1, ?)""",
            (username, password_hash, full_name, role, now),
        )


def update_user(user_id: int, **kwargs: Any) -> None:
    if not kwargs:
        return
    set_clauses = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [user_id]
    with db_cursor() as cur:
        cur.execute(f"UPDATE users SET {set_clauses} WHERE id = ?", values)


def delete_user(user_id: int) -> None:
    with db_cursor() as cur:
        cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
