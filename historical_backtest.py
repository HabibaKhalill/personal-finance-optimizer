
import argparse
import json
import random

from datetime import date, timedelta
from pathlib import Path
from time import perf_counter

import polars as pl

from optimizer import (
    FinancialProfile,
    WishlistItem,
    optimize_purchases,
    reset_solver_statistics,
    get_solver_statistics
)

from rolling_optimizer_v4 import rolling_optimize
from baselines import baseline_purchases
from metrics import evaluate_schedule


BASE_DIR = Path(__file__).resolve().parent

PRICE_FILE = (
    BASE_DIR
    / "data"
    / "processed"
    / "price_history.parquet"
)

WEEKS = 26

STRATEGIES = [
    "immediate",
    "priority",
    "discount",
    "finpilot_rolling",
    "finpilot_oracle"
]


def load_price_histories():

    print("Loading historical price histories...")

    prices = pl.read_parquet(
        PRICE_FILE,
        columns=[
            "product_key",
            "week_start",
            "price_cents"
        ]
    )

    histories = {}

    grouped = (
        prices
        .sort(["product_key", "week_start"])
        .group_by("product_key")
        .agg(
            pl.col("week_start").alias("dates"),
            pl.col("price_cents").alias("prices")
        )
    )

    for row in grouped.iter_rows(named=True):

        histories[row["product_key"]] = dict(
            zip(row["dates"], row["prices"])
        )

    print(
        f"Loaded {len(histories):,} "
        "store-specific price histories"
    )

    return histories


def build_cohorts(histories):

    print("Preparing historical test windows...")

    start = date(2014, 1, 4)
    end = date(2015, 12, 19)

    cohorts = {}

    current = start

    while current <= end:

        eligible = []

        dates = [
            current + timedelta(weeks=i)
            for i in range(WEEKS)
        ]

        for key, history in histories.items():

            if all(day in history for day in dates):
                eligible.append(key)

        if len(eligible) >= 15:
            cohorts[current] = sorted(eligible)

        current += timedelta(weeks=4)

    print(
        f"Prepared {len(cohorts)} "
        "historical starting dates"
    )

    return cohorts


def generate_scenario(rng, histories, cohorts):

    start_date = rng.choice(sorted(cohorts))

    product_keys = rng.sample(
        cohorts[start_date],
        rng.randint(5, 15)
    )

    wishlist = []

    for key in product_keys:

        prices = [
            histories[key][
                start_date + timedelta(weeks=i)
            ]
            for i in range(WEEKS)
        ]

        wishlist.append(
            WishlistItem(
                name=key,
                price=prices[0],
                priority=rng.randint(1, 5),
                deadline=rng.randint(1, WEEKS),
                monthly_prices=prices
            )
        )

    initial_wishlist_cost = sum(
        item.price for item in wishlist
    )

    # Synthetic weekly discretionary budget.
    # All monetary values are integer USD cents.

    weekly_budget = max(
        1,
        round(
            initial_wishlist_cost
            * rng.uniform(0.40, 1.20)
            / WEEKS
        )
    )

    starting_balance = round(
        initial_wishlist_cost
        * rng.uniform(0, 0.20)
    )

    weekly_income = 20000
    weekly_savings = 2000

    profile = FinancialProfile(
        monthly_income=weekly_income,
        essential_expenses=(
            weekly_income
            - weekly_savings
            - weekly_budget
        ),
        monthly_savings=weekly_savings,
        current_balance=starting_balance
    )

    return profile, wishlist, start_date


def run_strategy(strategy, profile, wishlist):

    if strategy == "finpilot_rolling":

        return rolling_optimize(
            profile,
            wishlist,
            WEEKS
        )

    if strategy == "finpilot_oracle":

        return optimize_purchases(
            profile,
            wishlist,
            WEEKS
        )

    return baseline_purchases(
        profile,
        wishlist,
        WEEKS,
        strategy=strategy
    )


def purchased_items(schedule):

    if schedule is None:
        return set()

    return {
        item.name
        for items in schedule.values()
        for item in items
    }


