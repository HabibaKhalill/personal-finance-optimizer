
import json
from pathlib import Path
from time import perf_counter

import polars as pl


BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

PRICE_FILE = RAW_DIR / "sell_prices.csv"
CALENDAR_FILE = RAW_DIR / "calendar.csv"

OUTPUT_FILE = PROCESSED_DIR / "price_history.parquet"
REPORT_FILE = BASE_DIR / "price_ingestion_report.json"


def ingest_prices():

    start_time = perf_counter()

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("Loading historical price data...")

    prices = pl.read_csv(
        PRICE_FILE,
        schema_overrides={
            "store_id": pl.String,
            "item_id": pl.String,
            "wm_yr_wk": pl.Int32,
            "sell_price": pl.Float64,
        }
    )

    original_rows = prices.height

    print(f"Loaded {original_rows:,} price records")

    print("Loading calendar data...")

    calendar = pl.read_csv(
        CALENDAR_FILE,
        try_parse_dates=True
    )

    weekly_calendar = (
        calendar
        .group_by("wm_yr_wk")
        .agg(
            pl.col("date")
            .min()
            .alias("week_start")
        )
        .with_columns(
            pl.col("wm_yr_wk").cast(pl.Int32)
        )
    )

    print("Validating price records...")

    prices = prices.filter(
        pl.col("store_id").is_not_null()
        & pl.col("item_id").is_not_null()
        & pl.col("wm_yr_wk").is_not_null()
        & pl.col("sell_price").is_not_null()
        & pl.col("sell_price").is_finite()
        & (pl.col("sell_price") > 0)
    )

    invalid_rows = original_rows - prices.height

    before_deduplication = prices.height

    prices = prices.unique()

    duplicate_rows = (
        before_deduplication - prices.height
    )

    keys = [
        "store_id",
        "item_id",
        "wm_yr_wk"
    ]

    if prices.select(keys).is_duplicated().any():
        raise ValueError(
            "Conflicting prices for identical "
            "store, item and week."
        )

    print("Mapping retail weeks to dates...")

    prices = prices.join(
        weekly_calendar,
        on="wm_yr_wk",
        how="left",
        validate="m:1"
    )

    unmatched_rows = prices.filter(
        pl.col("week_start").is_null()
    ).height

    if unmatched_rows > 0:
        raise ValueError(
            f"{unmatched_rows:,} records "
            "have no matching calendar week."
        )

    print("Normalizing price values...")

    prices = prices.with_columns(
        (pl.col("sell_price") * 100)
        .round(0)
        .cast(pl.Int64)
        .alias("price_cents"),

        pl.concat_str(
            ["store_id", "item_id"],
            separator=":"
        ).alias("product_key")
    )

    print("Organizing historical price series...")

    prices = prices.sort(
        ["store_id", "item_id", "week_start"]
    )

    print("Writing compressed Parquet file...")

    prices.write_parquet(
        OUTPUT_FILE,
        compression="zstd"
    )

    statistics = prices.select(
        pl.col("item_id")
        .n_unique()
        .alias("unique_products"),

        pl.col("store_id")
        .n_unique()
        .alias("unique_stores"),

        pl.col("product_key")
        .n_unique()
        .alias("unique_price_series"),

        pl.col("week_start")
        .min()
        .alias("first_date"),

        pl.col("week_start")
        .max()
        .alias("last_date"),

        pl.col("sell_price")
        .min()
        .alias("minimum_price"),

        pl.col("sell_price")
        .max()
        .alias("maximum_price"),

        pl.col("sell_price")
        .mean()
        .alias("average_price")
    ).to_dicts()[0]

    raw_size = PRICE_FILE.stat().st_size
    processed_size = OUTPUT_FILE.stat().st_size

    runtime = perf_counter() - start_time

    report = {
        "original_records": original_rows,
        "processed_records": prices.height,
        "invalid_records_removed": invalid_rows,
        "duplicate_records_removed": duplicate_rows,
        "unmatched_calendar_records": unmatched_rows,
        "unique_products": statistics["unique_products"],
        "unique_stores": statistics["unique_stores"],
        "unique_price_series": statistics[
            "unique_price_series"
        ],
        "first_date": str(statistics["first_date"]),
        "last_date": str(statistics["last_date"]),
        "minimum_price_usd": statistics["minimum_price"],
        "maximum_price_usd": statistics["maximum_price"],
        "average_price_usd": round(
            statistics["average_price"], 2
        ),
        "raw_size_mb": round(
            raw_size / 1024**2, 2
        ),
        "processed_size_mb": round(
            processed_size / 1024**2, 2
        ),
        "compression_ratio": round(
            raw_size / processed_size, 2
        ),
        "storage_reduction_percent": round(
            (1 - processed_size / raw_size) * 100, 2
        ),
        "runtime_seconds": round(runtime, 3),
        "records_per_second": round(
            original_rows / runtime
        )
    }

    print("\n=== PRICE INGESTION RESULTS ===\n")

    for key, value in report.items():

        if isinstance(value, (int, float)):
            print(f"{key}: {value:,}")
        else:
            print(f"{key}: {value}")

    with open(REPORT_FILE, "w") as file:
        json.dump(report, file, indent=4)

    print(f"\nData saved to: {OUTPUT_FILE}")
    print(f"Report saved to: {REPORT_FILE}")

    return report


if __name__ == "__main__":
    ingest_prices()
