
from pathlib import Path

import polars as pl


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "processed"


def inspect_history():

    prices = pl.read_parquet(
        DATA_DIR / "price_history.parquet"
    )

    events = pl.read_parquet(
        DATA_DIR / "price_events.parquet"
    )

    print("\n=== DATA INTEGRITY ===\n")

    print(f"Price records: {prices.height:,}")

    print("\nSchema:")
    print(prices.schema)

    print("\n=== PRICE SERIES LENGTH ===\n")

    lengths = prices.group_by(
        "product_key"
    ).agg(
        pl.len().alias("weeks")
    )

    print(
        lengths.select(
            pl.col("weeks").min().alias("minimum"),
            pl.col("weeks").median().alias("median"),
            pl.col("weeks").mean().alias("average"),
            pl.col("weeks").max().alias("maximum")
        )
    )

    print("\n=== ELIGIBLE PRICE SERIES ===\n")

    for weeks in [12, 26, 52, 104]:

        eligible = lengths.filter(
            pl.col("weeks") >= weeks
        ).height

        print(
            f"At least {weeks} weeks: "
            f"{eligible:,} series"
        )

    print("\n=== LARGEST HISTORICAL PRICE DROPS ===\n")

    largest_drops = (
        events
        .filter(pl.col("event_type") == "discount")
        .sort("price_change_pct")
        .head(10)
        .select(
            "product_key",
            "week_start",
            "previous_price_cents",
            "price_cents",
            (
                -pl.col("price_change_pct") * 100
            ).round(2).alias("discount_percent")
        )
    )

    with pl.Config(
        tbl_rows=20,
        tbl_cols=10,
        tbl_width_chars=150
    ):
        print(largest_drops)

    print("\n=== HISTORICAL DISCOUNT DISTRIBUTION ===\n")

    discounts = events.filter(
        pl.col("event_type") == "discount"
    )

    for threshold in [10, 20, 30, 50, 75, 90, 95, 99]:

        count = discounts.filter(
            pl.col("price_change_pct")
            <= -(threshold / 100)
        ).height

        print(
            f"Discounts >= {threshold}%: "
            f"{count:,}"
        )

    print("\n=== PRICE SERIES EXAMPLE ===\n")

    example = (
        prices
        .filter(
            pl.col("product_key")
            == "CA_1:HOBBIES_1_001"
        )
        .sort("week_start")
        .select(
            "week_start",
            "sell_price",
            "price_cents"
        )
        .head(15)
    )

    print(example)


if __name__ == "__main__":
    inspect_history()
