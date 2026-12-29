from __future__ import annotations

import re
from datetime import date

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import StrictModel

PASSWORD_RULE = "Password must be at least 10 characters and include upper and lower case letters, a number and a symbol."


def validate_password_strength(v: str) -> str:
    if (
        len(v) < 10
        or not re.search(r"[A-Z]", v)
        or not re.search(r"[a-z]", v)
        or not re.search(r"\d", v)
        or not re.search(r"[^A-Za-z0-9]", v)
    ):
        raise ValueError(PASSWORD_RULE)
    return v


class RegisterRequest(StrictModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    date_of_birth: date
    address: str = Field(min_length=5, max_length=250)
    city: str = Field(min_length=2, max_length=80)
    country: str = Field(default="IN", min_length=2, max_length=2)
    occupation: str = Field(min_length=2, max_length=80)
    annual_income: float = Field(ge=0, le=1_000_000_000)
    account_type: str = Field(default="SAVINGS", pattern="^(SAVINGS|CURRENT)$")
    password: str

    _pw = field_validator("password")(classmethod(lambda cls, v: validate_password_strength(v)))

    @field_validator("date_of_birth")
    @classmethod
    def _adult(cls, v: date) -> date:
        today = date.today()
        age = today.year - v.year - ((today.month, today.day) < (v.month, v.day))
        if age < 18:
            raise ValueError("Customers must be at least 18 years old.")
        if age > 120:
            raise ValueError("Please enter a valid date of birth.")
        return v

    @field_validator("country")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(StrictModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: str
    user: dict


class ForgotPasswordRequest(StrictModel):
    email: EmailStr


class ResetPasswordRequest(StrictModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str

    _pw = field_validator("new_password")(classmethod(lambda cls, v: validate_password_strength(v)))


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1)
    new_password: str

    _pw = field_validator("new_password")(classmethod(lambda cls, v: validate_password_strength(v)))
