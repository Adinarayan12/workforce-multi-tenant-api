import secrets
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.models.project import Project
from app.models.task import Task  # noqa: F401

from app.core.database import TenantBase, get_db
from app.core.security import hash_password
from app.models.company import Company
from app.models.user import User
from app.schemas.company import CompanyCreate, CompanyRegisterResponse

router = APIRouter(prefix="/companies", tags=["Companies"])

@router.post("", response_model=CompanyRegisterResponse, status_code=status.HTTP_201_CREATED)
def register_company(payload: CompanyCreate, db: Session = Depends(get_db)):
    final_code = None
    for _ in range(10):
        suffix = secrets.randbelow(9000) + 1000  
        candidate = f"{payload.workspace_code}-{suffix}"
        existing = db.scalar(
            select(Company).where(Company.workspace_code == candidate)
        )
        if not existing:
            final_code = candidate
            break

    if not final_code:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not generate a unique workspace code. Please try again.",
        )

    schema_name = f"tenant_{final_code.replace('-', '_')}"
    new_company = Company(
        name=payload.name,
        workspace_code=final_code,
        schema_name=schema_name,
    )
    db.add(new_company)
    db.execute(text(f'CREATE SCHEMA "{schema_name}"'))

    db.execute(text(f'SET search_path TO "{schema_name}"'))
    conn = db.connection()
    TenantBase.metadata.create_all(bind=conn)
    

    admin_user = User(
        full_name=payload.admin_full_name,
        email=payload.admin_email.lower(),
        hashed_password=hash_password(payload.admin_password),
        role="admin",
    )
    db.add(admin_user) #stages the row to be added to the database but does not commit it yet. It is in a pending state.
    db.flush()
    
    db.execute(text("SET search_path TO public"))
    db.commit()  #everything upto this point is just lined up int he waiting room and this line saves everythign to it.
    db.refresh(new_company)

    db.execute(text(f'SET search_path TO "{schema_name}"'))
    db.refresh(admin_user)
    db.execute(text("SET search_path TO public"))

    return {"company": new_company, "admin": admin_user}