from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    email: str
    full_name: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None


class WorkspaceUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None

    @model_validator(mode="after")
    def require_change(self):
        if self.name is None and self.description is None:
            raise ValueError("Provide at least one of name or description")
        return self


class InviteRequest(BaseModel):
    email: EmailStr


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: Optional[str] = None
    assignee_id: Optional[int] = None
    priority: Literal["low", "medium", "high", "critical"] = "medium"
    deadline: Optional[datetime] = None


class TaskPatch(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = None
    assignee_id: Optional[int] = None
    priority: Optional[Literal["low", "medium", "high", "critical"]] = None
    deadline: Optional[datetime] = None


class TaskStatusUpdate(BaseModel):
    status: Literal["todo", "in_progress", "review", "done"]


class CommentCreate(BaseModel):
    body: str = Field(min_length=1)


class PaginatedComments(BaseModel):
    items: list[dict]
    total: int
    page: int
    page_size: int


class PaginatedTasks(BaseModel):
    items: list[dict]
    total: int
    page: int
    page_size: int
