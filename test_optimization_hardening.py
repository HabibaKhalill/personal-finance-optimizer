
import pytest

from fastapi import HTTPException
from pydantic import ValidationError
from ortools.sat.python import cp_model

from optimizer import (
    FinancialProfile,
    OptimizationSolverError,
    optimize_purchases,
)

from backend.optimization_schemas import (
    WishlistItemInput,
    OptimizationRequest,
)

from backend.routers import optimization


def make_payload():

    return OptimizationRequest(
        currency="GBP",
        profile={
            "monthly_income": 150000,
            "essential_expenses": 100000,
            "monthly_savings": 20000,
            "current_balance": 0,
        },
        wishlist=[
            {
                "name": "Headphones",
                "price": 10000,
                "priority": 3,
                "deadline": 2,
                "monthly_prices": [10000, 7500],
            }
        ],
        months=2,
    )


@pytest.mark.parametrize(
    "invalid_price",
    [
        "80000",
        80000.0,
        True,
        -100,
        0,
        10**9 + 1,
    ],
)
def test_strict_monthly_price_validation(
    invalid_price,
):

    with pytest.raises(ValidationError):

        WishlistItemInput(
            name="Laptop",
            price=80000,
            priority=5,
            deadline=2,
            monthly_prices=[
                80000,
                invalid_price,
            ],
        )


def test_valid_monthly_prices():

    item = WishlistItemInput(
        name="Laptop",
        price=80000,
        priority=5,
        deadline=2,
        monthly_prices=[80000, 75000],
    )

    assert item.monthly_prices == [
        80000,
        75000,
    ]


def test_simulation_metadata():

    result = optimization.create_purchase_plan(
        make_payload()
    )

    assert result.simulation is True
    assert len(result.assumptions) == 4
    assert result.feasible is True


def test_proven_infeasibility():

    profile = FinancialProfile(
        monthly_income=1000,
        essential_expenses=1500,
        monthly_savings=100,
        current_balance=0,
    )

    result = optimize_purchases(
        profile,
        [],
        months=2,
    )

    assert result is None


@pytest.mark.parametrize(
    "solver_status",
    [
        cp_model.UNKNOWN,
        cp_model.MODEL_INVALID,
    ],
)
def test_solver_error_propagation(
    monkeypatch,
    solver_status,
):

    monkeypatch.setattr(
        cp_model.CpSolver,
        "Solve",
        lambda self, model: solver_status,
    )

    profile = FinancialProfile(
        monthly_income=1500,
        essential_expenses=1000,
        monthly_savings=200,
    )

    with pytest.raises(OptimizationSolverError):

        optimize_purchases(
            profile,
            [],
            months=2,
        )


@pytest.mark.parametrize(
    "solver_status, expected_http_status",
    [
        ("UNKNOWN", 503),
        ("MODEL_INVALID", 500),
    ],
)
def test_api_solver_error_handling(
    monkeypatch,
    solver_status,
    expected_http_status,
):

    def failing_optimizer(*args, **kwargs):

        raise OptimizationSolverError(
            solver_status
        )

    monkeypatch.setattr(
        optimization,
        "rolling_optimize",
        failing_optimizer,
    )

    with pytest.raises(HTTPException) as exc:

        optimization.create_purchase_plan(
            make_payload()
        )

    assert (
        exc.value.status_code
        == expected_http_status
    )


def test_api_proven_infeasibility(
    monkeypatch,
):

    monkeypatch.setattr(
        optimization,
        "rolling_optimize",
        lambda *args, **kwargs: None,
    )

    result = optimization.create_purchase_plan(
        make_payload()
    )

    assert result.feasible is False
    assert result.schedule == []
    assert result.final_balance_minor is None
    assert result.simulation is True
