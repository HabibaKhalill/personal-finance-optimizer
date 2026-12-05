from datetime import datetime, timezone
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient

from backend.main import app

from backend.database import SessionLocal

from backend.models import Account

from backend.services.transactions import (
    ingest_transaction,
)

from backend.services.financial_profiles import (
    derive_financial_profile,
)

from test_transactions import (
    test_data,
    make_transaction,
)


ENDPOINT = "/api/v1/optimization/personalized"


@pytest.fixture
def client():

    with TestClient(app) as test_client:

        yield test_client


def previous_month(months_ago):

    now = datetime.now(timezone.utc)

    index = (
        now.year * 12
        + now.month
        - 1
        - months_ago
    )

    year, month = divmod(index, 12)

    return datetime(
        year,
        month + 1,
        15,
        tzinfo=timezone.utc,
    )


@pytest.fixture
def financial_history(test_data):

    with SessionLocal.begin() as db:

        for month in range(1, 4):

            income = make_transaction(
                test_data,
                category_id=test_data[
                    "income_category_id"
                ],
                amount_minor=150000,
                type="income",
                occurred_at=previous_month(month),
                description="Monthly salary",
            )

            expense = make_transaction(
                test_data,
                amount_minor=100000,
                occurred_at=previous_month(month),
                description="Monthly expenses",
            )

            ingest_transaction(db, income)
            ingest_transaction(db, expense)

    return test_data


@pytest.fixture
def payload(financial_history):

    return {
        "user_id": str(
            financial_history["user_id"]
        ),
        "currency": "GBP",
        "lookback_months": 3,
        "monthly_savings": 20000,
        "current_balance": 0,
        "months": 6,
        "wishlist": [
            {
                "name": "Laptop",
                "price": 80000,
                "priority": 5,
                "deadline": 4,
            },
            {
                "name": "Headphones",
                "price": 10000,
                "priority": 3,
                "deadline": 2,
            },
        ],
    }


def test_derived_financial_profile(
    financial_history,
):

    with SessionLocal() as db:

        result = derive_financial_profile(
            db=db,
            user_id=financial_history["user_id"],
            currency="GBP",
            lookback_months=3,
            monthly_savings=20000,
            current_balance=0,
        )

    profile = result["profile"]

    assert profile.monthly_income == 150000
    assert profile.essential_expenses == 100000
    assert profile.monthly_savings == 20000
    assert profile.available_budget == 30000

    assert result["transaction_count"] == 6
    assert result["total_income_minor"] == 450000
    assert result["total_expenses_minor"] == 300000


def test_personalized_optimization(
    client,
    payload,
):

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    profile = result["financial_profile"]
    optimization = result["optimization"]

    assert profile["monthly_income"] == 150000
    assert profile["essential_expenses"] == 100000

    assert optimization["feasible"] is True
    assert optimization["purchased_items"] == 2
    assert optimization["total_cost_minor"] == 90000
    assert optimization["final_balance_minor"] == 90000

    assert (
        optimization["completion_rate_percent"]
        == 100
    )


def test_historical_period_metadata(
    client,
    payload,
):

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    period = response.json()["historical_period"]

    assert period["currency"] == "GBP"
    assert period["lookback_months"] == 3
    assert period["transaction_count"] == 6
    assert period["total_income_minor"] == 450000
    assert period["total_expenses_minor"] == 300000

    start = datetime.fromisoformat(
        period["start_date"]
    )

    end = datetime.fromisoformat(
        period["end_date"]
    )

    assert start.day == 1
    assert end.day == 1
    assert start < end


def test_current_month_excluded(
    client,
    payload,
    financial_history,
):

    with SessionLocal.begin() as db:

        transaction = make_transaction(
            financial_history,
            category_id=financial_history[
                "income_category_id"
            ],
            amount_minor=999999,
            type="income",
            occurred_at=datetime.now(timezone.utc),
        )

        ingest_transaction(db, transaction)

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert (
        result["financial_profile"]["monthly_income"]
        == 150000
    )

    assert (
        result["historical_period"]["transaction_count"]
        == 6
    )


