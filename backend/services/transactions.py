from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.models import Transaction
from backend.schemas import (
    TransactionCreate,
    TransactionResponse,
    TransactionResult,
    TransactionBatchResult,
)


class IdempotencyConflictError(Exception):
    pass


def transaction_matches(
    existing: Transaction,
    incoming: TransactionCreate,
) -> bool:

    return (
        existing.user_id == incoming.user_id
        and existing.account_id == incoming.account_id
        and existing.category_id == incoming.category_id
        and existing.external_id == incoming.external_id
        and existing.amount_minor == incoming.amount_minor
        and existing.type == incoming.type
        and existing.description == incoming.description
        and existing.occurred_at == incoming.occurred_at
    )


def ingest_transaction(
    db: Session,
    transaction: TransactionCreate,
) -> TransactionResult:

    statement = (
        insert(Transaction)
        .values(**transaction.model_dump())
        .on_conflict_do_nothing(
            constraint="uq_transaction_external_id"
        )
        .returning(Transaction)
    )

    inserted = db.execute(
        statement
    ).scalar_one_or_none()

    if inserted is not None:

        return TransactionResult(
            transaction=TransactionResponse.model_validate(
                inserted
            ),
            created=True,
        )

    existing = db.execute(
        select(Transaction).where(
            Transaction.account_id
            == transaction.account_id,

            Transaction.external_id
            == transaction.external_id,
        )
    ).scalar_one()

    if not transaction_matches(
        existing,
        transaction,
    ):
        raise IdempotencyConflictError(
            "Transaction identifier already exists "
            "with different financial data."
        )

    return TransactionResult(
        transaction=TransactionResponse.model_validate(
            existing
        ),
        created=False,
    )


def ingest_batch(
    db: Session,
    transactions: list[TransactionCreate],
) -> TransactionBatchResult:

    inserted = 0
    duplicates = 0

    ordered_transactions = sorted(
        transactions,
        key=lambda transaction: (
            str(transaction.account_id),
            transaction.external_id,
        ),
    )

    for transaction in ordered_transactions:

        result = ingest_transaction(
            db,
            transaction,
        )

        if result.created:
            inserted += 1
        else:
            duplicates += 1

    return TransactionBatchResult(
        received=len(transactions),
        inserted=inserted,
        duplicates=duplicates,
    )