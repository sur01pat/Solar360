from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProjectCreate(BaseModel):
    customer_id: UUID
    project_manager_id: UUID | None = None
    project_number: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    start_date: date | None = None
    target_completion_date: date | None = None
    milestone_template: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    project_manager_id: UUID | None = None
    status: str | None = None
    start_date: date | None = None
    target_completion_date: date | None = None
    actual_completion_date: date | None = None


class MilestoneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    sequence: int = Field(default=1, ge=1)
    is_mandatory: bool = True
    due_date: date | None = None


class MilestoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    sequence: int | None = Field(default=None, ge=1)
    is_mandatory: bool | None = None
    status: str | None = None
    due_date: date | None = None


class ProjectTaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    assigned_to_user_id: UUID | None = None
    due_date: date | None = None


class ProjectTaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    assigned_to_user_id: UUID | None = None
    status: str | None = None
    due_date: date | None = None


class ProjectTaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    milestone_id: UUID
    title: str
    description: str | None
    assigned_to_user_id: UUID | None
    status: str
    due_date: date | None
    completed_at: datetime | None


class MilestoneResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    sequence: int
    is_mandatory: bool
    status: str
    due_date: date | None
    completed_at: datetime | None
    tasks: list[ProjectTaskResponse] = Field(default_factory=list)


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    project_manager_id: UUID | None
    project_number: str
    name: str
    description: str | None
    status: str
    start_date: date | None
    target_completion_date: date | None
    actual_completion_date: date | None
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(ProjectResponse):
    percent_complete: float = 0


class ProjectDetailResponse(ProjectResponse):
    percent_complete: float = 0
    milestones: list[MilestoneResponse] = Field(default_factory=list)
