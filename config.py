"""
config.py
---------
Central configuration for the Customer Complaint Management System (CCMS).
All static, editable lookup values, paths and business rules live here so that
the rest of the application never hard-codes values that might need to change
(e.g. years, statuses, roles).

NOTE: Lookup lists (customers, products, categories, etc.) are seeded here on
first run, but are stored and managed in SQLite (see database.py / settings
page) so that users can add/edit/remove values without touching code.
"""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
EXPORTS_DIR = BASE_DIR / "exports"
BACKUPS_DIR = DATA_DIR / "backups"
LOG_DIR = BASE_DIR / "logs"

for _dir in (DATA_DIR, EXPORTS_DIR, BACKUPS_DIR, LOG_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

DB_PATH = str(DATA_DIR / "customer_complaints.db")
LOG_FILE = str(LOG_DIR / "app.log")

# --------------------------------------------------------------------------
# Application metadata
# --------------------------------------------------------------------------
APP_TITLE = "Customer Complaint Management System"
APP_ICON = "🐔"
COMPANY_NAME = "Poultry Processing Plant"
COMPLAINT_ID_PREFIX = "CMP"

# --------------------------------------------------------------------------
# Default lookup values (seeded once; afterwards editable via Settings page)
# --------------------------------------------------------------------------
DEFAULT_COMPLAINT_CATEGORIES = [
    "Quality", "Food Safety", "Microbiological", "Chemical", "Physical",
    "Packaging", "Labeling", "Weight", "Temperature", "Foreign Material",
    "Odor", "Color", "Texture", "Appearance", "Bone", "Blood / Hemorrhage",
    "Spoilage", "Missing Item", "Wrong Item", "Delivery", "Other",
]

DEFAULT_COMPLAINT_TYPES = [
    "Product Quality", "Food Safety", "Service", "Delivery", "Documentation",
    "Other",
]

DEFAULT_SEVERITIES = ["Low", "Medium", "High", "Critical"]

SEVERITY_ORDER = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}
SEVERITY_COLORS = {
    "Low": "#2E7D32",
    "Medium": "#F9A825",
    "High": "#EF6C00",
    "Critical": "#C62828",
}

DEFAULT_STATUSES = [
    "New",
    "Under Investigation",
    "Root Cause Identified",
    "CAPA in Progress",
    "Waiting Customer Feedback",
    "Closed",
    "Rejected / Not Valid",
]

OPEN_STATUSES = [s for s in DEFAULT_STATUSES if s not in ("Closed", "Rejected / Not Valid")]
CLOSED_STATUSES = ["Closed", "Rejected / Not Valid"]

STATUS_COLORS = {
    "New": "#1565C0",
    "Under Investigation": "#6A1B9A",
    "Root Cause Identified": "#4527A0",
    "CAPA in Progress": "#EF6C00",
    "Waiting Customer Feedback": "#F9A825",
    "Closed": "#2E7D32",
    "Rejected / Not Valid": "#616161",
}

DEFAULT_INVESTIGATION_STATUSES = [
    "Not Started", "Initial Assessment", "Investigation", "Root Cause Analysis",
    "Corrective Action", "Preventive Action", "Effectiveness Verification",
    "Customer Feedback", "Closed",
]

DEFAULT_ROOT_CAUSE_CATEGORIES = [
    "Process", "Raw Material", "Packaging", "Storage", "Transportation",
    "Human Error", "Equipment", "Supplier", "Customer Handling", "Unknown",
]

DEFAULT_VERIFICATION_STATUSES = [
    "Pending", "Effective", "Not Effective", "Not Applicable",
]

DEFAULT_FINAL_DISPOSITIONS = [
    "Accepted by Customer", "Credit Note Issued", "Replacement Sent",
    "Rejected", "No Action Required", "Other",
]

DEFAULT_DEPARTMENTS = [
    "Quality Assurance", "Production", "Maintenance", "Warehouse & Storage",
    "Logistics / Transportation", "Sales", "Procurement / Supplier Quality",
    "R&D", "Food Safety", "Other",
]

DEFAULT_SOURCES = [
    "Customer Call", "Email", "Sales Representative", "Distributor",
    "Retail Store", "Online / Social Media", "Regulatory Body", "Other",
]

DEFAULT_PRODUCT_CATEGORIES = [
    "Whole Chicken", "Chicken Parts", "Processed / Further Processed",
    "Frozen Products", "Fresh Products", "Marinated Products", "Other",
]

# --------------------------------------------------------------------------
# Aging buckets (days)
# --------------------------------------------------------------------------
AGING_BUCKETS = [
    ("0-7 Days", 0, 7),
    ("8-14 Days", 8, 14),
    ("15-30 Days", 15, 30),
    ("31-60 Days", 31, 60),
    ("> 60 Days", 61, None),
]

# --------------------------------------------------------------------------
# Roles & permissions
# --------------------------------------------------------------------------
ROLE_ADMIN = "Admin"
ROLE_QA_MANAGER = "QA Manager"
ROLE_QA_USER = "QA User"
ROLE_VIEWER = "Viewer"

ROLES = [ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_QA_USER, ROLE_VIEWER]

# Permission matrix: page/action -> allowed roles
PERMISSIONS = {
    "add_complaint": [ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_QA_USER],
    "edit_complaint": [ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_QA_USER],
    "close_complaint": [ROLE_ADMIN, ROLE_QA_MANAGER],
    "delete_complaint": [ROLE_ADMIN],
    "view_reports": [ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_QA_USER, ROLE_VIEWER],
    "manage_settings": [ROLE_ADMIN, ROLE_QA_MANAGER],
    "manage_users": [ROLE_ADMIN],
    "import_data": [ROLE_ADMIN, ROLE_QA_MANAGER],
    "database_management": [ROLE_ADMIN],
}

# Default admin account created on first run (username/password).
# IMPORTANT: change the password immediately after first login via Settings > Users.
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@123"

# Duplicate detection fields for Excel import (must match DB column names)
DUPLICATE_CHECK_FIELDS = [
    "customer", "complaint_date", "product", "batch_number", "complaint_description",
]

# Excel import required fields (minimum needed to create a valid complaint)
IMPORT_REQUIRED_FIELDS = ["complaint_date", "customer", "product", "complaint_description"]