def run_backtest(count=1000, seed=42):

    start_time = perf_counter()

    rng = random.Random(seed)

    solver_statistics = {
        strategy: {}
        for strategy in STRATEGIES
    }

    histories = load_price_histories()
    cohorts = build_cohorts(histories)

    totals = {
        strategy: {
            "feasible_profiles": 0,
            "total_cost_cents": 0,
            "items_purchased": 0,
            "priority_score": 0,
            "constraint_violations": 0,
            "runtime_seconds": 0
        }
        for strategy in STRATEGIES
    }

    matched = {
        strategy: {
            "profiles": 0,
            "baseline_cost_cents": 0,
            "finpilot_cost_cents": 0
        }
        for strategy in [
            "immediate",
            "priority",
            "discount"
        ]
    }

    total_items = 0
    total_priority = 0
    unique_products = set()

    for index in range(count):

        profile, wishlist, start_date = (
            generate_scenario(
                rng,
                histories,
                cohorts
            )
        )

        total_items += len(wishlist)

        total_priority += sum(
            item.priority for item in wishlist
        )

        unique_products.update(
            item.name for item in wishlist
        )

        schedules = {}
        results = {}

        for strategy in STRATEGIES:

            strategy_start = perf_counter()

            reset_solver_statistics()

            schedule = run_strategy(
                strategy,
                profile,
                wishlist
            )

            for key, value in get_solver_statistics().items():

                solver_statistics[strategy][key] = (
                    solver_statistics[strategy].get(key, 0)
                    + value
                )

            elapsed = (
                perf_counter() - strategy_start
            )

            metrics = evaluate_schedule(
                profile,
                wishlist,
                schedule,
                WEEKS
            )

            schedules[strategy] = schedule
            results[strategy] = metrics

            aggregate = totals[strategy]

            aggregate["feasible_profiles"] += int(
                metrics["feasible"]
            )

            aggregate["total_cost_cents"] += (
                metrics["total_cost"]
            )

            aggregate["items_purchased"] += (
                metrics["items_purchased"]
            )

            aggregate["priority_score"] += (
                metrics["priority_score"]
            )

            aggregate["constraint_violations"] += (
                metrics["constraint_violations"]
            )

            aggregate["runtime_seconds"] += elapsed

        rolling_items = purchased_items(
            schedules["finpilot_rolling"]
        )

        for strategy in matched:

            baseline_items = purchased_items(
                schedules[strategy]
            )

            if (
                rolling_items
                and rolling_items == baseline_items
                and results[strategy]["feasible"]
                and results["finpilot_rolling"]["feasible"]
            ):

                matched[strategy]["profiles"] += 1

                matched[strategy][
                    "baseline_cost_cents"
                ] += results[strategy]["total_cost"]

                matched[strategy][
                    "finpilot_cost_cents"
                ] += results[
                    "finpilot_rolling"
                ]["total_cost"]

        if (index + 1) % 100 == 0 or index + 1 == count:

            print(
                f"Processed {index + 1:,}"
                f"/{count:,} profiles"
            )

    for strategy, values in totals.items():

        values["completion_rate"] = round(
            values["items_purchased"]
            / total_items * 100,
            2
        )

        values["priority_achievement"] = round(
            values["priority_score"]
            / total_priority * 100,
            2
        )

        values["feasibility_rate"] = round(
            values["feasible_profiles"]
            / count * 100,
            2
        )

        values["average_runtime_ms"] = round(
            values["runtime_seconds"]
            / count * 1000,
            3
        )

    for strategy, values in matched.items():

        baseline_cost = values[
            "baseline_cost_cents"
        ]

        finpilot_cost = values[
            "finpilot_cost_cents"
        ]

        values["cost_reduction_percent"] = (
            round(
                (
                    baseline_cost - finpilot_cost
                )
                / baseline_cost * 100,
                2
            )
            if baseline_cost > 0
            else None
        )

    # Calculate solver optimality rates.

    for strategy, statistics in solver_statistics.items():

        total_calls = statistics.get("total_calls", 0)

        if total_calls > 0:

            statistics["optimality_rate"] = round(
                statistics.get("OPTIMAL", 0)
                / total_calls * 100,
                2
            )

    runtime = perf_counter() - start_time

    report = {
        "seed": seed,
        "profiles": count,
        "horizon_weeks": WEEKS,
        "wishlist_items": total_items,
        "historical_price_observations": (
            total_items * WEEKS
        ),
        "unique_store_product_series_sampled": len(
            unique_products
        ),
        "historical_start_dates": len(cohorts),
        "strategies": totals,
        "solver_statistics": solver_statistics,
        "matched_comparisons": matched,
        "total_runtime_seconds": round(runtime, 3)
    }

    print("\n=== HISTORICAL BACKTEST RESULTS ===\n")

    print(f"Profiles: {count:,}")
    print(f"Wishlist items: {total_items:,}")

    print(
        f"Historical price observations sampled: "
        f"{total_items * WEEKS:,}"
    )

    for strategy, values in totals.items():

        print(f"\n{strategy.upper()}")

        for key, value in values.items():
            print(f"  {key}: {value:,.2f}")

    # Display solver statistics.

    print("\n=== SOLVER STATISTICS ===")

    for strategy, statistics in solver_statistics.items():

        if not statistics:
            continue

        print(f"\n{strategy.upper()}")

        for key, value in statistics.items():

            if key == "optimality_rate":
                print(f"  Optimality rate: {value:.2f}%")
            else:
                print(f"  {key}: {value:,}")

    print("\n=== MATCHED PURCHASE COMPARISONS ===")

    for strategy, values in matched.items():

        print(f"\nFinPilot vs {strategy}")

        print(
            f"  Matched profiles: "
            f"{values['profiles']:,}"
        )

        print(
            f"  Cost reduction (%): "
            f"{values['cost_reduction_percent']}"
        )

    output = BASE_DIR / (
        f"historical_backtest_{count}_"
        f"seed{seed}.json"
    )

    with open(output, "w") as file:
        json.dump(report, file, indent=4)

    print(f"\nTotal runtime: {runtime:.2f}s")
    print(f"Results saved to: {output}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--profiles",
        type=int,
        default=1000
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42
    )

    args = parser.parse_args()

    if args.profiles <= 0:
        parser.error("--profiles must be positive")

    run_backtest(
        count=args.profiles,
        seed=args.seed
    )
