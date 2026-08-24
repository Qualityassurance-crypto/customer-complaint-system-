"""
models.py
---------
Lightweight data models and lookup-list accessors. The system does not use a
full ORM (SQLite + sqlite3 is intentionally kept simple/transparent per the
project requirements); this module provides:

  * `Complaint` dataclass mirroring the `complaints` table (used for typing
    and validation convenience).
  * Functions to fetch editable lookup lists (customers, products,
    categories, etc.) from the database, so that the UI never hard-codes
    dropdown values.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field, fields
from typing import Optional

from database import get_connection

COMPLAINT_FIELDS = [
    "complaint_id", "complaint_date", "received_date", "customer", "customer_code",
    "product", "product_category", "production_date", "batch_number", "expiry_date",
    "complaint_type", "complaint_category", "complaint_description",
    "quantity_complained", "quantity_affected", "severity", "source", "country",
    "plant", "investigation_status", "root_cause", "root_cause_category",
    "immediate_action", "corrective_action", "preventive_action",
    "responsible_department", "responsible_person", "target_date", "closure_date",
    "status", "verification_status", "customer_response", "final_disposition",
    "remarks",
]


@dataclass
class Complaint:
    """Mirrors the `complaints` table. All fields optional except the core ones
    required to create a record (validated separately in utils.validate_complaint_data)."""

    complaint_id: Optional[str] = None
    complaint_date: Optional[str] = None
    received_date: Optional[str] = None
    customer: str = ""
    customer_code: Optional[str] = None
    product: str = ""
    product_category: Optional[str] = None
    production_date: Optional[str] = None
    batch_number: Optional[str] = None
    expiry_date: Optional[str] = None
    complaint_type: Optional[str] = None
    complaint_category: Optional[str] = None
    complaint_description: str = ""
    quantity_complained: Optional[float] = None
    quantity_affected: Optional[float] = None
    severity: Optional[str] = None
    source: Optional[str] = None
    country: Optional[str] = None
    plant: Optional[str] = None
    investigation_status: Optional[str] = "Not Started"
    root_cause: Optional[str] = None
    root_cause_category: Optional[str] = None
    immediate_action: Optional[str] = None
    corrective_action: Optional[str] = None
    preventive_action: Optional[str] = None
    responsible_department: Optional[str] = None
    responsible_person: Optional[str] = None
    target_date: Optional[str] = None
    closure_date: Optional[str] = None
    status: str = "New"
    verification_status: Optional[str] = None
    customer_response: Optional[str] = None
    final_disposition: Optional[str] = None
    remarks: Optional[str] = None

    def as_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}


# --------------------------------------------------------------------------
# Lookup accessors (single source of truth = DB, editable via Settings page)
# --------------------------------------------------------------------------
def get_lookup_values(list_name: str, active_only: bool = True) -> list[str]:
    conn = get_connection()
    try:
        q = "SELECT value FROM lookup_values WHERE list_name = ?"
        params: list = [list_name]
        if active_only:
            q += " AND active = 1"
        q += " ORDER BY value"
        rows = conn.execute(q, params).fetchall()
        return [r["value"] for r in rows]
    finally:
        conn.close()


def add_lookup_value(list_name: str, value: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO lookup_values (list_name, value, active) VALUES (?, ?, 1)",
            (list_name, value.strip()),
        )
        conn.commit()
    finally:
        conn.close()


def set_lookup_active(list_name: str, value: str, active: bool) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE lookup_values SET active = ? WHERE list_name = ? AND value = ?",
            (1 if active else 0, list_name, value),
        )
        conn.commit()
    finally:
        conn.close()


def delete_lookup_value(list_name: str, value: str) -> None:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM lookup_values WHERE list_name = ? AND value = ?", (list_name, value))
        conn.commit()
    finally:
        conn.close()


def get_customers(active_only: bool = True) -> list[dict]:
    conn = get_connection()
    try:
        q = "SELECT * FROM lookup_customers"
        if active_only:
            q += " WHERE active = 1"
        q += " ORDER BY name"
        rows = conn.execute(q).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def add_customer(name: str, code: str = "") -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO lookup_customers (name, code, active) VALUES (?, ?, 1)",
            (name.strip(), code.strip() if code else None),
        )
        conn.commit()
    finally:
        conn.close()


def get_products(active_only: bool = True) -> list[dict]:
    conn = get_connection()
    try:
        q = "SELECT * FROM lookup_products"
        if active_only:
            q += " WHERE active = 1"
        q += " ORDER BY name"
        rows = conn.execute(q).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def add_product(name: str, category: str = "") -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO lookup_products (name, category, active) VALUES (?, ?, 1)",
            (name.strip(), category.strip() if category else None),
        )
        conn.commit()
    finally:
        conn.close()


def ensure_customer_exists(name: str, code: str = "") -> None:
    """Used by the New Complaint form / Import to auto-register new customer names."""
    if name:
        add_customer(name, code)


def ensure_product_exists(name: str, category: str = "") -> None:
    if name:
        add_product(name, category)
