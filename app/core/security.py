# Explanation of the below code
"""
Request comes in (login / protected API call)
      ↓
For LOGIN:
      • Password is hashed using bcrypt (hash_password)
      • Stored securely in database
      ↓
For LOGIN verification:
      • Input password is verified against hashed password (verify_password)
      ↓
If login is successful:
      • create_access_token() generates JWT token
      • Token contains:
            - sub (username)
            - role
            - exp (expiry time)
      ↓
Token is sent to client (Bearer token)
      ↓
For PROTECTED REQUESTS:
      • Client sends token in Authorization header
      ↓
OAuth2PasswordBearer extracts token automatically
      ↓
get_current_user() is triggered:
      • decode_token() verifies JWT signature
      • Checks if token is valid & not expired
      • Extracts username (sub)
      • Fetches user from database
      • Ensures user exists and is active
      ↓
Authenticated user object is returned
      ↓
RBAC (Role-Based Access Control) check runs:
      • require_role(min_role) compares user role with required role
      • Uses ROLE_HIERARCHY for comparison
      ↓
If role is insufficient → 403 Forbidden error
      ↓
If authorized → request proceeds to endpoint
      ↓
Final response sent back to client
"""
from datetime import datetime, timedelta
from typing import Optional
from functools import wraps

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlmodel import Session, select

from app.core.config import SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, Role, ROLE_HIERARCHY
from app.database import get_session
from app.models.database_models import User

# ── Crypto & OAuth2 ──────────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ── Password Helpers ─────────────────────────────────────────────────────────
def hash_password(plain: str) -> str:
    # bcrypt has a 72-byte limit; truncate safely
    return pwd_context.hash(plain[:72])


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain[:72], hashed)


# ── JWT Helpers ──────────────────────────────────────────────────────────────
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── Current User Dependency ──────────────────────────────────────────────────
def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: Session = Depends(get_session),
) -> User:
    payload = decode_token(token)
    username: Optional[str] = payload.get("sub")
    if not username:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject.")

    user = session.exec(select(User).where(User.username == username)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")
    return user


# ── RBAC Role Checkers (Dependency Factories) ─────────────────────────────────
def require_role(minimum_role: Role):
    """
    Returns a FastAPI dependency that enforces a minimum role tier.
    Usage: Depends(require_role(Role.ANALYST))
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_level = ROLE_HIERARCHY.get(current_user.role, -1)
        required_level = ROLE_HIERARCHY.get(minimum_role, 999)
        if user_level < required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied. Required role: '{minimum_role.value}' or higher. "
                    f"Your role: '{current_user.role.value}'."
                ),
            )
        return current_user
    return role_checker


# ── Convenience Dependency Aliases ───────────────────────────────────────────
require_viewer  = require_role(Role.VIEWER)    # Any authenticated user
require_analyst = require_role(Role.ANALYST)   # Analyst or Admin
require_admin   = require_role(Role.ADMIN)     # Admin only
