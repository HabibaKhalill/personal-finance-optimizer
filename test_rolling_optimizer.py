
from optimizer import FinancialProfile, WishlistItem
from rolling_optimizer_v3 import (
    rolling_optimize as rolling_v3
)
from rolling_optimizer_v4 import (
    rolling_optimize as rolling_v4,
    forecast_prices
)

import pytest


def test_persistence_forecast():

    observed = [100, 90, 80]

    assert forecast_prices(observed, 4) == [
        80, 80, 80, 80
    ]


def test_empty_price_history():

    with pytest.raises(ValueError):
        forecast_prices([], 4)


def test_invalid_forecast_horizon():

    with pytest.raises(ValueError):
        forecast_prices([100], 0)


@pytest.mark.parametrize(
    "optimizer",
    [rolling_v3, rolling_v4]
)
def test_no_future_price_leakage(optimizer):

    profile = FinancialProfile(
        monthly_income=1500,
        essential_expenses=1000,
        monthly_savings=200,
        current_balance=500
    )

    wishlist_a = [
        WishlistItem(
            name="Laptop",
            price=400,
            priority=5,
            deadline=4,
            monthly_prices=[400, 100, 100, 100]
        )
    ]

    wishlist_b = [
        WishlistItem(
            name="Laptop",
            price=400,
            priority=5,
            deadline=4,
            monthly_prices=[400, 900, 900, 900]
        )
    ]

    schedule_a = optimizer(
        profile, wishlist_a, 4
    )

    schedule_b = optimizer(
        profile, wishlist_b, 4
    )

    assert schedule_a is not None
    assert schedule_b is not None

    first_month_a = [
        item.name for item in schedule_a[1]
    ]

    first_month_b = [
        item.name for item in schedule_b[1]
    ]

    assert first_month_a == first_month_b


@pytest.mark.parametrize(
    "optimizer",
    [rolling_v3, rolling_v4]
)
def test_rolling_financial_constraints(optimizer):

    profile = FinancialProfile(
        monthly_income=1500,
        essential_expenses=1000,
        monthly_savings=200,
        current_balance=0
    )

    wishlist = [
        WishlistItem(
            "Laptop", 800, 5, 4,
            [800, 780, 750, 650]
        ),
        WishlistItem(
            "Headphones", 100, 3, 2,
            [100, 75, 90, 100]
        ),
        WishlistItem(
            "Shoes", 80, 2, 3,
            [80, 80, 60, 80]
        )
    ]

    schedule = optimizer(
        profile, wishlist, 4
    )

    assert schedule is not None

    balance = profile.current_balance
    purchased = set()

    for month in range(1, 5):

        balance += profile.available_budget

        for item in schedule[month]:

            assert item.name not in purchased
            assert month <= item.deadline

            balance -= item.price_at(month)

            purchased.add(item.name)

        assert balance >= 0
