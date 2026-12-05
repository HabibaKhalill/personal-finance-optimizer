from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal

from backend.services.bulk_ingestion import (
    ingest_bulk,
)

from backend.services.transactions import (
    IdempotencyConflictError,
)

from test_transactions import (
    test_data,
    make_transaction,
    count_transactions,
)


def test_bulk_insertion(test_data):

    transactions = [
        make_transaction(test_data)
        for _ in range(1000)
    ]

    with SessionLocal.begin() as db:

        result = ingest_bulk(db, transactions)

    assert result.received == 1000
    assert result.inserted == 1000
    assert result.duplicates == 0

    assert count_transactions(test_data) == 1000


def test_bulk_replay(test_data):

    transactions = [
        make_transaction(test_data)
        for _ in range(100)
    ]

    with SessionLocal.begin() as db:

        ingest_bulk(db, transactions)

    with SessionLocal.begin() as db:

        result = ingest_bulk(db, transactions)

    assert result.inserted == 0
    assert result.duplicates == 100

    assert count_transactions(test_data) == 100


def test_bulk_internal_duplicates(test_data):

    transaction = make_transaction(test_data)

    with SessionLocal.begin() as db:

        result = ingest_bulk(
            db,
            [transaction] * 100,
        )

    assert result.received == 100
    assert result.inserted == 1
    assert result.duplicates == 99

    assert count_transactions(test_data) == 1


def test_bulk_mixed_transactions(test_data):

    existing = [
        make_transaction(test_data)
        for _ in range(50)
    ]

    new = [
        make_transaction(test_data)
        for _ in range(50)
    ]

    with SessionLocal.begin() as db:

        ingest_bulk(db, existing)

    with SessionLocal.begin() as db:

        result = ingest_bulk(
            db,
            existing + new,
        )

    assert result.received == 100
    assert result.inserted == 50
    assert result.duplicates == 50

    assert count_transactions(test_data) == 100


def test_bulk_internal_conflict(test_data):

    transaction = make_transaction(test_data)

    conflicting = transaction.model_copy(
        update={"amount_minor": 9999}
    )

    with pytest.raises(IdempotencyConflictError):

        with SessionLocal.begin() as db:

            ingest_bulk(
                db,
                [transaction, conflicting],
            )

    assert count_transactions(test_data) == 0


def test_bulk_existing_conflict_rollback(test_data):

    existing = make_transaction(test_data)

    with SessionLocal.begin() as db:

        ingest_bulk(db, [existing])

    conflicting = existing.model_copy(
        update={"amount_minor": 9999}
    )

    new = [
        make_transaction(test_data)
        for _ in range(100)
    ]

    with pytest.raises(IdempotencyConflictError):

        with SessionLocal.begin() as db:

            ingest_bulk(
                db,
                new + [conflicting],
            )

    assert count_transactions(test_data) == 1


def test_bulk_invalid_foreign_key(test_data):

    valid = make_transaction(test_data)

    invalid = make_transaction(
        test_data,
        category_id=test_data["other_category_id"],
    )

    with pytest.raises(IntegrityError):

        with SessionLocal.begin() as db:

            ingest_bulk(
                db,
                [valid, invalid],
            )

    assert count_transactions(test_data) == 0


def test_bulk_empty_batch():

    with SessionLocal.begin() as db:

        result = ingest_bulk(db, [])

    assert result.received == 0
    assert result.inserted == 0
    assert result.duplicates == 0


def test_bulk_batch_limit(test_data):

    transaction = make_transaction(test_data)

    with pytest.raises(ValueError):

        with SessionLocal.begin() as db:

            ingest_bulk(
                db,
                [transaction] * 1001,
            )


def test_concurrent_bulk_ingestion(test_data):

    transactions = [
        make_transaction(test_data)
        for _ in range(100)
    ]

    workers = 10

    barrier = Barrier(workers)

    def worker(_):

        barrier.wait(timeout=30)

        with SessionLocal.begin() as db:

            result = ingest_bulk(
                db,
                transactions,
            )

            return result.inserted

    with ThreadPoolExecutor(
        max_workers=workers
    ) as executor:

        results = list(
            executor.map(worker, range(workers))
        )

    assert sum(results) == 100

    assert count_transactions(test_data) == 100