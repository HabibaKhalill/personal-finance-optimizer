def baseline_purchases(
    profile,
    wishlist,
    months=6,
    strategy="immediate"
):
    valid_strategies = {
        "immediate",
        "priority",
        "discount"
    }

    if strategy not in valid_strategies:
        raise ValueError("Unknown purchasing strategy")

    schedule = {
        m: [] for m in range(1, months + 1)
    }

    remaining = list(enumerate(wishlist))
    balance = profile.current_balance

    for month in range(1, months + 1):
        balance += profile.available_budget

        if balance < 0:
            return None

        # Reserve funds for future monthly deficits.
        future_reserve = max(
            0,
            -profile.available_budget * (months - month)
        )

        # Remove expired items.
        remaining = [
            (i, item)
            for i, item in remaining
            if item.deadline >= month
        ]

        candidates = remaining.copy()

        if strategy == "priority":
            candidates.sort(
                key=lambda pair: (
                    -pair[1].priority,
                    pair[1].deadline
                )
            )

        purchased_ids = set()

        for i, item in candidates:
            price = item.price_at(month)

            if strategy == "discount":
                discounted = price <= item.price * 0.90
                deadline_reached = month == item.deadline

                if not discounted and not deadline_reached:
                    continue

            if price <= balance - future_reserve:
                schedule[month].append(item)
                balance -= price
                purchased_ids.add(i)

        remaining = [
            (i, item)
            for i, item in remaining
            if i not in purchased_ids
        ]

    return schedule