def test_old_transactions_excluded(
    client,
    payload,
    financial_history,
):

    with SessionLocal.begin() as db:

        transaction = make_transaction(
            financial_history,
            amount_minor=999999,
            occurred_at=previous_month(4),
        )

        ingest_transaction(db, transaction)

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    assert (
        response.json()["financial_profile"][
            "essential_expenses"
        ]
        == 100000
    )


def test_user_isolation(
    client,
    payload,
    financial_history,
):

    with SessionLocal.begin() as db:

        transaction = make_transaction(
            financial_history,
            user_id=financial_history["other_user_id"],
            account_id=financial_history[
                "other_account_id"
            ],
            category_id=financial_history[
                "other_category_id"
            ],
            amount_minor=999999,
            occurred_at=previous_month(1),
        )

        ingest_transaction(db, transaction)

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    assert (
        response.json()["financial_profile"][
            "essential_expenses"
        ]
        == 100000
    )


def test_currency_isolation(
    client,
    payload,
    financial_history,
):

    account_id = uuid4()

    with SessionLocal.begin() as db:

        account = Account(
            id=account_id,
            user_id=financial_history["user_id"],
            name="USD Account",
            currency="USD",
        )

        db.add(account)
        db.flush()

        transaction = make_transaction(
            financial_history,
            account_id=account_id,
            amount_minor=999999,
            occurred_at=previous_month(1),
        )

        ingest_transaction(db, transaction)

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    assert (
        response.json()["financial_profile"][
            "essential_expenses"
        ]
        == 100000
    )


def test_unknown_user(client, payload):

    payload["user_id"] = str(uuid4())

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 404


def test_no_transaction_history(
    client,
    payload,
    financial_history,
):

    payload["user_id"] = str(
        financial_history["other_user_id"]
    )

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_unavailable_currency(client, payload):

    payload["currency"] = "EUR"

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_savings_constraint(client, payload):

    payload["monthly_savings"] = 50000

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    optimization = response.json()["optimization"]

    assert optimization["feasible"] is True
    assert optimization["purchased_items"] == 0
    assert optimization["total_cost_minor"] == 0


def test_initial_balance(client, payload):

    payload["current_balance"] = 100000

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    assert (
        response.json()["optimization"][
            "final_balance_minor"
        ]
        == 190000
    )


def test_negative_available_budget(
    client,
    payload,
):

    payload["monthly_savings"] = 60000

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    assert (
        response.json()["optimization"]["feasible"]
        is False
    )


def test_shorter_lookback(client, payload):

    payload["lookback_months"] = 1

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert (
        result["historical_period"]["transaction_count"]
        == 2
    )

    assert (
        result["financial_profile"]["monthly_income"]
        == 150000
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("lookback_months", 0),
        ("lookback_months", 13),
        ("monthly_savings", -100),
        ("current_balance", -100),
        ("months", 0),
        ("months", 13),
        ("currency", "gbp"),
    ],
)
def test_invalid_request(
    client,
    payload,
    field,
    value,
):

    payload[field] = value

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_invalid_wishlist_deadline(
    client,
    payload,
):

    payload["wishlist"][0]["deadline"] = 7

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_duplicate_wishlist_items(
    client,
    payload,
):

    payload["wishlist"].append(
        payload["wishlist"][0].copy()
    )

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_financial_constraints(
    client,
    payload,
):

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()["optimization"]

    assert result["feasible"] is True

    balance = payload["current_balance"]

    purchased = set()

    for month in result["schedule"]:

        balance += 30000

        for item in month["purchases"]:

            assert item["name"] not in purchased

            purchased.add(item["name"])

            assert month["month"] <= item["deadline"]

            balance -= item["price_minor"]

        assert balance >= 0

        assert (
            month["remaining_balance_minor"]
            == balance
        )

    assert result["final_balance_minor"] == balance