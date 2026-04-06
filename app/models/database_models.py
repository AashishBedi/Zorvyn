# Explanation of the below code
"""
App starts
    ↓
SQLModel reads User & Transaction classes
    ↓
These classes define database tables (users, transactions)
    ↓
Each field defines column type + constraints (unique, index, etc.)
    ↓
Relationship is established using foreign key (user_id → users.id)
    ↓
When create_db_and_tables() runs → tables are created in DB
    ↓
When request comes in (create user / transaction)
    ↓
Data is validated using model rules (length, >0, etc.)
    ↓
Valid data is stored in database tables
    ↓
When fetching data → rows are converted back into Python objects
    ↓
Response sent back to client
"""

from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field
from app.core.config import Role, TransactionType

class User(SQLModel, table=True):
    __tablename__ = "users"

    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True, min_length=3, max_length=50)
    email: str = Field(index=True, unique=True)
    hashed_password: str
    role: Role = Field(default=Role.VIEWER)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class Transaction(SQLModel, table=True):
    __tablename__ = "transactions"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    title: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    type: TransactionType
    category: str
    description: Optional[str] = Field(default=None, max_length=500)
    transaction_date: datetime = Field(default_factory=datetime.utcnow)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
