from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    new_project = Project(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        created_by=admin.id,
    )
    db.add(new_project)
    db.commit()
    db.refresh(new_project)

    return new_project


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    status_filter: Literal["active", "archived"] | None = Query(
        default=None, alias="status"
    ),
    search: str | None = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Project).order_by(Project.id)

    if status_filter is not None:
        query = query.where(Project.status == status_filter)

    if search and search.strip():
        query = query.where(Project.name.ilike(f"%{search.strip()}%"))

    query = query.limit(limit).offset(offset)
    return db.scalars(query).all()

@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    project = db.scalar(select(Project).where(Project.id == project_id))
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)
    for field in ("name", "status"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{field}' cannot be null.",
            )

    for field, value in update_data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(project, field, value)

    db.commit()
    db.refresh(project)
    return project