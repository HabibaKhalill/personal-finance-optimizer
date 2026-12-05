from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest

from backend.database import SessionLocal
from backend.models import Account, Category

from backend.services.bulk_ingestion import ingest_bulk

from backend.services.analytics import (
    get_financial_summary,
    get_category_breakdown,
    get_monthly_cash_flow,
)

from test_transactions import (
    test_data,
    make_transaction,
)


START = datetime(
    2026, 1, 1,
    tzinfo=timezone.utc,
)

END = datetime(
    2026, 4, 1,
    tzinfo=timezone.utc,
)


def store_transactions(transactions):

    with SessionLocal.begin() as db:

        ingest_bulk(db, transactions)


def make_income(test_data, amount, date=START):

    return make_transaction(
        test_data,
        category_id=test_data["income_category_id"],
        type="income",
        amount_minor=amount,
        occurred_at=date,
    )


def make_expense(test_data, amount, date=START, **overrides):

    data = {
        "amount_minor": amount,
        "occurred_at": date,
    }

    data.update(overrides)

    return make_transaction(
        test_data,
        **data,
    )


def test_financial_summary(test_data):

    store_transactions([
        make_income(test_data, 250000),
        make_expense(test_data, 100000),
        make_expense(test_data, 75000),
    ])

    with SessionLocal() as db:

        results = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert len(results) == 1

    summary = results[0]

    assert summary["currency"] == "GBP"
    assert summary["income_minor"] == 250000
    assert summary["expenses_minor"] == 175000
    assert summary["net_cash_flow_minor"] == 75000
    assert summary["savings_rate_percent"] == 30.0
    assert summary["transaction_count"] == 3


def test_negative_cash_flow(test_data):

    store_transactions([
        make_income(test_data, 100000),
        make_expense(test_data, 150000),
    ])

    with SessionLocal() as db:

        summary = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )[0]

    assert summary["net_cash_flow_minor"] == -50000
    assert summary["savings_rate_percent"] == -50.0


def test_zero_income(test_data):

    store_transactions([
        make_expense(test_data, 50000),
    ])

    with SessionLocal() as db:

        summary = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )[0]

    assert summary["income_minor"] == 0
    assert summary["expenses_minor"] == 50000
    assert summary["net_cash_flow_minor"] == -50000
    assert summary["savings_rate_percent"] is None


def test_empty_financial_summary(test_data):

    with SessionLocal() as db:

        results = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert results == []


def test_date_range_boundaries(test_data):

    store_transactions([
        make_expense(
            test_data,
            1000,
            START - timedelta(seconds=1),
        ),
        make_expense(
            test_data,
            2000,
            START,
        ),
        make_expense(
            test_data,
            3000,
            END - timedelta(seconds=1),
        ),
        make_expense(
            test_data,
            4000,
            END,
        ),
    ])

    with SessionLocal() as db:

        summary = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )[0]

    assert summary["expenses_minor"] == 5000
    assert summary["transaction_count"] == 2


