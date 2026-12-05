import argparse
import json
import time

from optimizer import optimize_purchases
from simulator import generate_scenarios
from baselines import baseline_purchases
from metrics import evaluate_schedule
from rolling_optimizer_v3 import rolling_optimize


STRATEGIES = [
    "immediate",
    "priority",
    "discount",
    "finpilot_rolling",
    "finpilot_oracle"
]


def run_strategy(strategy, profile, wishlist, months):
    if strategy == "finpilot_oracle":
        return optimize_purchases(
            profile, wishlist, months
        )

    if strategy == "finpilot_rolling":
        return rolling_optimize(
            profile, wishlist, months
        )

    return baseline_purchases(
        profile, wishlist, months, strategy
    )


def purchased_items(schedule):
    if schedule is None:
        return None

    return {
        id(item)
        for items in schedule.values()
        for item in items
    }


def run_benchmark(count, seed=42):

    totals = {
        strategy: {
            "feasible_profiles": 0,
            "total_cost": 0,
            "items_purchased": 0,
            "priority_score": 0,
            "constraint_violations": 0,
            "runtime": 0
        }
        for strategy in STRATEGIES
    }

    comparisons = {
        strategy: {
            "matched_profiles": 0,
            "baseline_cost": 0,
            "finpilot_cost": 0
        }
        for strategy in [
            "immediate", "priority", "discount"
        ]
    }

    total_items = 0
    total_priority = 0
    total_prices = 0

    benchmark_start = time.perf_counter()

    for index, scenario in enumerate(
        generate_scenarios(count=count, seed=seed),
        start=1
    ):
        profile = scenario["profile"]
        wishlist = scenario["wishlist"]
        months = scenario["months"]

        total_items += len(wishlist)

        total_priority += sum(
            item.priority for item in wishlist
        )

        total_prices += sum(
            len(item.monthly_prices)
            for item in wishlist
        )

        schedules = {}
        evaluations = {}

        for strategy in STRATEGIES:

            start = time.perf_counter()

            schedule = run_strategy(
                strategy, profile, wishlist, months
            )

            elapsed = time.perf_counter() - start

            result = evaluate_schedule(
                profile, wishlist, schedule, months
            )

            schedules[strategy] = schedule
            evaluations[strategy] = result

            aggregate = totals[strategy]

            aggregate["runtime"] += elapsed

            aggregate["feasible_profiles"] += int(
                result["feasible"]
            )

            for metric in [
                "total_cost",
                "items_purchased",
                "priority_score",
                "constraint_violations"
            ]:
                aggregate[metric] += result[metric]

        # Compare costs only for identical purchases.
        rolling = evaluations["finpilot_rolling"]

        rolling_items = purchased_items(
            schedules["finpilot_rolling"]
        )

        for strategy in comparisons:

            baseline = evaluations[strategy]

            baseline_items = purchased_items(
                schedules[strategy]
            )

            if (
                rolling["feasible"]
                and baseline["feasible"]
                and rolling_items
                and rolling_items == baseline_items
            ):
                comparison = comparisons[strategy]

                comparison["matched_profiles"] += 1

                comparison["baseline_cost"] += (
                    baseline["total_cost"]
                )

                comparison["finpilot_cost"] += (
                    rolling["total_cost"]
                )

        if index % 100 == 0 or index == count:
            print(f"Processed {index:,}/{count:,} profiles")

    print("\n=== BENCHMARK RESULTS ===")

    print(f"Profiles: {count:,}")
    print(f"Wishlist items: {total_items:,}")
    print(f"Price observations: {total_prices:,}")

    for strategy, result in totals.items():

        result["completion_rate"] = (
            result["items_purchased"]
            / total_items * 100
        )

        result["priority_achievement"] = (
            result["priority_score"]
            / total_priority * 100
        )

        result["feasibility_rate"] = (
            result["feasible_profiles"]
            / count * 100
        )

        result["average_runtime_ms"] = (
            result["runtime"] / count * 1000
        )

        print(f"\n{strategy.upper()}")

        for metric, value in result.items():
            print(f"  {metric}: {value:,.2f}")

    print("\n=== MATCHED PURCHASE COMPARISONS ===")

    for strategy, result in comparisons.items():

        baseline_cost = result["baseline_cost"]
        finpilot_cost = result["finpilot_cost"]

        reduction = (
            (baseline_cost - finpilot_cost)
            / baseline_cost * 100
            if baseline_cost > 0 else None
        )

        result["cost_reduction_percent"] = reduction

        print(f"\nFinPilot Rolling vs {strategy}")
        print(f"  Matched profiles: {result['matched_profiles']}")

        if reduction is not None:
            print(f"  Cost reduction: {reduction:.2f}%")
        else:
            print("  Cost reduction: N/A")

    elapsed = time.perf_counter() - benchmark_start

    report = {
        "profiles": count,
        "wishlist_items": total_items,
        "price_observations": total_prices,
        "seed": seed,
        "total_runtime_seconds": elapsed,
        "strategies": totals,
        "matched_comparisons": comparisons
    }

    filename = f"benchmark_results_{count}.json"

    with open(filename, "w") as file:
        json.dump(report, file, indent=4)

    print(f"\nTotal runtime: {elapsed:.2f} seconds")
    print(f"Results saved to {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profiles",
        type=int,
        default=100
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    if args.profiles <= 0:
        parser.error("--profiles must be positive")

    run_benchmark(args.profiles, args.seed)