"""
utils.py
--------
Shared helper functions: logging setup, complaint ID generation, data
validation, password hashing/authentication, and small formatting utilities.
"""

from __future__ import annotations

import hashlib
import logging
import sqlite3
from datetime import date, datetime
from typing import Any, Optional

import config

# --------------------------------------------------------------------------
# Logging
# --------------------------------------------------------------------------
def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(config.LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


logger = logging.getLogger("ccms.utils")


# --------------------------------------------------------------------------
# Complaint ID generation
# --------------------------------------------------------------------------
def generate_complaint_id(cur: sqlite3.Cursor, complaint_date: str) -> str:
    """
    Generate a unique, sequential complaint ID such as CMP-2026-000001.

    Uses the year derived from `complaint_date` (falls back to current year if
    unparsable). Sequence numbers are tracked per-year in `id_counters` and
    incremented atomically within the caller's transaction.
    """
    try:
        year = datetime.strptime(str(complaint_date)[:10], "%Y-%m-%d").year
    except (ValueError, TypeError):
        year = datetime.now().year

    cur.execute("SELECT last_seq FROM id_counters WHERE year = ?", (year,))
    row = cur.fetchone()
    if row is None:
        # Bootstrap counter based on any existing complaints for that year
        # (protects against manual DB edits / re-imports).
        cur.execute(
            "SELECT COUNT(*) AS c FROM complaints WHERE complaint_id LIKE ?",
            (f"{config.COMPLAINT_ID_PREFIX}-{year}-%",),
        )
        existing = cur.fetchone()["c"]
        next_seq = existing + 1
        cur.execute("INSERT INTO id_counters (year, last_seq) VALUES (?, ?)", (year, next_seq))
    else:
        next_seq = row["last_seq"] + 1
        cur.execute("UPDATE id_counters SET last_seq = ? WHERE year = ?", (next_seq, year))

    return f"{config.COMPLAINT_ID_PREFIX}-{year}-{next_seq:06d}"


# --------------------------------------------------------------------------
# Password hashing / authentication
# --------------------------------------------------------------------------
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash


# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
class ValidationError(Exception):
    """Raised when complaint data fails business validation rules."""


def _parse_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, datetime):
        return value.date()
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def validate_complaint_data(data: dict) -> list[str]:
    """
    Validate a complaint record dict. Returns a list of human-readable error
    messages (empty list = valid).
    """
    errors: list[str] = []
    today = date.today()

    required_fields = {
        "complaint_date": "Complaint Date",
        "customer": "Customer",
        "product": "Product",
        "complaint_description": "Complaint Description",
    }
    for field, label in required_fields.items():
        if not data.get(field):
            errors.append(f"{label} is required.")

    complaint_date = _parse_date(data.get("complaint_date"))
    production_date = _parse_date(data.get("production_date"))
    closure_date = _parse_date(data.get("closure_date"))
    target_date = _parse_date(data.get("target_date"))
    received_date = _parse_date(data.get("received_date"))

    if data.get("complaint_date") and complaint_date is None:
        errors.append("Complaint Date is not a valid date.")
    if complaint_date and complaint_date > today:
        errors.append("Complaint Date cannot be in the future.")

    if data.get("production_date") and production_date is None:
        errors.append("Production Date is not a valid date.")
    if production_date and complaint_date and production_date > complaint_date:
        errors.append("Production Date cannot be after the Complaint Date.")

    if data.get("closure_date") and closure_date is None:
        errors.append("Closure Date is not a valid date.")
    if closure_date and complaint_date and closure_date < complaint_date:
        errors.append("Closure Date cannot be before the Complaint Date.")

    if data.get("target_date") and target_date is None:
        errors.append("Target Date is not a valid date.")

    if data.get("received_date") and received_date is None:
        errors.append("Received Date is not a valid date.")

    for qty_field, label in (
        ("quantity_complained", "Quantity Complained"),
        ("quantity_affected", "Quantity Affected"),
    ):
        val = data.get(qty_field)
        if val not in (None, ""):
            try:
                float(val)
            except (ValueError, TypeError):
                errors.append(f"{label} must be numeric.")

    return errors


def validate_production_data(data: dict) -> list[str]:
    errors: list[str] = []
    if not data.get("date"):
        errors.append("Date is required.")
    elif _parse_date(data.get("date")) is None:
        errors.append("Date is not a valid date.")

    for qty_field, label in (
        ("quantity_produced", "Quantity Produced"),
        ("quantity_delivered", "Quantity Delivered"),
    ):
        val = data.get(qty_field)
        if val not in (None, ""):
            try:
                float(val)
            except (ValueError, TypeError):
                errors.append(f"{label} must be numeric.")
    return errors


# --------------------------------------------------------------------------
# Formatting helpers
# --------------------------------------------------------------------------
def safe_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def to_iso_date(value: Any) -> Optional[str]:
    d = _parse_date(value)
    return d.isoformat() if d else None


def days_between(d1: Any, d2: Any) -> Optional[int]:
    a, b = _parse_date(d1), _parse_date(d2)
    if a is None or b is None:
        return None
    return (b - a).days


def aging_bucket(days: int) -> str:
    for label, lo, hi in config.AGING_BUCKETS:
        if hi is None:
            if days >= lo:
                return label
        elif lo <= days <= hi:
            return label
    return "Unknown"
