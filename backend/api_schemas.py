from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(
        min_length=1,
        max_length=150,
    )


class UserResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    name: str
    created_at: datetime


class AccountCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    user_id: UUID

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    currency: str = Field(
        pattern=r"^[A-Z]{3}$"
    )


class AccountResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    user_id: UUID
    name: str
    currency: str
    created_at: datetime


class CategoryCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    user_id: UUID

    name: str = Field(
        min_length=1,
        max_length=100,
    )

    type: Literal["income", "expense"]


class CategoryResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    user_id: UUID
    name: str
    type: str


class FinancialSummaryResponse(BaseModel):

    currency: str
    income_minor: int
    expenses_minor: int
    net_cash_flow_minor: int
    savings_rate_percent: float | None
    transaction_count: int


class CategoryBreakdownResponse(BaseModel):

    currency: str
    category_id: UUID
    category: str
    total_minor: int
    percentage: float
    transaction_count: int


class MonthlyCashFlowResponse(BaseModel):

    month: str
    currency: str
    income_minor: int
    expenses_minor: int
    net_cash_flow_minor: int
    transaction_count: int