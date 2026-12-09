from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.security import create_access_token, verify_password
from app.models.company import Company
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    invalid_credentials = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid workspace code, email, or password.",
    )
    
    # 1. Find the company in public.companies to get its private schema_name
    company = db.scalar(
        select(Company).where(Company.workspace_code == payload.workspace_code.strip())
    )
    if not company:
        raise invalid_credentials

    # 2. Switch into that company's private schema and look up the user by email
    try:
        db.execute(text(f'SET search_path TO "{company.schema_name}"'))
        user = db.scalar(
            select(User).where(User.email == payload.email.lower())
        )
    finally:
        db.execute(text("SET search_path TO public"))

    # 3. Check that the user exists, is active, and matches the Argon2 password hash
    if not user or not user.is_active:
        raise invalid_credentials

    if not verify_password(payload.password, user.hashed_password):
        raise invalid_credentials

    # 4. Mint a tenant-scoped JWT carrying user ID, schema name, and role
    token = create_access_token(
        data={
            "sub": str(user.id),
            "schema": company.schema_name,
            "role": user.role,
        }
    )

    return TokenResponse(access_token=token)

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user