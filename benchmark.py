from optimizer import optimize_purchases
from simulator import generate_scenarios
from baselines import baseline_purchases
from metrics import evaluate_schedule
from rolling_optimizer_v3 import rolling_optimize


scenario = next(generate_scenarios(count=1))

profile = scenario["profile"]
wishlist = scenario["wishlist"]
months = scenario["months"]

strategies = [
    "immediate",
    "priority",
    "discount",
    "finpilot_rolling",
    "finpilot_oracle"
]

print("=== FinPilot Algorithm Comparison ===")

for strategy in strategies:

    if strategy == "finpilot_oracle":
        schedule = optimize_purchases(
            profile, wishlist, months
        )

    elif strategy == "finpilot_rolling":
        schedule = rolling_optimize(
            profile, wishlist, months
        )

    else:
        schedule = baseline_purchases(
            profile, wishlist, months, strategy
        )

    results = evaluate_schedule(
        profile, wishlist, schedule, months
    )

    print(f"\nStrategy: {strategy.upper()}")

    for metric, value in results.items():
        print(f"  {metric}: {value}")