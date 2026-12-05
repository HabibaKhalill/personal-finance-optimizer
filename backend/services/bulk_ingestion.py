from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.models import Transaction

from backend.schemas import (
    TransactionCreate,
    TransactionBatchResult,
)

from backend.services.transactions import (
    transaction_matches,
    IdempotencyConflictError,
)


MAX_BATCH_SIZE = 1000


def ingest_bulk(
    db: Session,
    transactions: list[TransactionCreate],
) -> TransactionBatchResult:

    received = len(transactions)

    if received == 0:
        return TransactionBatchResult(
            received=0,
            inserted=0,
            duplicates=0,
        )

    if received > MAX_BATCH_SIZE:
        raise ValueError(
            f"Maximum batch size is {MAX_BATCH_SIZE}"
        )

    unique_transactions = {}

    for transaction in transactions:

        key = (
            transaction.account_id,
            transaction.external_id,
        )

        existing = unique_transactions.get(key)

        if existing is not None:

            if existing.model_dump() != transaction.model_dump():

                raise IdempotencyConflictError(
                    "Conflicting transactions within batch."
                )

        else:

            unique_transactions[key] = transaction

    ordered_transactions = sorted(
        unique_transactions.values(),
        key=lambda transaction: (
            str(transaction.account_id),
            transaction.external_id,
        ),
    )

    records = [
        transaction.model_dump()
        for transaction in ordered_transactions
    ]

    statement = (
        insert(Transaction)
        .values(records)
        .on_conflict_do_nothing(
            constraint="uq_transaction_external_id"
        )
        .returning(
            Transaction.account_id,
            Transaction.external_id,
        )
    )

    inserted_rows = db.execute(statement).all()

    inserted_keys = {
        (row.account_id, row.external_id)
        for row in inserted_rows
    }

    skipped_keys = (
        set(unique_transactions.keys())
        - inserted_keys
    )

    if skipped_keys:

        existing_transactions = db.execute(
            select(Transaction).where(
                tuple_(
                    Transaction.account_id,
                    Transaction.external_id,
                ).in_(list(skipped_keys))
            )
        ).scalars().all()

        existing_by_key = {
            (
                transaction.account_id,
                transaction.external_id,
            ): transaction

            for transaction in existing_transactions
        }

        for key in skipped_keys:

            existing = existing_by_key.get(key)

            if existing is None:
                raise RuntimeError(
                    "Existing transaction could not be found."
                )

            incoming = unique_transactions[key]

            if not transaction_matches(
                existing,
                incoming,
            ):
                raise IdempotencyConflictError(
                    "Existing transaction contains "
                    "different financial data."
                )

    inserted = len(inserted_keys)

    return TransactionBatchResult(
        received=received,
        inserted=inserted,
        duplicates=received - inserted,
    )