# Explanation of the below code
"""
Request comes in (transactions / dashboard / analytics)
      ↓
FastAPI router (/api/finance) receives the request
      ↓
Dependencies are injected:
      • Database session (get_session)
      • Current user (JWT → get_current_user)
      • Role checks (require_viewer / require_analyst / require_admin)
      ↓
Helper functions run when needed:
      • _get_transaction_or_404 → fetch transaction or raise 404
      • _assert_ownership_or_admin → check permission for update/delete
      ↓
For CREATE transaction:
      • Validate input using TransactionCreate schema
      • Assign current_user.id as owner
      • Store transaction in database
      ↓
For LIST transactions:
      • Check role:
            - Viewer → only own transactions
            - Analyst/Admin → all transactions
      • Apply filters (type, category, year, month)
      • Sort by latest date
      • Apply pagination (limit, offset)
      ↓
For GET single transaction:
      • Fetch transaction
      • Check access permission
      • Return transaction data
      ↓
For UPDATE transaction:
      • Fetch transaction
      • Check ownership/admin rights
      • Update only provided fields
      • Update timestamp (updated_at)
      ↓
For DELETE transaction:
      • Admin only
      • Fetch transaction
      • Permanently delete from database
      ↓
For DASHBOARD endpoints:
      • Call analytics service functions
            - compute_dashboard_summary()
            - compute_monthly_summary()
      • Generate insights (income, expense, trends, categories)
      ↓
Response schemas format output
      ↓
Final response sent back to client
"""
from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from app.database import get_session
from app.models.database_models import User, Transaction
from app.schemas.request_schemas import (
    TransactionCreate, TransactionUpdate, TransactionResponse,
    DashboardSummary, MonthlySummary,
)
from app.core.security import get_current_user, require_viewer, require_analyst, require_admin
from app.core.config import Role, ROLE_HIERARCHY, TransactionType
from app.services.analytics import compute_dashboard_summary, compute_monthly_summary

router = APIRouter(prefix="/api/finance", tags=["Finance"])


# ── Helper ────────────────────────────────────────────────────────────────────
def _get_transaction_or_404(txn_id: int, session: Session) -> Transaction:
    txn = session.get(Transaction, txn_id)
    if not txn:
        raise HTTPException(status_code=404, detail=f"Transaction {txn_id} not found.")
    return txn


def _assert_ownership_or_admin(txn: Transaction, current_user: User):
    """Only the transaction owner or an Admin can modify/delete it."""
    is_admin = ROLE_HIERARCHY[current_user.role] >= ROLE_HIERARCHY[Role.ADMIN]
    if txn.user_id != current_user.id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only modify your own transactions.",
        )


# ── CREATE ────────────────────────────────────────────────────────────────────
@router.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="[Analyst/Admin] Create a transaction",
)
def create_transaction(
    payload: TransactionCreate,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_analyst),
):
    """
    **Analyst or Admin** can create financial transactions.

    - Amount must be > 0
    - Category must match the transaction type (income vs expense)
    - Valid categories are returned in the 422 error on mismatch
    """
    txn = Transaction(
        user_id=current_user.id,
        title=payload.title,
        amount=payload.amount,
        type=payload.type,
        category=payload.category,
        description=payload.description,
        transaction_date=payload.transaction_date or datetime.utcnow(),
    )
    session.add(txn)
    session.commit()
    session.refresh(txn)
    return txn


