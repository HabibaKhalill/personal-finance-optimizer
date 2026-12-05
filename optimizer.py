
from dataclasses import dataclass
from collections import Counter
from ortools.sat.python import cp_model


SOLVER_STATISTICS = Counter()


class OptimizationSolverError(RuntimeError):

    def __init__(self, status):
        self.status = status

        super().__init__(
            f"Optimization solver returned {status}."
        )


def reset_solver_statistics():
    SOLVER_STATISTICS.clear()


def get_solver_statistics():
    return dict(SOLVER_STATISTICS)


@dataclass
class FinancialProfile:

    monthly_income: int
    essential_expenses: int
    monthly_savings: int
    current_balance: int = 0

    @property
    def available_budget(self) -> int:

        return (
            self.monthly_income
            - self.essential_expenses
            - self.monthly_savings
        )


@dataclass
class WishlistItem:

    name: str
    price: int
    priority: int
    deadline: int
    monthly_prices: list[int] | None = None

    def price_at(self, month: int) -> int:

        if self.monthly_prices is None:
            return self.price

        return self.monthly_prices[month - 1]


def optimize_purchases(profile, wishlist, months=6):

    model = cp_model.CpModel()

    purchases = {}

    for i, item in enumerate(wishlist):

        for m in range(1, months + 1):

            purchases[i, m] = model.NewBoolVar(
                f"purchase_{i}_{m}"
            )

            if m > item.deadline:
                model.Add(purchases[i, m] == 0)

    # Each item can be purchased at most once.

    for i in range(len(wishlist)):

        model.Add(
            sum(
                purchases[i, m]
                for m in range(1, months + 1)
            ) <= 1
        )

    # Enforce cumulative financial constraints.

    for m in range(1, months + 1):

        cumulative_spending = sum(
            item.price_at(t) * purchases[i, t]
            for i, item in enumerate(wishlist)
            for t in range(1, m + 1)
        )

        available_funds = (
            profile.current_balance
            + profile.available_budget * m
        )

        model.Add(
            cumulative_spending <= available_funds
        )

    # Primary objective: maximize purchase priority.

    total_priority = sum(
        item.priority * purchases[i, m]
        for i, item in enumerate(wishlist)
        for m in range(1, months + 1)
    )

    # Secondary objective: minimize purchase cost.

    total_cost = sum(
        item.price_at(m) * purchases[i, m]
        for i, item in enumerate(wishlist)
        for m in range(1, months + 1)
    )

    max_possible_cost = sum(
        max(
            item.price_at(m)
            for m in range(1, months + 1)
        )
        for item in wishlist
    )

    priority_weight = max_possible_cost + 1

    model.Maximize(
        priority_weight * total_priority
        - total_cost
    )

    # Configure the solver.

    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = 1.0
    solver.parameters.num_search_workers = 4
    solver.parameters.random_seed = 42

    status = solver.Solve(model)

    # Record solver outcomes.

    status_name = solver.StatusName(status)

    SOLVER_STATISTICS["total_calls"] += 1
    SOLVER_STATISTICS[status_name] += 1

    # Only return None for proven infeasibility.

    if status == cp_model.INFEASIBLE:
        return None

    # Do not confuse inconclusive solver outcomes
    # with mathematical infeasibility.

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):
        raise OptimizationSolverError(
            status_name
        )

    # Extract the purchase schedule.

    schedule = {
        m: []
        for m in range(1, months + 1)
    }

    for i, item in enumerate(wishlist):

        for m in range(1, months + 1):

            if solver.Value(purchases[i, m]):
                schedule[m].append(item)

    return schedule
