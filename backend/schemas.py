from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    AwareDatetime,
)


class TransactionCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    user_id: UUID
    account_id: UUID
    category_id: UUID

    external_id: str = Field(
        min_length=1,
        max_length=150,
    )

    amount_minor: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True,
    )

    type: Literal["income", "expense"]

    description: str | None = Field(
        default=None,
        max_length=500,
    )

    occurred_at: AwareDatetime


class TransactionResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    user_id: UUID
    account_id: UUID
    category_id: UUID

    external_id: str
    amount_minor: int
    type: str
    description: str | None

    occurred_at: datetime
    created_at: datetime


class TransactionResult(BaseModel):
    transaction: TransactionResponse
    created: bool


class TransactionBatchCreate(BaseModel):
    transactions: list[TransactionCreate] = Field(
        min_length=1,
        max_length=1000,
    )


class TransactionBatchResult(BaseModel):
    received: int
    inserted: int
    duplicates: int