# ── READ (list) ───────────────────────────────────────────────────────────────
@router.get(
    "/transactions",
    response_model=List[TransactionResponse],
    summary="[Viewer+] List transactions",
)
def list_transactions(
    type: Optional[TransactionType] = Query(None, description="Filter: income | expense"),
    category: Optional[str] = Query(None, description="Filter by category"),
    year: Optional[int] = Query(None, description="Filter by year"),
    month: Optional[int] = Query(None, ge=1, le=12, description="Filter by month (1–12)"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    current_user: User = Depends(require_viewer),
):
    """
    Returns transactions. **Viewers** see only their own; **Analysts/Admins** see all.
    Supports filtering by type, category, year, and month.
    """
    is_admin_or_analyst = ROLE_HIERARCHY[current_user.role] >= ROLE_HIERARCHY[Role.ANALYST]

    stmt = select(Transaction)
    if not is_admin_or_analyst:
        stmt = stmt.where(Transaction.user_id == current_user.id)
    if type:
        stmt = stmt.where(Transaction.type == type)
    if category:
        stmt = stmt.where(Transaction.category == category.lower())

    txns = session.exec(stmt).all()

    # Date filters (handled in Python for SQLite compat)
    if year:
        txns = [t for t in txns if t.transaction_date.year == year]
    if month:
        txns = [t for t in txns if t.transaction_date.month == month]

    txns = sorted(txns, key=lambda t: t.transaction_date, reverse=True)
    return txns[offset: offset + limit]


# ── READ (single) ─────────────────────────────────────────────────────────────
@router.get(
    "/transactions/{txn_id}",
    response_model=TransactionResponse,
    summary="[Viewer+] Get a single transaction",
)
def get_transaction(
    txn_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_viewer),
):
    """Fetch a single transaction by ID. Viewers can only access their own."""
    txn = _get_transaction_or_404(txn_id, session)
    is_admin_or_analyst = ROLE_HIERARCHY[current_user.role] >= ROLE_HIERARCHY[Role.ANALYST]
    if txn.user_id != current_user.id and not is_admin_or_analyst:
        raise HTTPException(status_code=403, detail="Access denied to this transaction.")
    return txn


# ── UPDATE ────────────────────────────────────────────────────────────────────
@router.patch(
    "/transactions/{txn_id}",
    response_model=TransactionResponse,
    summary="[Analyst/Admin] Update a transaction",
)
def update_transaction(
    txn_id: int,
    payload: TransactionUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_analyst),
):
    """
    **Analyst** can update their own transactions.
    **Admin** can update any transaction.
    All fields are optional — only provided fields are updated.
    """
    txn = _get_transaction_or_404(txn_id, session)
    _assert_ownership_or_admin(txn, current_user)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(txn, field, value)
    txn.updated_at = datetime.utcnow()

    session.add(txn)
    session.commit()
    session.refresh(txn)
    return txn


# ── DELETE ────────────────────────────────────────────────────────────────────
@router.delete(
    "/transactions/{txn_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="[Admin] Delete a transaction",
)
def delete_transaction(
    txn_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_admin),
):
    """**Admin only** – permanently deletes a transaction record."""
    txn = _get_transaction_or_404(txn_id, session)
    session.delete(txn)
    session.commit()


# ── DASHBOARD SUMMARY ─────────────────────────────────────────────────────────
@router.get(
    "/dashboard",
    response_model=DashboardSummary,
    summary="[Viewer+] Personal financial dashboard",
)
def my_dashboard(
    session: Session = Depends(get_session),
    current_user: User = Depends(require_viewer),
):
    """
    Returns a full financial summary for the **authenticated user**:
    - Net balance (total income − total expense)
    - Income & expense counts
    - Largest single income and expense
    - Category-wise breakdown with percentages
    - Month-over-month trend data
    """
    return compute_dashboard_summary(session, user_id=current_user.id)


@router.get(
    "/dashboard/global",
    response_model=DashboardSummary,
    summary="[Analyst/Admin] Global dashboard (all users)",
)
def global_dashboard(
    session: Session = Depends(get_session),
    _: User = Depends(require_analyst),
):
    """
    **Analyst/Admin** – aggregated summary across **all users and transactions**.
    Useful for platform-level reporting.
    """
    return compute_dashboard_summary(session, user_id=None)


@router.get(
    "/dashboard/monthly",
    response_model=MonthlySummary,
    summary="[Viewer+] Monthly summary for current user",
)
def monthly_summary(
    year: int = Query(..., description="Year, e.g. 2024"),
    month: int = Query(..., ge=1, le=12, description="Month 1–12"),
    session: Session = Depends(get_session),
    current_user: User = Depends(require_viewer),
):
    """
    Returns income, expense, net balance, and top expense category
    for a specific **year/month** for the authenticated user.
    """
    return compute_monthly_summary(session, year=year, month=month, user_id=current_user.id)


@router.get(
    "/dashboard/monthly/global",
    response_model=MonthlySummary,
    summary="[Analyst/Admin] Global monthly summary",
)
def global_monthly_summary(
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    session: Session = Depends(get_session),
    _: User = Depends(require_analyst),
):
    """**Analyst/Admin** – platform-wide monthly aggregation."""
    return compute_monthly_summary(session, year=year, month=month, user_id=None)
