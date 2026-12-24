from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


OperatorRole = Literal["owner", "dispatcher", "viewer", "auditor"]


class OperatorCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=200)
    role: OperatorRole = "viewer"

    @model_validator(mode="after")
    def normalize(self):
        self.email = str(self.email).strip().lower()
        self.full_name = self.full_name.strip()
        if len(self.full_name) < 2:
            raise ValueError("Full name must contain at least two characters.")
        return self


class OperatorUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    password: str | None = Field(default=None, min_length=12, max_length=200)
    role: OperatorRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_change(self):
        if all(value is None for value in (self.full_name, self.password, self.role, self.is_active)):
            raise ValueError("Provide at least one field to update.")
        if self.full_name is not None:
            self.full_name = self.full_name.strip()
        return self


class OperatorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: OperatorRole
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None
