
import json
from pathlib import Path
from time import perf_counter

import polars as pl


BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data" / "processed"

PRICE_FILE = DATA_DIR / "price_history.parquet"
EVENTS_FILE = DATA_DIR / "price_events.parquet"
SUMMARY_FILE = DATA_DIR / "product_statistics.parquet"

REPORT_FILE = BASE_DIR / "price_analytics_report.json"

DISCOUNT_THRESHOLD = 0.10


def analyze_prices():

    start_time = perf_counter()

    print("Loading historical prices...")

    prices = pl.read_parquet(PRICE_FILE)

    prices = prices.sort(
        ["product_key", "week_start"]
    )

    print("Calculating historical price changes...")

    prices = prices.with_columns(

        pl.col("price_cents")
        .shift(1)
        .over("product_key")
        .alias("previous_price_cents"),

        pl.col("week_start")
        .shift(1)
        .over("product_key")
        .alias("previous_week"),

        pl.col("price_cents")
        .cum_min()
        .over("product_key")
        .alias("historical_low_cents"),

        pl.col("price_cents")
        .cum_max()
        .over("product_key")
        .alias("historical_high_cents")
    )

    prices = prices.with_columns(

        (
            pl.col("week_start")
            - pl.col("previous_week")
        )
        .dt.total_days()
        .alias("days_since_previous"),

        (
            (
                pl.col("price_cents")
                - pl.col("previous_price_cents")
            )
            / pl.col("previous_price_cents")
        ).alias("price_change_pct")
    )

    print("Detecting price events...")

    prices = prices.with_columns(

        pl.when(
            pl.col("previous_price_cents").is_null()
        )
        .then(pl.lit("first_observation"))

        .when(
            pl.col("days_since_previous") != 7
        )
        .then(pl.lit("observation_gap"))

        .when(
            pl.col("price_change_pct")
            <= -DISCOUNT_THRESHOLD
        )
        .then(pl.lit("discount"))

        .when(
            pl.col("price_change_pct") < 0
        )
        .then(pl.lit("price_decrease"))

        .when(
            pl.col("price_change_pct") > 0
        )
        .then(pl.lit("price_increase"))

        .otherwise(pl.lit("unchanged"))

        .alias("event_type")
    )

    print("Calculating product-level statistics...")

    summary = prices.group_by(
        ["product_key", "store_id", "item_id"]
    ).agg(

        pl.len().alias("observations"),

        pl.col("price_cents")
        .min()
        .alias("minimum_price_cents"),

        pl.col("price_cents")
        .max()
        .alias("maximum_price_cents"),

        pl.col("price_cents")
        .mean()
        .round(2)
        .alias("average_price_cents"),

        pl.col("price_cents")
        .std()
        .alias("price_volatility_cents"),

        pl.col("price_cents")
        .last()
        .alias("last_observed_price_cents"),

        pl.col("week_start")
        .min()
        .alias("first_observation"),

        pl.col("week_start")
        .max()
        .alias("last_observation"),

        (pl.col("event_type") == "discount")
        .sum()
        .alias("discount_events"),

        (pl.col("event_type") == "price_increase")
        .sum()
        .alias("price_increase_events"),

        (pl.col("event_type") == "price_decrease")
        .sum()
        .alias("small_decrease_events")
    )

    summary = summary.with_columns(

        (
            pl.col("price_volatility_cents")
            / pl.col("average_price_cents")
        )
        .round(4)
        .alias("relative_volatility"),

        (
            pl.col("discount_events")
            / pl.col("observations")
        )
        .round(4)
        .alias("discount_frequency")
    )

    events = prices.filter(

        pl.col("event_type").is_in([
            "discount",
            "price_decrease",
            "price_increase"
        ])
    )

    discounts = events.filter(
        pl.col("event_type") == "discount"
    )

    print("Saving analytics datasets...")

    events.write_parquet(
        EVENTS_FILE,
        compression="zstd"
    )

    summary.write_parquet(
        SUMMARY_FILE,
        compression="zstd"
    )

    event_counts = {
        row["event_type"]: row["len"]
        for row in prices.group_by(
            "event_type"
        ).len().to_dicts()
    }

    average_discount = discounts.select(
        (-pl.col("price_change_pct") * 100)
        .mean()
    ).item()

    maximum_discount = discounts.select(
        (-pl.col("price_change_pct") * 100)
        .max()
    ).item()

    runtime = perf_counter() - start_time

    report = {

        "price_observations_analyzed": prices.height,

        "product_price_series": summary.height,

        "price_change_events": events.height,

        "discount_events": discounts.height,

        "price_increases": event_counts.get(
            "price_increase", 0
        ),

        "small_price_decreases": event_counts.get(
            "price_decrease", 0
        ),

        "unchanged_observations": event_counts.get(
            "unchanged", 0
        ),

        "observation_gaps": event_counts.get(
            "observation_gap", 0
        ),

        "discount_threshold_percent":
            DISCOUNT_THRESHOLD * 100,

        "average_discount_percent":
            round(average_discount or 0, 2),

        "maximum_discount_percent":
            round(maximum_discount or 0, 2),

        "series_with_discounts": summary.filter(
            pl.col("discount_events") > 0
        ).height,

        "runtime_seconds": round(runtime, 3),

        "records_per_second": round(
            prices.height / runtime
        )
    }

    with open(REPORT_FILE, "w") as file:
        json.dump(report, file, indent=4)

    print("\n=== PRICE ANALYTICS RESULTS ===\n")

    for key, value in report.items():

        if isinstance(value, (int, float)):
            print(f"{key}: {value:,}")
        else:
            print(f"{key}: {value}")

    print(f"\nEvents saved to: {EVENTS_FILE}")
    print(f"Statistics saved to: {SUMMARY_FILE}")
    print(f"Report saved to: {REPORT_FILE}")

    return report


if __name__ == "__main__":
    analyze_prices()
