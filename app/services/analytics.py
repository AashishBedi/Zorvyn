# Explanation of the below code
"""
Request comes in (dashboard / monthly summary API)
      ↓
FastAPI endpoint calls compute_dashboard_summary() or compute_monthly_summary()
      ↓
Function calls _get_transactions() to fetch data from DB
      ↓
SQL query runs → transactions are fetched using Session
      ↓
Optional filters applied (user_id, year, month)
      ↓
Filtered transactions returned as Python objects
      ↓
Data is processed in Python:
      • Separate income & expense
      • Calculate totals (income, expense, balance)
      • Count transactions
      • Find largest income/expense
      ↓
Category breakdown is computed:
      • Group by category
      • Calculate total + count + percentage
      ↓
Monthly trends are computed:
      • Group by (year, month)
      • Calculate income, expense, net per month
      ↓
Structured response objects created:
      • DashboardSummary / MonthlySummary
      ↓
Final response returned to API
      ↓
Client receives aggregated financial insights
"""
from typing import List, Optional
from datetime import datetime
from collections import defaultdict
from calendar import month_name

from sqlmodel import Session, select

from app.models.database_models import Transaction
from app.core.config import TransactionType
from app.schemas.request_schemas import (
    CategoryBreakdown,
    MonthlyTrend,
    DashboardSummary,
    MonthlySummary,
)


def _get_transactions(
    session: Session,
    user_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> List[Transaction]:
    """Fetch transactions with optional filters."""
    stmt = select(Transaction)
    if user_id is not None:
        stmt = stmt.where(Transaction.user_id == user_id)
    txns = session.exec(stmt).all()

    # Filter by year/month in Python (SQLite datetime handling)
    if year:
        txns = [t for t in txns if t.transaction_date.year == year]
    if month:
        txns = [t for t in txns if t.transaction_date.month == month]
    return txns


def compute_dashboard_summary(
    session: Session,
    user_id: Optional[int] = None,
) -> DashboardSummary:
    """Full dashboard aggregation: balance, category breakdown, monthly trends."""
    txns = _get_transactions(session, user_id=user_id)

    total_income = sum(t.amount for t in txns if t.type == TransactionType.INCOME)
    total_expense = sum(t.amount for t in txns if t.type == TransactionType.EXPENSE)
    net_balance = round(total_income - total_expense, 2)

    income_txns = [t for t in txns if t.type == TransactionType.INCOME]
    expense_txns = [t for t in txns if t.type == TransactionType.EXPENSE]

    largest_expense = max((t.amount for t in expense_txns), default=None)
    largest_income = max((t.amount for t in income_txns), default=None)

    # ── Category breakdown ────────────────────────────────────────────────────
    cat_totals: dict = defaultdict(lambda: {"total": 0.0, "count": 0})
    for t in txns:
        cat_totals[t.category]["total"] += t.amount
        cat_totals[t.category]["count"] += 1

    grand_total = total_income + total_expense or 1  # avoid div/0
    category_breakdown = [
        CategoryBreakdown(
            category=cat,
            total=round(data["total"], 2),
            count=data["count"],
            percentage=round((data["total"] / grand_total) * 100, 2),
        )
        for cat, data in sorted(cat_totals.items(), key=lambda x: -x[1]["total"])
    ]

    # ── Monthly trends ────────────────────────────────────────────────────────
    monthly: dict = defaultdict(lambda: {"income": 0.0, "expense": 0.0})
    for t in txns:
        key = (t.transaction_date.year, t.transaction_date.month)
        if t.type == TransactionType.INCOME:
            monthly[key]["income"] += t.amount
        else:
            monthly[key]["expense"] += t.amount

    monthly_trends = [
        MonthlyTrend(
            year=y,
            month=m,
            month_label=f"{month_name[m]} {y}",
            total_income=round(data["income"], 2),
            total_expense=round(data["expense"], 2),
            net=round(data["income"] - data["expense"], 2),
        )
        for (y, m), data in sorted(monthly.items())
    ]

    return DashboardSummary(
        total_income=round(total_income, 2),
        total_expense=round(total_expense, 2),
        net_balance=net_balance,
        transaction_count=len(txns),
        income_count=len(income_txns),
        expense_count=len(expense_txns),
        largest_expense=largest_expense,
        largest_income=largest_income,
        category_breakdown=category_breakdown,
        monthly_trends=monthly_trends,
    )


def compute_monthly_summary(
    session: Session,
    year: int,
    month: int,
    user_id: Optional[int] = None,
) -> MonthlySummary:
    """Aggregation for a specific month."""
    txns = _get_transactions(session, user_id=user_id, year=year, month=month)

    total_income = round(sum(t.amount for t in txns if t.type == TransactionType.INCOME), 2)
    total_expense = round(sum(t.amount for t in txns if t.type == TransactionType.EXPENSE), 2)

    # Top expense category
    expense_by_cat: dict = defaultdict(float)
    for t in txns:
        if t.type == TransactionType.EXPENSE:
            expense_by_cat[t.category] += t.amount

    top_expense_category = (
        max(expense_by_cat, key=expense_by_cat.get) if expense_by_cat else None
    )

    return MonthlySummary(
        year=year,
        month=month,
        month_label=f"{month_name[month]} {year}",
        total_income=total_income,
        total_expense=total_expense,
        net_balance=round(total_income - total_expense, 2),
        transaction_count=len(txns),
        top_expense_category=top_expense_category,
    )
