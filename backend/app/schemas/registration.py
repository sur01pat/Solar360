import re
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegistrationRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    company_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    mobile: str = Field(min_length=9, max_length=20)

    @field_validator("full_name", "company_name")
    @classmethod
    def clean_text(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("This field is required")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("mobile")
    @classmethod
    def normalize_mobile(cls, value: str) -> str:
        value = re.sub(r"[\s()-]", "", value)
        if not re.fullmatch(r"\+[1-9]\d{7,14}", value):
            raise ValueError(
                "Enter mobile number in international format, "
                "e.g. +919876543210"
            )
        return value


class RegistrationResponse(BaseModel):
    registration_id: UUID
    message: str


class EmailVerificationRequest(BaseModel):
    registration_id: UUID
    code: str = Field(pattern=r"^\d{6}$")


class EmailVerificationResponse(BaseModel):
    message: str
    provisioning_status: str
    tenant_id: UUID
