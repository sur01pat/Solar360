from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr

TenantRole = Literal[
    "tenant_admin",
    "sales",
    "survey_engineer",
    "design_engineer",
    "procurement",
    "project_manager",
    "technician",
    "read_only",
]


class UserInvite(BaseModel):
    email: EmailStr
    role: TenantRole


class UserRoleUpdate(BaseModel):
    role: TenantRole


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    role: str
    is_active: bool