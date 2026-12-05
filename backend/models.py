from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    String,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    CheckConstraint,
    Index,
    Uuid,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    currency: Mapped[str] = mapped_column(
        String(3), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "id", "user_id",
            name="uq_account_owner"
        ),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="ck_account_currency"
        ),
    )


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    type: Mapped[str] = mapped_column(
        String(10), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id", "name", "type",
            name="uq_user_category"
        ),
        UniqueConstraint(
            "id", "user_id", "type",
            name="uq_category_owner_type"
        ),
        CheckConstraint(
            "type IN ('income', 'expense')",
            name="ck_category_type"
        ),
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid, nullable=False
    )

    account_id: Mapped[UUID] = mapped_column(
        Uuid, nullable=False
    )

    category_id: Mapped[UUID] = mapped_column(
        Uuid, nullable=False
    )

    external_id: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    amount_minor: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    type: Mapped[str] = mapped_column(
        String(10), nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["account_id", "user_id"],
            ["accounts.id", "accounts.user_id"],
            name="fk_transaction_account_owner"
        ),

        ForeignKeyConstraint(
            ["category_id", "user_id", "type"],
            ["categories.id", "categories.user_id",
             "categories.type"],
            name="fk_transaction_category_owner_type"
        ),

        UniqueConstraint(
            "account_id", "external_id",
            name="uq_transaction_external_id"
        ),

        CheckConstraint(
            "amount_minor > 0",
            name="ck_transaction_positive_amount"
        ),

        CheckConstraint(
            "type IN ('income', 'expense')",
            name="ck_transaction_type"
        ),

        CheckConstraint(
            "length(trim(external_id)) > 0",
            name="ck_transaction_external_id"
        ),

        Index(
            "ix_transactions_account_date",
            "account_id", "occurred_at"
        ),

        Index(
            "ix_transactions_user_date",
            "user_id", "occurred_at"
        ),

        Index(
            "ix_transactions_category_date",
            "category_id", "occurred_at"
        ),
    )