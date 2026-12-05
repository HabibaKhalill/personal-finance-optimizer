from dataclasses import replace

from optimizer import WishlistItem, optimize_purchases


def forecast_prices(observed_prices, periods):
    current_price = observed_prices[-1]
    reference_price = observed_prices[0]

    # Estimate a distribution of possible future prices.
    historical_prices = observed_prices[1:]

    prior_prices = [
        reference_price * ratio
        for ratio in [
            0.75, 0.80, 0.85, 0.90, 0.95,
            1.00, 1.05, 1.10, 1.15
        ]
    ]

    distribution = prior_prices + historical_prices

    expected_price = (
        sum(distribution) / len(distribution)
    )

    # Expected purchase cost with one opportunity.
    stopping_values = [expected_price]

    # Estimate the value of additional opportunities.
    for _ in range(1, periods):
        previous_value = stopping_values[-1]

        new_value = sum(
            min(price, previous_value)
            for price in distribution
        ) / len(distribution)

        stopping_values.append(new_value)

    predictions = [current_price]

    for period in range(1, periods):
        opportunities = periods - period

        predicted_price = stopping_values[
            opportunities - 1
        ]

        predictions.append(
            max(1, round(predicted_price))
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

            item_periods = min(
                periods,
                item.deadline - month + 1
            )

            predicted_prices = forecast_prices(
                observed_prices,
                item_periods
            )

            # Extend prices to the solver's horizon.
            predicted_prices += [
                predicted_prices[-1]
            ] * (periods - item_periods)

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