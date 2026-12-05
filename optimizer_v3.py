from dataclasses import dataclass
from ortools.sat.python import cp_model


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

    # Decision variables
    purchases = {}

    for i, item in enumerate(wishlist):
        for m in range(1, months + 1):
            purchases[i, m] = model.NewBoolVar(
                f"purchase_{i}_{m}"
            )

            # Respect purchase deadlines
            if m > item.deadline:
                model.Add(purchases[i, m] == 0)

    # Constraint 1: Purchase each item at most once
    for i in range(len(wishlist)):
        model.Add(
            sum(
                purchases[i, m]
                for m in range(1, months + 1)
            ) <= 1
        )

    # Constraint 2: Respect accumulated funds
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

    # Objective 1: Maximize purchase priority
    total_priority = sum(
        item.priority * purchases[i, m]
        for i, item in enumerate(wishlist)
        for m in range(1, months + 1)
    )

    # Objective 2: Minimize purchase cost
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
        priority_weight * total_priority - total_cost
    )

    # Solve optimization problem
    solver = cp_model.CpSolver()

    solver.parameters.max_time_in_seconds = 1.0
    solver.parameters.num_search_workers = 4
    solver.parameters.random_seed = 42

    status = solver.Solve(model)

    if status not in (
        cp_model.OPTIMAL,
        cp_model.FEASIBLE
    ):
        return None

    # Extract purchase schedule
    schedule = {
        m: [] for m in range(1, months + 1)
    }

    for i, item in enumerate(wishlist):
        for m in range(1, months + 1):
            if solver.Value(purchases[i, m]):
                schedule[m].append(item)

    return schedule