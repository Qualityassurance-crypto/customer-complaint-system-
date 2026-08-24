# Customer Complaint Management System (CCMS)
### 🐔 Poultry Processing Plant — QA Complaint Management, Tracking & Analytics

A production-ready, continuous customer complaint management system built with
**Python, Streamlit, SQLite, Pandas, Plotly, and OpenPyXL**.

SQLite (`data/customer_complaints.db`) is the **single source of truth**.
Excel is used **only** to (1) import historical data and (2) export reports —
it is never read at runtime as a "live" data source.

---

## 1. Features

- **Dashboard** — KPI cards, monthly/quarterly/annual trends, top customers/products,
  severity distribution, Pareto chart, overdue list. Everything is dynamic and driven
  by live sidebar filters (Year, Quarter, Month, Customer, Product, Category, Severity,
  Status, Root Cause).
- **New Complaint** — a full, sectioned form (Complaint Info → Details → Investigation
  → CAPA → Closure) with dropdown-driven fields, validation, and automatic ID
  generation (`CMP-YYYY-NNNNNN`).
- **Complaint Register** — searchable, filterable, sortable, paginated table with a
  detail view, in-place editing (complaint ID itself is immutable), and a full audit
  trail per complaint.
- **Investigation & CAPA** — visual workflow tracker (New → ... → Closed) for open
  complaints, root cause / corrective / preventive action entry, and a guided closure
  form.
- **Analytics** — complaint aging buckets, root cause breakdown, severity trend,
  customer/product drill-down trends, and Complaint Rate per 1,000,000 delivered
  units (requires Production Data).
- **Reports** — Monthly / Quarterly / Annual / Customer / Product / Complaint
  Category (Pareto) / Root Cause / Open / Overdue / CAPA Status reports, each
  downloadable as **Excel, CSV, and PDF**. Also includes an executive **Monthly
  Management Report** with month-over-month and year-over-year comparisons.
- **Import Historical Data** — upload Excel → preview → map columns to database
  fields → validate → duplicate detection (against the database **and** within the
  file) → confirm → import. Re-uploading the same file will **not** create
  duplicate complaints.
- **Database Management** — backup, restore (with confirmation), download the raw
  `.db` file, and full Excel/CSV export.
- **Settings** — manage Customers, Products, Complaint Categories/Types, Root Cause
  Categories, Departments, Production/Delivery data, and (Admin only) Users.
- **Authentication & Roles** — simple username/password login with 4 roles:
  `Admin`, `QA Manager`, `QA User`, `Viewer`, each with different permissions.
- **Audit Trail** — every create/update/delete/import operation is logged with
  old/new values, who made the change, and when.
- **Fully dynamic** — years, months, customers, products, and categories are always
  read live from the database. Adding 2027 data makes "2027" appear automatically
  in every filter, chart, and report — no code changes needed.

---

## 2. Project Structure

```
customer_complaint_system/
├── app.py                     # Main entry point (auth + navigation)
├── config.py                  # Central configuration & default lookup values
├── database.py                # SQLite schema & connection management
├── models.py                  # Dataclasses + lookup-list accessors
├── crud.py                    # Create/Read/Update/Delete + audit logging
├── analytics.py                # All KPI / chart computations (fully dynamic)
├── reports.py                  # Excel / CSV / PDF report builders + template
├── utils.py                    # Logging, ID generation, validation, auth helpers
├── requirements.txt
├── README.md
├── pages/
│   ├── _shared.py              # Shared sidebar filters & badges
│   ├── dashboard.py
│   ├── new_complaint.py
│   ├── complaint_register.py
│   ├── investigation.py
│   ├── analytics.py
│   ├── reports.py
│   ├── import_data.py
│   ├── database_management.py
│   └── settings.py
├── data/
│   ├── customer_complaints.db   # created automatically on first run
│   └── backups/
├── logs/
│   └── app.log
└── exports/
```

---

## 3. Installation & Running

```bash
cd customer_complaint_system
pip install -r requirements.txt
streamlit run app.py
```

The database and all tables are created automatically on first run
(`database.init_db()`), and default lookup lists / a default admin account are
seeded once.

### Default login
| Field | Value |
|---|---|
| Username | `admin` |
| Password | `Admin@123` |

**Change this password immediately** after first login via **Settings → Users**.

---

## 4. Roles & Permissions

| Action | Admin | QA Manager | QA User | Viewer |
|---|:---:|:---:|:---:|:---:|
| View Dashboard / Reports | ✅ | ✅ | ✅ | ✅ |
| Add / Edit complaints | ✅ | ✅ | ✅ | ❌ |
| Close complaints | ✅ | ✅ | ❌ | ❌ |
| Delete complaints | ✅ | ❌ | ❌ | ❌ |
| Import historical data | ✅ | ✅ | ❌ | ❌ |
| Manage Settings (lookups) | ✅ | ✅ | ❌ | ❌ |
| Manage Users | ✅ | ❌ | ❌ | ❌ |
| Database Management | ✅ | ❌ | ❌ | ❌ |

---

## 5. Importing Historical Data

1. Go to **Import Historical Data**.
2. (Optional) Download the official Excel template first (**CCMS_Import_Template.xlsx**,
   which includes a `DATA_DICTIONARY` sheet explaining every field).
3. Upload your Excel file.
4. Map each database field to the matching Excel column (the system auto-guesses
   matches by column name).
5. Click **Validate & Preview Import** to see:
   - ✅ New valid records
   - 🔁 Duplicate records (skipped — matched on Customer + Complaint Date + Product +
     Batch Number + Complaint Description)
   - ❌ Records with validation errors (skipped)
6. Review the preview, check the confirmation box, and click **Confirm & Import Now**.

Re-uploading the same file (or a file with overlapping rows) will **not** create
duplicate complaints — matching records are automatically detected and skipped.

---

## 6. Business Rules Enforced

- Complaint Date cannot be in the future.
- Production Date cannot be after the Complaint Date.
- Closure Date cannot be before the Complaint Date.
- Quantity fields must be numeric.
- Required fields (Complaint Date, Customer, Product, Complaint Description) cannot
  be empty.
- A complaint is **Overdue** when `status != Closed` and `today > target_date`.
- Complaint IDs are unique, auto-generated, and never editable.

---

## 7. Complaint Rate KPI

Enter **Production Data** (date, customer, product, quantity produced, quantity
delivered) via **Settings → Production Data**. The system then computes:

```
Complaint Rate (per 1,000,000 units) = Number of Complaints / Quantity Delivered × 1,000,000
```

visible on the **Analytics → Complaint Rate** tab, broken down dynamically by year.

---

## 8. Backups

Use **Database Management → Backup** to create a timestamped copy of the live
database. Restoring (**Database Management → Restore**) requires typing `RESTORE`
to confirm, and automatically creates a safety backup of the current database
before overwriting it.

---

## 9. Notes on Architecture

- All database writes go through `crud.py` so that ID generation and audit logging
  stay consistent everywhere.
- All analytical dimensions (years, months, quarters, customers, products,
  categories) are derived dynamically from the data in `analytics.py` — there is
  no hard-coded year or month anywhere in the codebase.
- Lookup lists (severities, statuses, categories, departments, etc.) are stored in
  the `lookup_values`, `lookup_customers`, and `lookup_products` tables and are
  editable at runtime via the **Settings** page — dropdowns always reflect the
  current, editable list.
