from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import StrictModel

Amount = Field(gt=0, le=100_000_000, description="Amount in INR")


class _TxnBase(StrictModel):
    account_id: str
    amount: float = Amount
    description: str | None = Field(default=None, max_length=200)
    channel: Literal["WEB", "MOBILE", "BRANCH", "ATM"] = "WEB"
    location_city: str | None = Field(default=None, max_length=80)
    location_country: str = Field(default="IN", min_length=2, max_length=2)
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=64)

    @field_validator("amount")
    @classmethod
    def _two_dp(cls, v: float) -> float:
        if round(v, 2) != v:
            raise ValueError("Amount can have at most 2 decimal places.")
        return v

    @field_validator("location_country")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class DepositRequest(_TxnBase):
    pass


class WithdrawalRequest(_TxnBase):
    pass


class TransferRequest(_TxnBase):
    to_account_number: str = Field(pattern=r"^[0-9]{12}$")
    save_beneficiary: bool = False
    beneficiary_nickname: str | None = Field(default=None, max_length=50)


class PaymentRequest(_TxnBase):
    payee_name: str = Field(min_length=2, max_length=100)
    payee_category: Literal["UTILITIES", "TELECOM", "INSURANCE", "CREDIT_CARD", "EDUCATION", "MERCHANT", "GOVERNMENT", "OTHER"]
    payee_reference: str = Field(min_length=3, max_length=50, description="Biller account / consumer number")


class BeneficiaryCreate(StrictModel):
    account_number: str = Field(pattern=r"^[0-9]{12}$")
    nickname: str = Field(min_length=1, max_length=50)


class OpenAccountRequest(StrictModel):
    account_type: Literal["SAVINGS", "CURRENT"]


class ProfileUpdate(StrictModel):
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9]{10,15}$")
    address: str | None = Field(default=None, min_length=5, max_length=250)
    city: str | None = Field(default=None, min_length=2, max_length=80)
    occupation: str | None = Field(default=None, min_length=2, max_length=80)
    notification_preferences: dict[str, bool] | None = None


class AccountStatusUpdate(StrictModel):
    status: Literal["ACTIVE", "FROZEN"]
    reason: str = Field(min_length=5, max_length=500)


class CustomerRiskUpdate(StrictModel):
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    reason: str = Field(min_length=5, max_length=500)


class HoldDecision(StrictModel):
    decision: Literal["RELEASE", "REJECT"]
    reason: str = Field(min_length=5, max_length=500)
