from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from pydantic import ValidationError
from sqlalchemy import select, delete, func
from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal
from backend.models import (
    User,
    Account,
    Category,
    Transaction,
)

from backend.schemas import TransactionCreate

from backend.services.transactions import (
    ingest_transaction,
    ingest_batch,
    IdempotencyConflictError,
)


@pytest.fixture
def test_data():

    user_id = uuid4()
    other_user_id = uuid4()

    account_id = uuid4()
    other_account_id = uuid4()

    category_id = uuid4()
    other_category_id = uuid4()
    income_category_id = uuid4()

    user_ids = [user_id, other_user_id]

    with SessionLocal.begin() as db:

        db.add_all([
            User(
                id=user_id,
                name="Integration Test User",
            ),
            User(
                id=other_user_id,
                name="Other Test User",
            ),
        ])

        db.flush()

        db.add_all([
            Account(
                id=account_id,
                user_id=user_id,
                name="Test Account",
                currency="GBP",
            ),
            Account(
                id=other_account_id,
                user_id=other_user_id,
                name="Other Account",
                currency="GBP",
            ),
        ])

        db.add_all([
            Category(
                id=category_id,
                user_id=user_id,
                name="Groceries",
                type="expense",
            ),
            Category(
                id=other_category_id,
                user_id=other_user_id,
                name="Other Groceries",
                type="expense",
            ),
            Category(
                id=income_category_id,
                user_id=user_id,
                name="Salary",
                type="income",
            ),
        ])

    try:

        yield {
            "user_id": user_id,
            "account_id": account_id,
            "category_id": category_id,
            "other_user_id": other_user_id,
            "other_account_id": other_account_id,
            "other_category_id": other_category_id,
            "income_category_id": income_category_id,
        }

    finally:

        with SessionLocal.begin() as db:

            db.execute(
                delete(Transaction).where(
                    Transaction.user_id.in_(user_ids)
                )
            )

            db.execute(
                delete(Category).where(
                    Category.user_id.in_(user_ids)
                )
            )

            db.execute(
                delete(Account).where(
                    Account.user_id.in_(user_ids)
                )
            )

            db.execute(
                delete(User).where(
                    User.id.in_(user_ids)
                )
            )


def make_transaction(test_data, **overrides):

    data = {
        "user_id": test_data["user_id"],
        "account_id": test_data["account_id"],
        "category_id": test_data["category_id"],
        "external_id": str(uuid4()),
        "amount_minor": 5000,
        "type": "expense",
        "description": "Test groceries",
        "occurred_at": datetime.now(timezone.utc),
    }

    data.update(overrides)

    return TransactionCreate(**data)


def count_transactions(test_data):

    with SessionLocal() as db:

        return db.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(
                Transaction.account_id
                == test_data["account_id"]
            )
        )


def test_transaction_insertion(test_data):

    transaction = make_transaction(test_data)

    with SessionLocal.begin() as db:

        result = ingest_transaction(
            db,
            transaction,
        )

        assert result.created is True
        assert result.transaction.amount_minor == 5000

    assert count_transactions(test_data) == 1


def test_identical_transaction_replay(test_data):

    transaction = make_transaction(test_data)

    with SessionLocal.begin() as db:

        first = ingest_transaction(db, transaction)

    with SessionLocal.begin() as db:

        second = ingest_transaction(db, transaction)

    assert first.created is True
    assert second.created is False

    assert (
        first.transaction.id
        == second.transaction.id
    )

    assert count_transactions(test_data) == 1


def test_conflicting_transaction_replay(test_data):

    transaction = make_transaction(test_data)

    with SessionLocal.begin() as db:

        ingest_transaction(db, transaction)

    modified = transaction.model_copy(
        update={"amount_minor": 8000}
    )

    with pytest.raises(IdempotencyConflictError):

        with SessionLocal.begin() as db:

            ingest_transaction(db, modified)

    assert count_transactions(test_data) == 1


def test_batch_ingestion(test_data):

    transactions = [
        make_transaction(test_data)
        for _ in range(20)
    ]

    with SessionLocal.begin() as db:

        result = ingest_batch(db, transactions)

    assert result.received == 20
    assert result.inserted == 20
    assert result.duplicates == 0

    assert count_transactions(test_data) == 20


def test_batch_replay(test_data):

    transactions = [
        make_transaction(test_data)
        for _ in range(20)
    ]

    with SessionLocal.begin() as db:

        ingest_batch(db, transactions)

    with SessionLocal.begin() as db:

        result = ingest_batch(db, transactions)

    assert result.received == 20
    assert result.inserted == 0
    assert result.duplicates == 20

    assert count_transactions(test_data) == 20


def test_batch_atomic_rollback(test_data):

    existing = make_transaction(
        test_data,
        external_id="z-existing",
    )

    with SessionLocal.begin() as db:

        ingest_transaction(db, existing)

    new_transaction = make_transaction(
        test_data,
        external_id="a-new",
    )

    conflicting = existing.model_copy(
        update={"amount_minor": 9999}
    )

    with pytest.raises(IdempotencyConflictError):

        with SessionLocal.begin() as db:

            ingest_batch(
                db,
                [new_transaction, conflicting],
            )

    assert count_transactions(test_data) == 1


@pytest.mark.parametrize("amount", [-500, 0])
def test_invalid_amount(test_data, amount):

    with pytest.raises(ValidationError):

        make_transaction(
            test_data,
            amount_minor=amount,
        )


def test_invalid_transaction_type(test_data):

    with pytest.raises(ValidationError):

        make_transaction(
            test_data,
            type="invalid",
        )


def test_cross_user_account(test_data):

    transaction = make_transaction(
        test_data,
        account_id=test_data["other_account_id"],
    )

    with pytest.raises(IntegrityError):

        with SessionLocal.begin() as db:

            ingest_transaction(db, transaction)


def test_cross_user_category(test_data):

    transaction = make_transaction(
        test_data,
        category_id=test_data["other_category_id"],
    )

    with pytest.raises(IntegrityError):

        with SessionLocal.begin() as db:

            ingest_transaction(db, transaction)


def test_category_type_mismatch(test_data):

    transaction = make_transaction(
        test_data,
        category_id=test_data["income_category_id"],
        type="expense",
    )

    with pytest.raises(IntegrityError):

        with SessionLocal.begin() as db:

            ingest_transaction(db, transaction)


def test_concurrent_duplicate_ingestion(test_data):

    transaction = make_transaction(test_data)

    workers = 20
    barrier = Barrier(workers)

    def worker(_):

        barrier.wait(timeout=30)

        with SessionLocal.begin() as db:

            result = ingest_transaction(
                db,
                transaction,
            )

            return result.created

    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:

        results = list(
            executor.map(worker, range(workers))
        )

    assert sum(results) == 1
    assert results.count(False) == 19

    assert count_transactions(test_data) == 1