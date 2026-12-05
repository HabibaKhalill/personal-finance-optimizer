def evaluate_schedule(
    profile,
    wishlist,
    schedule,
    months=6
):
    if schedule is None:
        return {
            "feasible": False,
            "total_cost": 0,
            "items_purchased": 0,
            "priority_score": 0,
            "completion_rate": 0,
            "constraint_violations": 0
        }

    balance = profile.current_balance
    total_cost = 0
    priority_score = 0
    purchased = set()
    violations = 0

    valid_items = {id(item) for item in wishlist}

    for month in range(1, months + 1):
        balance += profile.available_budget

        for item in schedule.get(month, []):
            price = item.price_at(month)

            if id(item) not in valid_items:
                violations += 1

            if id(item) in purchased:
                violations += 1

            if month > item.deadline:
                violations += 1

            purchased.add(id(item))

            balance -= price
            total_cost += price
            priority_score += item.priority

        if balance < 0:
            violations += 1

    completion_rate = (
        len(purchased) / len(wishlist) * 100
        if wishlist else 100
    )

    return {
        "feasible": violations == 0,
        "total_cost": total_cost,
        "items_purchased": len(purchased),
        "priority_score": priority_score,
        "completion_rate": completion_rate,
        "constraint_violations": violations,
        "final_balance": balance
    }