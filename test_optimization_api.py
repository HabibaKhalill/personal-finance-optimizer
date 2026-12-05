from copy import deepcopy

import pytest

from fastapi.testclient import TestClient

from backend.main import app


ENDPOINT = "/api/v1/optimization/plan"


@pytest.fixture
def client():

    with TestClient(app) as test_client:

        yield test_client


@pytest.fixture
def payload():

    return {
        "currency": "GBP",
        "profile": {
            "monthly_income": 150000,
            "essential_expenses": 100000,
            "monthly_savings": 20000,
            "current_balance": 0,
        },
        "months": 6,
        "wishlist": [
            {
                "name": "Laptop",
                "price": 80000,
                "priority": 5,
                "deadline": 4,
                "monthly_prices": [
                    80000, 78000, 75000,
                    65000, 70000, 80000,
                ],
            },
            {
                "name": "Headphones",
                "price": 10000,
                "priority": 3,
                "deadline": 2,
                "monthly_prices": [
                    10000, 7500, 9000,
                    10000, 10000, 10000,
                ],
            },
            {
                "name": "Shoes",
                "price": 8000,
                "priority": 2,
                "deadline": 3,
                "monthly_prices": [
                    8000, 8000, 6000,
                    8000, 8000, 8000,
                ],
            },
            {
                "name": "Holiday",
                "price": 40000,
                "priority": 4,
                "deadline": 6,
                "monthly_prices": [
                    40000, 40000, 38000,
                    35000, 30000, 45000,
                ],
            },
        ],
    }


def test_successful_optimization(client, payload):

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["feasible"] is True
    assert result["currency"] == "GBP"
    assert result["purchased_items"] == 4
    assert result["completion_rate_percent"] == 100
    assert result["total_priority_score"] == 14
    assert result["unpurchased_items"] == []


def test_financial_constraints(client, payload):

    result = client.post(
        ENDPOINT,
        json=payload,
    ).json()

    balance = payload["profile"]["current_balance"]

    monthly_budget = (
        payload["profile"]["monthly_income"]
        - payload["profile"]["essential_expenses"]
        - payload["profile"]["monthly_savings"]
    )

    total_spending = 0

    for month in result["schedule"]:

        balance += monthly_budget

        spending = sum(
            item["price_minor"]
            for item in month["purchases"]
        )

        balance -= spending

        total_spending += spending

        assert balance >= 0

        assert (
            month["remaining_balance_minor"]
            == balance
        )

        assert (
            month["total_spending_minor"]
            == spending
        )

    assert result["final_balance_minor"] == balance
    assert result["total_cost_minor"] == total_spending


def test_purchase_deadlines(client, payload):

    result = client.post(
        ENDPOINT,
        json=payload,
    ).json()

    for month in result["schedule"]:

        for item in month["purchases"]:

            assert month["month"] <= item["deadline"]


def test_no_duplicate_purchases(client, payload):

    result = client.post(
        ENDPOINT,
        json=payload,
    ).json()

    purchased = [
        item["name"]
        for month in result["schedule"]
        for item in month["purchases"]
    ]

    assert len(purchased) == len(set(purchased))


def test_correct_purchase_prices(client, payload):

    result = client.post(
        ENDPOINT,
        json=payload,
    ).json()

    items = {
        item["name"]: item
        for item in payload["wishlist"]
    }

    for month in result["schedule"]:

        for purchase in month["purchases"]:

            original = items[purchase["name"]]

            expected_price = original[
                "monthly_prices"
            ][month["month"] - 1]

            assert (
                purchase["price_minor"]
                == expected_price
            )


def test_empty_wishlist(client, payload):

    payload["wishlist"] = []

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["feasible"] is True
    assert result["purchased_items"] == 0
    assert result["total_cost_minor"] == 0
    assert result["final_balance_minor"] == 180000


def test_unaffordable_item(client, payload):

    payload["wishlist"] = [
        {
            "name": "Expensive Laptop",
            "price": 1000000,
            "priority": 5,
            "deadline": 6,
        }
    ]

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["feasible"] is True
    assert result["purchased_items"] == 0

    assert result["unpurchased_items"] == [
        "Expensive Laptop"
    ]


def test_insufficient_income(client, payload):

    payload["profile"]["monthly_income"] = 10000

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200
    assert response.json()["feasible"] is False


def test_constant_price(client, payload):

    payload["wishlist"] = [
        {
            "name": "Book",
            "price": 5000,
            "priority": 3,
            "deadline": 2,
        }
    ]

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["purchased_items"] == 1
    assert result["total_cost_minor"] == 5000


def test_initial_balance(client, payload):

    payload["profile"] = {
        "monthly_income": 0,
        "essential_expenses": 0,
        "monthly_savings": 0,
        "current_balance": 100000,
    }

    payload["wishlist"] = [
        {
            "name": "Laptop",
            "price": 80000,
            "priority": 5,
            "deadline": 1,
        }
    ]

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 200

    result = response.json()

    assert result["purchased_items"] == 1
    assert result["final_balance_minor"] == 20000


def test_no_future_price_leakage(client, payload):

    first_payload = deepcopy(payload)
    second_payload = deepcopy(payload)

    first_payload["wishlist"][0]["monthly_prices"] = [
        80000, 10000, 10000,
        10000, 10000, 10000,
    ]

    second_payload["wishlist"][0]["monthly_prices"] = [
        80000, 150000, 150000,
        150000, 150000, 150000,
    ]

    first = client.post(
        ENDPOINT,
        json=first_payload,
    )

    second = client.post(
        ENDPOINT,
        json=second_payload,
    )

    assert first.status_code == 200
    assert second.status_code == 200

    first_month = first.json()["schedule"][0]
    second_month = second.json()["schedule"][0]

    assert first_month == second_month


@pytest.mark.parametrize(
    "field,value",
    [
        ("monthly_income", -100),
        ("essential_expenses", -100),
        ("monthly_savings", -100),
        ("current_balance", -100),
    ],
)
def test_invalid_financial_profile(
    client,
    payload,
    field,
    value,
):

    payload["profile"][field] = value

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "field,value",
    [
        ("price", 0),
        ("price", -100),
        ("priority", 0),
        ("priority", 6),
        ("deadline", 0),
        ("deadline", 7),
        ("name", ""),
    ],
)
def test_invalid_wishlist_item(
    client,
    payload,
    field,
    value,
):

    payload["wishlist"][0][field] = value

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_duplicate_item_names(client, payload):

    duplicate = deepcopy(
        payload["wishlist"][0]
    )

    payload["wishlist"].append(duplicate)

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_invalid_price_trajectory_length(
    client,
    payload,
):

    payload["wishlist"][0]["monthly_prices"] = [
        80000, 75000
    ]

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_negative_future_price(client, payload):

    payload["wishlist"][0]["monthly_prices"][2] = -100

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "months",
    [0, 13],
)
def test_invalid_planning_horizon(
    client,
    payload,
    months,
):

    payload["months"] = months

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_invalid_currency(client, payload):

    payload["currency"] = "gbp"

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422


def test_maximum_wishlist_size(client, payload):

    payload["wishlist"] = [
        {
            "name": f"Item {i}",
            "price": 1000,
            "priority": 1,
            "deadline": 6,
        }
        for i in range(51)
    ]

    response = client.post(
        ENDPOINT,
        json=payload,
    )

    assert response.status_code == 422