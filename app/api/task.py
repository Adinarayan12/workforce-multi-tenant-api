from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, status
from app.core.database import get_db
from app.core.dependencies import get_current_user, require_admin
from app.models.project import Project
from app.models.task import Task
from app.models.user import User
from app.schemas.task import TaskCreate, TaskResponse,TaskUpdate

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    project = db.scalar(select(Project).where(Project.id == payload.project_id))
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    assigned_user_id: int | None = None
    if payload.assigned_to_name and payload.assigned_to_name.strip():
        clean_name = payload.assigned_to_name.strip()
        matches = db.scalars(
            select(User).where(
                func.lower(User.full_name) == clean_name.lower(),
                User.is_active.is_(True),
            )
        ).all()

        if not matches:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No active user found with name '{clean_name}'.",
            )
        if len(matches) > 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Multiple active users share the name '{clean_name}'.",
            )
        assigned_user_id = matches[0].id

    new_task = Task(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority,
        project_id=payload.project_id,
        assigned_to=assigned_user_id,
        created_by=admin.id,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return new_task


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    project_id: int | None = None,
    status_filter: Literal["todo", "in_progress", "done"] | None = Query(
        default=None, alias="status"
    ),
    priority: Literal["low", "medium", "high"] | None = None,
    assigned_to_name: str | None = None,
    search: str | None = Query(default=None, min_length=1, max_length=100),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Task).order_by(Task.id)

    # Row-level security stays enforced first regardless of query params
    if current_user.role != "admin":
        query = query.where(Task.assigned_to == current_user.id)

    if project_id is not None:
        query = query.where(Task.project_id == project_id)

    if status_filter is not None:
        query = query.where(Task.status == status_filter)

    if priority is not None:
        query = query.where(Task.priority == priority)

    if assigned_to_name and assigned_to_name.strip():
        clean_name = assigned_to_name.strip().lower()
        query = query.join(User, Task.assigned_to == User.id).where(
            func.lower(User.full_name) == clean_name
        )

    if search and search.strip():
        query = query.where(Task.title.ilike(f"%{search.strip()}%"))

    query = query.limit(limit).offset(offset)
    return db.scalars(query).all()

@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    task = db.scalar(select(Task).where(Task.id == task_id))
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )

    update_data = payload.model_dump(exclude_unset=True)

    # Object-level authorization for regular members
    if current_user.role != "admin":
        if task.assigned_to != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update tasks assigned to you.",
            )
        disallowed_fields = set(update_data.keys()) - {"status"}
        if disallowed_fields:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Members can only update task status.",
            )

    for field in ("title", "status", "priority"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"'{field}' cannot be null.",
            )

    if "assigned_to_name" in update_data:
        raw_name = update_data.pop("assigned_to_name")
        if raw_name is None or not raw_name.strip():
            task.assigned_to = None
        else:
            clean_name = raw_name.strip()
            matches = db.scalars(
                select(User).where(
                    func.lower(User.full_name) == clean_name.lower(),
                    User.is_active.is_(True),
                )
            ).all()
            if not matches:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"No active user found with name '{clean_name}'.",
                )
            if len(matches) > 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Multiple active users share the name '{clean_name}'.",
                )
            task.assigned_to = matches[0].id

    for field, value in update_data.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(task, field, value)

    db.commit()
    db.refresh(task)
    return task                                                              