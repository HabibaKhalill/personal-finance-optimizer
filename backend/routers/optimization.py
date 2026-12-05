
from time import perf_counter

from fastapi import APIRouter, HTTPException

from optimizer import (
    FinancialProfile,
    WishlistItem,
    OptimizationSolverError,
)

from rolling_optimizer_v3 import rolling_optimize

from backend.optimization_schemas import (
    OptimizationRequest,
    OptimizationResponse,
    MonthlyPurchasePlan,
    ScheduledPurchase,
)


router = APIRouter(
    prefix="/optimization",
    tags=["Purchase Optimization"],
)


@router.post(
    "/plan",
    response_model=OptimizationResponse,
    summary="Simulate a purchase optimization scenario",
    description=(
        "Runs a rolling-horizon purchase simulation "
        "under supplied financial and price assumptions. "
        "Results are not live price predictions or "
        "guaranteed future purchase recommendations."
    ),
    responses={
        503: {
            "description": (
                "Solver could not determine a solution."
            )
        },
        500: {
            "description": (
                "Internal optimization solver error."
            )
        },
    },
)
def create_purchase_plan(
    payload: OptimizationRequest,
):

    profile = FinancialProfile(
        **payload.profile.model_dump()
    )

    wishlist = [
        WishlistItem(
            **item.model_dump()
        )
        for item in payload.wishlist
    ]

    start = perf_counter()

    try:
        schedule = rolling_optimize(
            profile,
            wishlist,
            payload.months,
        )

    except OptimizationSolverError as exc:

        if exc.status == "UNKNOWN":

            raise HTTPException(
                status_code=503,
                detail=(
                    "The solver could not determine "
                    "a solution within its configured "
                    "limits. Financial infeasibility "
                    "has not been established."
                ),
            ) from exc

        raise HTTPException(
            status_code=500,
            detail="Internal optimization solver error.",
        ) from exc

    runtime_ms = (
        perf_counter() - start
    ) * 1000

    maximum_priority = sum(
        item.priority
        for item in wishlist
    )

    if schedule is None:

        return OptimizationResponse(
            currency=payload.currency,
            feasible=False,
            strategy="rolling_horizon_v3",
            monthly_available_budget_minor=(
                profile.available_budget
            ),
            total_items=len(wishlist),
            purchased_items=0,
            completion_rate_percent=0,
            total_priority_score=0,
            maximum_priority_score=maximum_priority,
            total_cost_minor=0,
            final_balance_minor=None,
            schedule=[],
            unpurchased_items=[
                item.name
                for item in wishlist
            ],
            runtime_ms=round(runtime_ms, 3),
        )

    balance = profile.current_balance

    total_cost = 0
    total_priority = 0

    purchased_names = set()

    monthly_plans = []

    for month in range(
        1,
        payload.months + 1,
    ):

        balance += profile.available_budget

        purchases = []

        monthly_spending = 0

        for item in schedule[month]:

            price = item.price_at(month)

            monthly_spending += price

            total_priority += item.priority

            purchased_names.add(item.name)

            purchases.append(
                ScheduledPurchase(
                    name=item.name,
                    price_minor=price,
                    priority=item.priority,
                    deadline=item.deadline,
                )
            )

        balance -= monthly_spending

        total_cost += monthly_spending

        monthly_plans.append(
            MonthlyPurchasePlan(
                month=month,
                purchases=purchases,
                total_spending_minor=monthly_spending,
                remaining_balance_minor=balance,
            )
        )

    purchased_count = len(purchased_names)

    completion_rate = (
        purchased_count / len(wishlist) * 100
        if wishlist
        else 100.0
    )

    return OptimizationResponse(
        currency=payload.currency,
        feasible=True,
        strategy="rolling_horizon_v3",
        monthly_available_budget_minor=(
            profile.available_budget
        ),
        total_items=len(wishlist),
        purchased_items=purchased_count,
        completion_rate_percent=round(
            completion_rate, 2
        ),
        total_priority_score=total_priority,
        maximum_priority_score=maximum_priority,
        total_cost_minor=total_cost,
        final_balance_minor=balance,
        schedule=monthly_plans,
        unpurchased_items=[
            item.name
            for item in wishlist
            if item.name not in purchased_names
        ],
        runtime_ms=round(runtime_ms, 3),
    )
