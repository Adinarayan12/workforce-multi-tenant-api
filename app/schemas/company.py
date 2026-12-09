from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.user import UserResponse

class CompanyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Acme Corp"])
    workspace_code: str = Field(
        ...,
        min_length=3,
        max_length=30,
        pattern=r"^[a-z0-9_]+$",
        examples=["acme"],
    )
    admin_full_name: str = Field(..., min_length=2, max_length=100, examples=["Adi"])
    admin_email: EmailStr = Field(..., examples=["adi@makkachi.com"])
    admin_password: str = Field(..., min_length=8, max_length=100, examples=["StrongPass123"])
class CompanyResponse(BaseModel):
    id: int
    name: str
    workspace_code: str
    schema_name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
    
class CompanyRegisterResponse(BaseModel):
    company: CompanyResponse
    admin: UserResponse