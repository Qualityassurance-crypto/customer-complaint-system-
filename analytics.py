"""
analytics.py
------------
All analytical computations for the Dashboard / Analytics / Reports pages.

CRITICAL DESIGN RULE: nothing in this module hard-codes a year, month list,
customer, or product. Every dimension (years, quarters, customers, products,
categories) is derived dynamically from whatever data currently exists in
the database, so that adding a new year (e.g. 2027) or a new customer makes
it automatically appear everywhere without any code change.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import numpy as np
import pandas as pd

import config
from crud import get_all_complaints_df, get_production_df

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


# --------------------------------------------------------------------------
# Data preparation
# --------------------------------------------------------------------------
def load_complaints(apply_filters: Optional[dict] = None) -> pd.DataFrame:
    """
    Load complaints from SQLite and enrich with derived columns:
    year, quarter, month, month_name, age_days, aging_bucket, is_overdue.
    Optionally applies a filters dict (see apply_filters()).
    """
    df = get_all_complaints_df()
    if df.empty:
        return df

    df["complaint_date_dt"] = pd.to_datetime(df["complaint_date"], errors="coerce")
    df["closure_date_dt"] = pd.to_datetime(df["closure_date"], errors="coerce")
    df["target_date_dt"] = pd.to_datetime(df["target_date"], errors="coerce")

    df["year"] = df["complaint_date_dt"].dt.year
    df["month"] = df["complaint_date_dt"].dt.month
    df["month_name"] = df["complaint_date_dt"].dt.month_name()
    df["quarter"] = df["complaint_date_dt"].dt.quarter

    today = pd.Timestamp(date.today())
    end_date = df["closure_date_dt"].fillna(today)
    df["age_days"] = (end_date - df["complaint_date_dt"]).dt.days
    df["aging_bucket"] = df["age_days"].apply(_bucket)

    df["is_overdue"] = (
        (~df["status"].isin(config.CLOSED_STATUSES))
        & df["target_date_dt"].notna()
        & (df["target_date_dt"].dt.date < date.today())
    )

    return df


def _bucket(days) -> str:
    if pd.isna(days):
        return "Unknown"
    days = int(days)
    for label, lo, hi in config.AGING_BUCKETS:
        if hi is None:
            if days >= lo:
                return label
        elif lo <= days <= hi:
            return label
    return "Unknown"


def apply_filters(df: pd.DataFrame, filters: dict) -> pd.DataFrame:
    """
    Apply sidebar filters to the complaints DataFrame. `filters` keys map to
    DataFrame columns; values are lists (multi-select) or None/empty = no filter.
    Recognized keys: year, quarter, month, customer, product, product_category,
    complaint_category, severity, status, root_cause_category.
    """
    if df.empty:
        return df

    out = df
    mapping = {
        "year": "year",
        "quarter": "quarter",
        "month": "month_name",
        "customer": "customer",
        "product": "product",
        "product_category": "product_category",
        "complaint_category": "complaint_category",
        "severity": "severity",
        "status": "status",
        "root_cause_category": "root_cause_category",
    }
    for key, col in mapping.items():
        vals = filters.get(key)
        if vals:
            out = out[out[col].isin(vals)]
    return out


# --------------------------------------------------------------------------
# Dynamic dimension extraction (drives all dropdown filters)
# --------------------------------------------------------------------------
def get_available_years(df: pd.DataFrame) -> list[int]:
    if df.empty or "year" not in df:
        return []
    years = sorted(df["year"].dropna().unique().astype(int).tolist())
    return years


def get_available_dimension(df: pd.DataFrame, column: str) -> list[str]:
    if df.empty or column not in df:
        return []
    return sorted([v for v in df[column].dropna().unique().tolist() if str(v).strip() != ""])


# --------------------------------------------------------------------------
# KPIs
# --------------------------------------------------------------------------
def compute_kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "total": 0, "open": 0, "closed": 0, "high_critical": 0,
            "this_month": 0, "ytd": 0, "avg_closure_days": 0.0, "overdue": 0,
        }

    today = date.today()
    total = len(df)
    open_count = int((~df["status"].isin(config.CLOSED_STATUSES)).sum())
    closed_count = int((df["status"] == "Closed").sum())
    high_critical = int(df["severity"].isin(["High", "Critical"]).sum())

    this_month = int(
        ((df["year"] == today.year) & (df["month"] == today.month)).sum()
    )
    ytd = int((df["year"] == today.year).sum())

    closed_df = df[(df["status"] == "Closed") & df["closure_date_dt"].notna()]
    if not closed_df.empty:
        closure_days = (closed_df["closure_date_dt"] - closed_df["complaint_date_dt"]).dt.days
        avg_closure_days = round(float(closure_days.mean()), 1)
    else:
        avg_closure_days = 0.0

    overdue = int(df["is_overdue"].sum())

    return {
        "total": total,
        "open": open_count,
        "closed": closed_count,
        "high_critical": high_critical,
        "this_month": this_month,
        "ytd": ytd,
        "avg_closure_days": avg_closure_days,
        "overdue": overdue,
    }


# --------------------------------------------------------------------------
# Time-based analysis (fully dynamic — no hard-coded years/months)
# --------------------------------------------------------------------------
def monthly_complaints(df: pd.DataFrame, year: Optional[int] = None) -> pd.DataFrame:
    """Complaints per month for a given year (or all years if None). Always
    returns all 12 months (zero-filled) for stable charting."""
    base = pd.DataFrame({"month": range(1, 13), "month_name": MONTH_NAMES})
    if df.empty:
        base["count"] = 0
        return base

    d = df if year is None else df[df["year"] == year]
    counts = d.groupby("month").size().rename("count")
    out = base.merge(counts, left_on="month", right_index=True, how="left")
    out["count"] = out["count"].fillna(0).astype(int)
    return out


def quarterly_complaints(df: pd.DataFrame) -> pd.DataFrame:
    """Complaints per quarter, broken out by year (year appears dynamically)."""
    if df.empty:
        return pd.DataFrame(columns=["year", "quarter", "count"])
    out = df.groupby(["year", "quarter"]).size().reset_index(name="count")
    out["quarter_label"] = "Q" + out["quarter"].astype(int).astype(str)
    return out.sort_values(["year", "quarter"])


def annual_complaints(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["year", "count"])
    out = df.groupby("year").size().reset_index(name="count")
    return out.sort_values("year")


def year_on_year_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Absolute & percentage change vs. previous year, for every year present."""
    annual = annual_complaints(df)
    if annual.empty:
        return pd.DataFrame(columns=["year", "count", "prev_year_count", "change", "pct_change"])
    annual = annual.sort_values("year").reset_index(drop=True)
    annual["prev_year_count"] = annual["count"].shift(1)
    annual["change"] = annual["count"] - annual["prev_year_count"]
    annual["pct_change"] = np.where(
        annual["prev_year_count"].fillna(0) > 0,
        round((annual["change"] / annual["prev_year_count"]) * 100, 1),
        np.nan,
    )
    return annual


