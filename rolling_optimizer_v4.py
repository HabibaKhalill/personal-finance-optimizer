
from dataclasses import replace

from optimizer import (
    WishlistItem,
    optimize_purchases
)


def forecast_prices(observed_prices, periods):
    """
    V4: Persistence-based retail price forecasting.

    Assumes that the latest observed price remains
    unchanged throughout the forecast horizon.

    Uses only prices available at decision time.
    """

    if not observed_prices:
        raise ValueError("Price history cannot be empty")

    if periods <= 0:
        raise ValueError("Periods must be positive")

    current_price = observed_prices[-1]

    return [current_price] * periods


def rolling_optimize(profile, wishlist, months=6):

    schedule = {
        month: []
        for month in range(1, months + 1)
    }

    remaining = list(enumerate(wishlist))

    balance = profile.current_balance

    for month in range(1, months + 1):

        remaining = [
            (i, item)
            for i, item in remaining
            if item.deadline >= month
        ]

        periods = months - month + 1

        updated_profile = replace(
            profile,
            current_balance=balance
        )

        forecasted_items = []
        original_items = {}

        for i, item in remaining:

            observed_prices = [
                item.price_at(t)
                for t in range(1, month + 1)
            ]

            item_periods = min(
                periods,
                item.deadline - month + 1
            )

            predicted_prices = forecast_prices(
                observed_prices,
                item_periods
            )

            predicted_prices += (
                [predicted_prices[-1]]
                * (periods - item_periods)
            )

            forecasted_item = WishlistItem(
                name=item.name,
                price=observed_prices[-1],
                priority=item.priority,
                deadline=item.deadline - month + 1,
                monthly_prices=predicted_prices
            )

            forecasted_items.append(
                forecasted_item
            )

            original_items[id(forecasted_item)] = (
                i,
                item
            )

        plan = optimize_purchases(
            updated_profile,
            forecasted_items,
            periods
        )

        if plan is None:
            return None

        balance += profile.available_budget

        purchased_ids = set()

        for forecasted_item in plan[1]:

            i, original_item = original_items[
                id(forecasted_item)
            ]

            actual_price = original_item.price_at(
                month
            )

            balance -= actual_price

            schedule[month].append(
                original_item
            )

            purchased_ids.add(i)

        remaining = [
            (i, item)
            for i, item in remaining
            if i not in purchased_ids
        ]

    return schedule
