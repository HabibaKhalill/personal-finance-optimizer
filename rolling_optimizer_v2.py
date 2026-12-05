from dataclasses import replace
from statistics import mean, pstdev
from math import sqrt

from optimizer import WishlistItem, optimize_purchases


def forecast_prices(observed_prices, periods):
    current_price = observed_prices[-1]

    reference_price = observed_prices[0]

    recent_average = mean(observed_prices[-3:])

    historical_average = mean(observed_prices)

    volatility = (
        pstdev(observed_prices)
        if len(observed_prices) > 1
        else reference_price * 0.08
    )

    expected_price = (
        0.25 * current_price
        + 0.35 * recent_average
        + 0.40 * historical_average
    )

    predictions = [current_price]

    for period in range(1, periods):

        discount_opportunity = (
            0.65 * volatility * sqrt(period)
        )

        predicted_price = round(
            expected_price - discount_opportunity
        )

        minimum_price = round(
            reference_price * 0.70
        )

        predictions.append(
            max(1, minimum_price, predicted_price)
        )

    return predictions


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

            predicted_prices = forecast_prices(
                observed_prices,
                periods
            )

            forecasted_item = WishlistItem(
                name=item.name,
                price=observed_prices[-1],
                priority=item.priority,
                deadline=item.deadline - month + 1,
                monthly_prices=predicted_prices
            )

            forecasted_items.append(forecasted_item)

            original_items[id(forecasted_item)] = (
                i, item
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

            actual_price = original_item.price_at(month)

            balance -= actual_price

            schedule[month].append(original_item)

            purchased_ids.add(i)

        remaining = [
            (i, item)
            for i, item in remaining
            if i not in purchased_ids
        ]

    return schedule