# --------------------------------------------------------------------------
# Customer / Product analysis
# --------------------------------------------------------------------------
def complaints_by_customer(df: pd.DataFrame, top_n: Optional[int] = None) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["customer", "count"])
    out = df.groupby("customer").size().reset_index(name="count").sort_values("count", ascending=False)
    return out.head(top_n) if top_n else out


def customer_monthly_trend(df: pd.DataFrame, customer: str) -> pd.DataFrame:
    d = df[df["customer"] == customer]
    if d.empty:
        return pd.DataFrame(columns=["period", "count"])
    d = d.copy()
    d["period"] = d["complaint_date_dt"].dt.to_period("M").astype(str)
    out = d.groupby("period").size().reset_index(name="count").sort_values("period")
    return out


def complaints_by_product(df: pd.DataFrame, top_n: Optional[int] = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["product", "count"])
    out = df.groupby("product").size().reset_index(name="count").sort_values("count", ascending=False)
    return out.head(top_n) if top_n else out


def product_monthly_trend(df: pd.DataFrame, product: str) -> pd.DataFrame:
    d = df[df["product"] == product]
    if d.empty:
        return pd.DataFrame(columns=["period", "count"])
    d = d.copy()
    d["period"] = d["complaint_date_dt"].dt.to_period("M").astype(str)
    out = d.groupby("period").size().reset_index(name="count").sort_values("period")
    return out


