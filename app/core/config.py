# Explanation of the below code
"""
App starts
      ↓
Configuration file is loaded (constants + enums)
      ↓
JWT settings are initialized:
      • SECRET_KEY → used to sign tokens
      • ALGORITHM → defines encryption method (HS256)
      • ACCESS_TOKEN_EXPIRE_MINUTES → token expiry time
      ↓
Database configuration is set:
      • DATABASE_URL → defines SQLite database location
      ↓
Role-Based Access Control (RBAC) is defined:
      • Role enum → viewer, analyst, admin
      • ROLE_HIERARCHY → defines permission levels
      ↓
Transaction types are defined:
      • INCOME
      • EXPENSE
      ↓
Valid categories list is loaded:
      • Used for validation in schemas
      ↓
Other modules import this config:
      • Auth → uses JWT settings
      • Database → uses DATABASE_URL
      • Security → uses roles & hierarchy
      • Schemas → validate categories & transaction types
      ↓
At runtime:
      • Tokens are created & verified using SECRET_KEY
      • Access control decisions use ROLE_HIERARCHY
      • Incoming data validated using VALID_CATEGORIES
      ↓
System runs with consistent rules across all layers
"""
from enum import Enum

# --- JWT Settings ---
SECRET_KEY = "zorvyn-super-secret-key-change-in-production-2024"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours

# --- Database ---
DATABASE_URL = "sqlite:///./finance.db"

# --- RBAC Role Definitions ---
class Role(str, Enum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"

# Role hierarchy: higher index = more permissions
ROLE_HIERARCHY = {
    Role.VIEWER: 0,
    Role.ANALYST: 1,
    Role.ADMIN: 2,
}

# --- Transaction Types ---
class TransactionType(str, Enum):
    INCOME = "income"
    EXPENSE = "expense"

# --- Valid Categories ---
VALID_CATEGORIES = [
    "salary", "freelance", "investment", "bonus", "other_income",
    "food", "rent", "utilities", "transport", "healthcare",
    "entertainment", "education", "shopping", "travel", "other_expense",
]
