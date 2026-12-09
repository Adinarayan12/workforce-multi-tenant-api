from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    project_id: int
    assigned_to_name: str | None = Field(default=None, max_length=120)
    priority: Literal["low", "medium", "high"] = "medium"


class TaskResponse(BaseModel):
    id: int
    title: str
    description: str | None
    status: Literal["todo", "in_progress", "done"]
    priority: Literal["low", "medium", "high"]
    project_id: int
    assigned_to: int | None
    created_by: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    status: Literal["todo", "in_progress", "done"] | None = None
    priority: Literal["low", "medium", "high"] | None = None
    assigned_to_name: str | None = Field(default=None, max_length=120)