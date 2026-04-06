# Explanation of the below code
"""
Request comes in (register / login / user actions)
      ↓
FastAPI router (/api/auth) receives the request
      ↓
Dependencies are injected:
      • Database session (get_session)
      • Authentication (get_current_user / require_admin / require_viewer)
      ↓
For REGISTER:
      • Validate input using UserRegister schema
      • Check if username/email already exists
      • Hash password securely
      • Store user in database
      ↓
For LOGIN:
      • Read form data (username + password)
      • Fetch user from database
      • Verify password (hashed vs input)
      • Check if account is active
      • Generate JWT token (access_token)
      ↓
Token is returned to client (Bearer authentication)
      ↓
For PROTECTED ROUTES:
      • Token is sent in Authorization header
      • get_current_user decodes token
      • Role-based checks applied (viewer / admin)
      ↓
For /me:
      • Return current logged-in user details
      ↓
For ADMIN ROUTES:
      • require_admin ensures only admin can access
      • Fetch users from database
      • Update roles or deactivate users
      ↓
Database operations:
      • session.add()
      • session.commit()
      • session.refresh()
      ↓
Response schemas format output (UserResponse / TokenResponse)
      ↓
Final response sent back to client
"""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select

from app.database import get_session
from app.models.database_models import User
from app.schemas.request_schemas import (
    UserRegister, TokenResponse, UserResponse, UserUpdateRole
)
from app.core.security import (
    hash_password, verify_password, create_access_token,
    get_current_user, require_admin, require_viewer
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
)
def register(payload: UserRegister, session: Session = Depends(get_session)):
    """
    Register a new user account.
    - **username**: 3–50 chars, alphanumeric + underscores
    - **password**: minimum 8 characters
    - **role**: viewer (default) | analyst | admin
    """
    # Check uniqueness
    if session.exec(select(User).where(User.username == payload.username)).first():
        raise HTTPException(status_code=400, detail="Username already taken.")
    if session.exec(select(User).where(User.email == payload.email)).first():
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        username=payload.username,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login and obtain JWT token",
)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session),
):
    """
    Authenticate using **username** and **password** (OAuth2 form).
    Returns a Bearer JWT token.
    """
    user = session.exec(select(User).where(User.username == form_data.username)).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")

    token = create_access_token({"sub": user.username, "role": user.role})
    return TokenResponse(access_token=token, role=user.role, username=user.username)


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user",
)
def get_me(current_user: User = Depends(require_viewer)):
    """Returns the profile of the currently authenticated user."""
    return current_user


@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="[Admin] List all users",
)
def list_users(
    session: Session = Depends(get_session),
    _: User = Depends(require_admin),
):
    """**Admin only** – returns all registered users."""
    return session.exec(select(User)).all()


@router.patch(
    "/users/{user_id}/role",
    response_model=UserResponse,
    summary="[Admin] Update a user's role",
)
def update_user_role(
    user_id: int,
    payload: UserUpdateRole,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_admin),
):
    """**Admin only** – promote or demote a user's role."""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Admins cannot change their own role.")

    user.role = payload.role
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.patch(
    "/users/{user_id}/deactivate",
    response_model=UserResponse,
    summary="[Admin] Deactivate a user account",
)
def deactivate_user(
    user_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(require_admin),
):
    """**Admin only** – deactivates a user account (soft delete)."""
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found.")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account.")

    user.is_active = False
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