def test_user_isolation(test_data):

    store_transactions([
        make_expense(test_data, 5000),

        make_expense(
            test_data,
            999999,
            user_id=test_data["other_user_id"],
            account_id=test_data["other_account_id"],
            category_id=test_data["other_category_id"],
        ),
    ])

    with SessionLocal() as db:

        summary = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )[0]

        categories = get_category_breakdown(
            db,
            test_data["user_id"],
            START,
            END,
        )

        monthly = get_monthly_cash_flow(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert summary["expenses_minor"] == 5000
    assert summary["transaction_count"] == 1
    assert len(categories) == 1
    assert categories[0]["total_minor"] == 5000
    assert len(monthly) == 1
    assert monthly[0]["expenses_minor"] == 5000


def test_multiple_currencies(test_data):

    usd_account_id = uuid4()

    with SessionLocal.begin() as db:

        db.add(
            Account(
                id=usd_account_id,
                user_id=test_data["user_id"],
                name="USD Account",
                currency="USD",
            )
        )

    store_transactions([
        make_expense(test_data, 5000),

        make_expense(
            test_data,
            10000,
            account_id=usd_account_id,
        ),
    ])

    with SessionLocal() as db:

        results = get_financial_summary(
            db,
            test_data["user_id"],
            START,
            END,
        )

        breakdown = get_category_breakdown(
            db,
            test_data["user_id"],
            START,
            END,
        )

        monthly = get_monthly_cash_flow(
            db,
            test_data["user_id"],
            START,
            END,
        )

    summaries = {
        row["currency"]: row
        for row in results
    }

    assert len(summaries) == 2

    assert summaries["GBP"]["expenses_minor"] == 5000
    assert summaries["USD"]["expenses_minor"] == 10000

    assert len(breakdown) == 2

    assert all(
        row["percentage"] == 100.0
        for row in breakdown
    )

    assert len(monthly) == 2


def test_category_breakdown(test_data):

    housing_id = uuid4()

    with SessionLocal.begin() as db:

        db.add(
            Category(
                id=housing_id,
                user_id=test_data["user_id"],
                name="Housing",
                type="expense",
            )
        )

    store_transactions([
        make_income(test_data, 250000),

        make_expense(test_data, 20000),
        make_expense(test_data, 10000),

        make_expense(
            test_data,
            70000,
            category_id=housing_id,
        ),
    ])

    with SessionLocal() as db:

        results = get_category_breakdown(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert len(results) == 2

    categories = {
        row["category"]: row
        for row in results
    }

    assert categories["Housing"]["total_minor"] == 70000
    assert categories["Housing"]["percentage"] == 70.0

    assert categories["Groceries"]["total_minor"] == 30000
    assert categories["Groceries"]["percentage"] == 30.0

    assert categories["Groceries"]["transaction_count"] == 2

    assert results[0]["category"] == "Housing"


def test_monthly_cash_flow(test_data):

    february = datetime(
        2026, 2, 1,
        tzinfo=timezone.utc,
    )

    march = datetime(
        2026, 3, 1,
        tzinfo=timezone.utc,
    )

    store_transactions([
        make_income(test_data, 200000, START),
        make_expense(test_data, 150000, START),

        make_income(test_data, 220000, february),
        make_expense(test_data, 160000, february),

        make_income(test_data, 250000, march),
        make_expense(test_data, 175000, march),
    ])

    with SessionLocal() as db:

        results = get_monthly_cash_flow(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert len(results) == 3

    assert results[0]["month"] == "2026-01"
    assert results[0]["net_cash_flow_minor"] == 50000

    assert results[1]["month"] == "2026-02"
    assert results[1]["net_cash_flow_minor"] == 60000

    assert results[2]["month"] == "2026-03"
    assert results[2]["net_cash_flow_minor"] == 75000


def test_monthly_timezone_boundary(test_data):

    local_timezone = timezone(
        timedelta(hours=2)
    )

    local_date = datetime(
        2026, 2, 1, 0, 30,
        tzinfo=local_timezone,
    )

    store_transactions([
        make_expense(
            test_data,
            5000,
            local_date,
        )
    ])

    with SessionLocal() as db:

        results = get_monthly_cash_flow(
            db,
            test_data["user_id"],
            START,
            END,
        )

    assert len(results) == 1
    assert results[0]["month"] == "2026-01"
    assert results[0]["expenses_minor"] == 5000


@pytest.mark.parametrize(
    "analytics_function",
    [
        get_financial_summary,
        get_category_breakdown,
        get_monthly_cash_flow,
    ],
)
def test_invalid_date_range(
    test_data,
    analytics_function,
):

    with SessionLocal() as db:

        with pytest.raises(ValueError):

            analytics_function(
                db,
                test_data["user_id"],
                END,
                START,
            )


@pytest.mark.parametrize(
    "analytics_function",
    [
        get_financial_summary,
        get_category_breakdown,
        get_monthly_cash_flow,
    ],
)
def test_naive_datetime(
    test_data,
    analytics_function,
):

    naive_start = datetime(2026, 1, 1)

    with SessionLocal() as db:

        with pytest.raises(ValueError):

            analytics_function(
                db,
                test_data["user_id"],
                naive_start,
                END,
            )