# --------------------------------------------------------------------------
# Complaint category / Pareto
# --------------------------------------------------------------------------
def complaints_by_category(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["complaint_category", "count"])
    out = (
        df.groupby("complaint_category").size().reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    return out


def pareto_analysis(df: pd.DataFrame) -> pd.DataFrame:
    out = complaints_by_category(df)
    if out.empty:
        return pd.DataFrame(columns=["complaint_category", "count", "cumulative_pct"])
    out = out.sort_values("count", ascending=False).reset_index(drop=True)
    total = out["count"].sum()
    out["cumulative_pct"] = round((out["count"].cumsum() / total) * 100, 1)
    return out


# --------------------------------------------------------------------------
# Severity analysis
# --------------------------------------------------------------------------
def severity_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["severity", "count"])
    out = df.groupby("severity").size().reset_index(name="count")
    order = {s: i for i, s in enumerate(config.DEFAULT_SEVERITIES)}
    out["_order"] = out["severity"].map(order).fillna(99)
    return out.sort_values("_order").drop(columns="_order")


def severity_monthly_trend(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["period", "severity", "count"])
    d = df.copy()
    d["period"] = d["complaint_date_dt"].dt.to_period("M").astype(str)
    out = d.groupby(["period", "severity"]).size().reset_index(name="count")
    return out.sort_values("period")


# --------------------------------------------------------------------------
# Root cause analysis
# --------------------------------------------------------------------------
def root_cause_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["root_cause_category", "count"])
    out = (
        df.groupby("root_cause_category").size().reset_index(name="count")
        .sort_values("count", ascending=False)
    )
    return out


# --------------------------------------------------------------------------
# Aging / Overdue
# --------------------------------------------------------------------------
def aging_analysis(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["aging_bucket", "count"])
    bucket_order = [b[0] for b in config.AGING_BUCKETS]
    out = df.groupby("aging_bucket").size().reindex(bucket_order, fill_value=0).reset_index()
    out.columns = ["aging_bucket", "count"]
    return out


def overdue_complaints(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    cols = [
        "complaint_id", "customer", "product", "complaint_category", "severity",
        "status", "target_date", "responsible_department", "responsible_person",
    ]
    out = df[df["is_overdue"]][cols].copy() if not df.empty else df
    return out


# --------------------------------------------------------------------------
# Complaint rate (per production/delivered quantity)
# --------------------------------------------------------------------------
def complaint_rate_per_million(df: pd.DataFrame, per_units: int = 1_000_000) -> pd.DataFrame:
    """
    Complaint Rate = complaints / delivered quantity * per_units, grouped by
    year (dynamically) using production_data table.
    """
    prod = get_production_df()
    if df.empty or prod.empty:
        return pd.DataFrame(columns=["year", "complaints", "quantity_delivered", "rate_per_million"])

    prod = prod.copy()
    prod["date_dt"] = pd.to_datetime(prod["date"], errors="coerce")
    prod["year"] = prod["date_dt"].dt.year
    delivered_by_year = prod.groupby("year")["quantity_delivered"].sum().reset_index()

    complaints_by_year = df.groupby("year").size().reset_index(name="complaints")

    merged = complaints_by_year.merge(delivered_by_year, on="year", how="outer").fillna(0)
    merged["rate_per_million"] = np.where(
        merged["quantity_delivered"] > 0,
        round((merged["complaints"] / merged["quantity_delivered"]) * per_units, 2),
        np.nan,
    )
    return merged.sort_values("year")


# --------------------------------------------------------------------------
# Month-over-month / year-over-year comparisons for management report
# --------------------------------------------------------------------------
def compare_period(df: pd.DataFrame, year: int, month: int) -> dict:
    """Return counts for the given month, previous month, and same month last year."""
    def _count(y, m):
        return int(((df["year"] == y) & (df["month"] == m)).sum())

    current = _count(year, month)
    prev_month_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    previous_month_count = _count(prev_month_year, prev_month)
    same_month_last_year = _count(year - 1, month)

    def pct_change(curr, prev):
        if prev == 0:
            return None
        return round(((curr - prev) / prev) * 100, 1)

    return {
        "current_month_count": current,
        "previous_month_count": previous_month_count,
        "previous_month_change_pct": pct_change(current, previous_month_count),
        "same_month_last_year_count": same_month_last_year,
        "same_month_last_year_change_pct": pct_change(current, same_month_last_year),
    }
