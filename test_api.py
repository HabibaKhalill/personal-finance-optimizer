from datetime import datetime, timezone
from uuid import uuid4

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import delete

from backend.main import app
from backend.database import SessionLocal

from backend.models import (
    User,
    Account,
    Category,
    Transaction,
)

from test_transactions import (
    test_data,
    make_transaction,
)


@pytest.fixture
def client():

    with TestClient(app) as test_client:

        yield test_client


def transaction_payload(test_data, **overrides):

    return make_transaction(
        test_data,
        **overrides,
    ).model_dump(mode="json")


def analytics_params(test_data):

    return {
        "user_id": str(test_data["user_id"]),
        "start_date": "2026-01-01T00:00:00Z",
        "end_date": "2027-01-01T00:00:00Z",
    }


def test_root(client):

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == (
        "Personal Finance and Purchase Optimization"
    )


def test_health(client):

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["database"] == "connected"


def test_openapi(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "/api/v1/transactions" in paths
    assert "/api/v1/transactions/batch" in paths
    assert "/api/v1/analytics/summary" in paths


def test_resource_creation(client):

    user_id = None

    try:

        response = client.post(
            "/api/v1/users",
            json={"name": "API Test User"},
        )

        assert response.status_code == 201

        from uuid import UUID

        user_id = UUID(response.json()["id"])

        response = client.post(
            "/api/v1/accounts",
            json={
                "user_id": str(user_id),
                "name": "Test Bank Account",
                "currency": "GBP",
            },
        )

        assert response.status_code == 201
        assert response.json()["currency"] == "GBP"

        response = client.post(
            "/api/v1/categories",
            json={
                "user_id": str(user_id),
                "name": "Groceries",
                "type": "expense",
            },
        )

        assert response.status_code == 201
        assert response.json()["type"] == "expense"

    finally:

        if user_id is not None:

            with SessionLocal.begin() as db:

                db.execute(
                    delete(Transaction).where(
                        Transaction.user_id == user_id
                    )
                )

                db.execute(
                    delete(Category).where(
                        Category.user_id == user_id
                    )
                )

                db.execute(
                    delete(Account).where(
                        Account.user_id == user_id
                    )
                )

                db.execute(
                    delete(User).where(
                        User.id == user_id
                    )
                )


def test_unknown_user(client):

    response = client.post(
        "/api/v1/accounts",
        json={
            "user_id": str(uuid4()),
            "name": "Unknown Account",
            "currency": "GBP",
        },
    )

    assert response.status_code == 404


def test_invalid_currency(client, test_data):

    response = client.post(
        "/api/v1/accounts",
        json={
            "user_id": str(test_data["user_id"]),
            "name": "Invalid Account",
            "currency": "gbp",
        },
    )

    assert response.status_code == 422


def test_create_transaction(client, test_data):

    payload = transaction_payload(test_data)

    response = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert response.status_code == 201
    assert response.json()["created"] is True

    assert (
        response.json()["transaction"]["amount_minor"]
        == payload["amount_minor"]
    )


def test_transaction_replay(client, test_data):

    payload = transaction_payload(test_data)

    first = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    second = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 200

    assert second.json()["created"] is False

    assert (
        first.json()["transaction"]["id"]
        == second.json()["transaction"]["id"]
    )


def test_transaction_conflict(client, test_data):

    payload = transaction_payload(test_data)

    first = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert first.status_code == 201

    payload["amount_minor"] += 1000

    second = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert second.status_code == 409


def test_invalid_transaction_amount(client, test_data):

    payload = transaction_payload(test_data)

    payload["amount_minor"] = -100

    response = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert response.status_code == 422


def test_cross_user_transaction(client, test_data):

    payload = transaction_payload(test_data)

    payload["account_id"] = str(
        test_data["other_account_id"]
    )

    response = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert response.status_code == 409


def test_batch_ingestion(client, test_data):

    transactions = [
        transaction_payload(test_data)
        for _ in range(100)
    ]

    response = client.post(
        "/api/v1/transactions/batch",
        json={"transactions": transactions},
    )

    assert response.status_code == 200

    assert response.json() == {
        "received": 100,
        "inserted": 100,
        "duplicates": 0,
    }


def test_batch_replay(client, test_data):

    transactions = [
        transaction_payload(test_data)
        for _ in range(100)
    ]

    payload = {"transactions": transactions}

    first = client.post(
        "/api/v1/transactions/batch",
        json=payload,
    )

    assert first.status_code == 200
    assert first.json()["inserted"] == 100

    second = client.post(
        "/api/v1/transactions/batch",
        json=payload,
    )

    assert second.status_code == 200

    assert second.json() == {
        "received": 100,
        "inserted": 0,
        "duplicates": 100,
    }


def test_batch_conflict_rollback(client, test_data):

    original = transaction_payload(test_data)

    response = client.post(
        "/api/v1/transactions",
        json=original,
    )

    assert response.status_code == 201

    conflict = original.copy()
    conflict["amount_minor"] += 1000

    transactions = [
        transaction_payload(test_data)
        for _ in range(20)
    ]

    transactions.append(conflict)

    response = client.post(
        "/api/v1/transactions/batch",
        json={"transactions": transactions},
    )

    assert response.status_code == 409

    response = client.get(
        "/api/v1/transactions",
        params={
            "user_id": str(test_data["user_id"])
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_empty_batch(client):

    response = client.post(
        "/api/v1/transactions/batch",
        json={"transactions": []},
    )

    assert response.status_code == 422


def test_transaction_pagination(client, test_data):

    transactions = [
        transaction_payload(test_data)
        for _ in range(25)
    ]

    response = client.post(
        "/api/v1/transactions/batch",
        json={"transactions": transactions},
    )

    assert response.status_code == 200

    params = {
        "user_id": str(test_data["user_id"]),
        "limit": 10,
        "offset": 0,
    }

    first = client.get(
        "/api/v1/transactions",
        params=params,
    )

    params["offset"] = 10

    second = client.get(
        "/api/v1/transactions",
        params=params,
    )

    params["offset"] = 20

    third = client.get(
        "/api/v1/transactions",
        params=params,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200

    assert len(first.json()) == 10
    assert len(second.json()) == 10
    assert len(third.json()) == 5

    ids = {
        row["id"]
        for row in (
            first.json()
            + second.json()
            + third.json()
        )
    }

    assert len(ids) == 25


def test_transaction_user_filter(client, test_data):

    first = transaction_payload(test_data)

    second = transaction_payload(
        test_data,
        user_id=test_data["other_user_id"],
        account_id=test_data["other_account_id"],
        category_id=test_data["other_category_id"],
    )

    response = client.post(
        "/api/v1/transactions/batch",
        json={
            "transactions": [first, second]
        },
    )

    assert response.status_code == 200

    response = client.get(
        "/api/v1/transactions",
        params={
            "user_id": str(test_data["user_id"])
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1

    assert (
        response.json()[0]["user_id"]
        == str(test_data["user_id"])
    )


def test_financial_summary_endpoint(client, test_data):

    date = datetime(
        2026, 1, 15,
        tzinfo=timezone.utc,
    )

    income = transaction_payload(
        test_data,
        category_id=test_data["income_category_id"],
        type="income",
        amount_minor=250000,
        occurred_at=date,
    )

    expense = transaction_payload(
        test_data,
        amount_minor=175000,
        occurred_at=date,
    )

    response = client.post(
        "/api/v1/transactions/batch",
        json={
            "transactions": [income, expense]
        },
    )

    assert response.status_code == 200

    response = client.get(
        "/api/v1/analytics/summary",
        params=analytics_params(test_data),
    )

    assert response.status_code == 200

    summary = response.json()[0]

    assert summary["income_minor"] == 250000
    assert summary["expenses_minor"] == 175000
    assert summary["net_cash_flow_minor"] == 75000
    assert summary["savings_rate_percent"] == 30.0


def test_category_breakdown_endpoint(client, test_data):

    payload = transaction_payload(
        test_data,
        amount_minor=5000,
        occurred_at=datetime(
            2026, 1, 15,
            tzinfo=timezone.utc,
        ),
    )

    response = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert response.status_code == 201

    response = client.get(
        "/api/v1/analytics/categories",
        params=analytics_params(test_data),
    )

    assert response.status_code == 200

    result = response.json()[0]

    assert result["total_minor"] == 5000
    assert result["percentage"] == 100.0


def test_monthly_cash_flow_endpoint(client, test_data):

    payload = transaction_payload(
        test_data,
        amount_minor=5000,
        occurred_at=datetime(
            2026, 2, 15,
            tzinfo=timezone.utc,
        ),
    )

    response = client.post(
        "/api/v1/transactions",
        json=payload,
    )

    assert response.status_code == 201

    response = client.get(
        "/api/v1/analytics/monthly",
        params=analytics_params(test_data),
    )

    assert response.status_code == 200

    result = response.json()[0]

    assert result["month"] == "2026-02"
    assert result["expenses_minor"] == 5000
    assert result["net_cash_flow_minor"] == -5000


@pytest.mark.parametrize(
    "endpoint",
    [
        "summary",
        "categories",
        "monthly",
    ],
)
def test_invalid_analytics_period(
    client,
    test_data,
    endpoint,
):

    response = client.get(
        f"/api/v1/analytics/{endpoint}",
        params={
            "user_id": str(test_data["user_id"]),
            "start_date": "2027-01-01T00:00:00Z",
            "end_date": "2026-01-01T00:00:00Z",
        },
    )

    assert response.status_code == 422


def test_invalid_pagination(client, test_data):

    response = client.get(
        "/api/v1/transactions",
        params={
            "user_id": str(test_data["user_id"]),
            "limit": 1001,
        },
    )

    assert response.status_code == 422