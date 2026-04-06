# Explanation of the below code
"""
Request comes in (register / login / create transaction / dashboard)
      ↓
FastAPI endpoint receives request body (JSON)
      ↓
Pydantic schemas (UserRegister, TransactionCreate, etc.) are triggered
      ↓
Incoming data is validated:
      • Username format checked
      • Password strength checked
      • Email format validated
      • Amount > 0 enforced
      • Category must be from VALID_CATEGORIES
      • Category must match transaction type (income/expense)
      ↓
If validation fails → error is raised (422 response)
      ↓
If validation passes → clean, structured data is created
      ↓
Validated data is passed to business logic / database layer
      ↓
After DB operation → response schemas format output
      ↓
ORM objects → converted to JSON-friendly response (UserResponse, TransactionResponse)
      ↓
Analytics schemas structure aggregated data:
      • CategoryBreakdown
      • MonthlyTrend
      • DashboardSummary
      • MonthlySummary
      ↓
Final structured response sent back to client
"""
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, field_validator, model_validator
from app.core.config import Role, TransactionType, VALID_CATEGORIES


# ──────────────────────────────────────────────
#  AUTH SCHEMAS
# ──────────────────────────────────────────────

class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    role: Role = Role.VIEWER

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Username must be at least 3 characters.")
        if not v.replace("_", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, and underscores.")
        return v

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters.")
        return v


class UserLogin(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    username: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: Role
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdateRole(BaseModel):
    role: Role


# ──────────────────────────────────────────────
#  TRANSACTION SCHEMAS
# ──────────────────────────────────────────────

class TransactionCreate(BaseModel):
    title: str
    amount: float
    type: TransactionType
    category: str
    description: Optional[str] = None
    transaction_date: Optional[datetime] = None

    @field_validator("title")
    @classmethod
    def title_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Title cannot be empty.")
        if len(v) > 100:
            raise ValueError("Title cannot exceed 100 characters.")
        return v

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Amount must be a positive number greater than zero.")
        if v > 1_000_000_000:
            raise ValueError("Amount exceeds the maximum allowed value.")
        return round(v, 2)

    @field_validator("category")
    @classmethod
    def category_valid(cls, v: str) -> str:
        v = v.lower().strip()
        if v not in VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category '{v}'. Valid categories: {', '.join(VALID_CATEGORIES)}"
            )
        return v

    @model_validator(mode="after")
    def validate_category_type_match(self) -> "TransactionCreate":
        """Warn if income category is used for expense or vice versa."""
        income_cats = {"salary", "freelance", "investment", "bonus", "other_income"}
        expense_cats = set(VALID_CATEGORIES) - income_cats

        if self.type == TransactionType.INCOME and self.category in expense_cats:
            raise ValueError(
                f"Category '{self.category}' is an expense category. "
                "Use an income category (salary, freelance, investment, bonus, other_income)."
            )
        if self.type == TransactionType.EXPENSE and self.category in income_cats:
            raise ValueError(
                f"Category '{self.category}' is an income category. "
                "Use an expense category for this transaction."
            )
        return self


class TransactionUpdate(BaseModel):
    title: Optional[str] = None
    amount: Optional[float] = None
    type: Optional[TransactionType] = None
    category: Optional[str] = None
    description: Optional[str] = None
    transaction_date: Optional[datetime] = None

    @field_validator("amount")
    @classmethod
    def amount_positive(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v <= 0:
            raise ValueError("Amount must be a positive number greater than zero.")
        return round(v, 2) if v else v

    @field_validator("category")
    @classmethod
    def category_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.lower().strip()
            if v not in VALID_CATEGORIES:
                raise ValueError(f"Invalid category '{v}'.")
        return v


class TransactionResponse(BaseModel):
    id: int
    user_id: int
    title: str
    amount: float
    type: TransactionType
    category: str
    description: Optional[str]
    transaction_date: datetime
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────
#  ANALYTICS / DASHBOARD SCHEMAS
# ──────────────────────────────────────────────

class CategoryBreakdown(BaseModel):
    category: str
    total: float
    count: int
    percentage: float


class MonthlyTrend(BaseModel):
    year: int
    month: int
    month_label: str
    total_income: float
    total_expense: float
    net: float


class DashboardSummary(BaseModel):
    total_income: float
    total_expense: float
    net_balance: float
    transaction_count: int
    income_count: int
    expense_count: int
    largest_expense: Optional[float]
    largest_income: Optional[float]
    category_breakdown: List[CategoryBreakdown]
    monthly_trends: List[MonthlyTrend]


class MonthlySummary(BaseModel):
    year: int
    month: int
    month_label: str
    total_income: float
    total_expense: float
    net_balance: float
    transaction_count: int
    top_expense_category: Optional[str]
