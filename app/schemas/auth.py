from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    workspace_code: str = Field(..., examples=["vigneshnilayam-3834"])
    email: EmailStr = Field(..., examples=["adi@vigneshnilayam.com"])
    password: str = Field(..., min_length=8, examples=["jeenekeliyeekjagah"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"