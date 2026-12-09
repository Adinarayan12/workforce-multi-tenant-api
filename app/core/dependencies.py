import re
from collections.abc import Generator
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User

bearer_scheme = HTTPBearer()
TENANT_SCHEMA_PATTERN = re.compile(r"^tenant_[a-z0-9_]+$")

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Generator[User, None, None]:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(credentials.credentials)
    if not payload:
        raise unauthorized
    raw_user_id = payload.get("sub")
    schema_name = payload.get("schema")
    if not raw_user_id or not schema_name or not TENANT_SCHEMA_PATTERN.match(schema_name):
        raise unauthorized

    try:
        user_id = int(raw_user_id)
    except (TypeError, ValueError):
        raise unauthorized

    # Block 3: Switch into the tenant schema, load the user, and pause for the route
    try:
        db.execute(text(f'SET search_path TO "{schema_name}"'))
        user = db.scalar(select(User).where(User.id == user_id))
        if not user or not user.is_active:
            raise unauthorized

        yield user
    finally:
        # Block 4: Always reset search_path to public once the route finishes
        db.execute(text("SET search_path TO public"))

def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )
    return current_user