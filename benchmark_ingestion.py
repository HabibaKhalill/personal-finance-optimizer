import argparse
import json
import math
import platform
import random

from datetime import datetime, timezone, timedelta
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from sqlalchemy import select, func, delete

from backend.database import SessionLocal

from backend.models import (
    User,
    Account,
    Category,
    Transaction,
)

from backend.schemas import TransactionCreate

from backend.services.transactions import ingest_batch
from backend.services.bulk_ingestion import ingest_bulk


def create_benchmark_data(profile_count):

    profiles = []

    with SessionLocal.begin() as db:

        for index in range(profile_count):

            user_id = uuid4()
            account_id = uuid4()
            expense_id = uuid4()
            income_id = uuid4()

            db.add(
                User(
                    id=user_id,
                    name=f"Benchmark User {index}",
                )
            )

            profiles.append({
                "user_id": user_id,
                "account_id": account_id,
                "expense_id": expense_id,
                "income_id": income_id,
            })

        db.flush()

        for profile in profiles:

            db.add(
                Account(
                    id=profile["account_id"],
                    user_id=profile["user_id"],
                    name="Benchmark Account",
                    currency="GBP",
                )
            )

            db.add_all([
                Category(
                    id=profile["expense_id"],
                    user_id=profile["user_id"],
                    name="General Spending",
                    type="expense",
                ),
                Category(
                    id=profile["income_id"],
                    user_id=profile["user_id"],
                    name="Income",
                    type="income",
                ),
            ])

    return profiles


def generate_batch(
    start,
    size,
    profiles,
    rng,
):

    transactions = []

    base_date = datetime(
        2025, 1, 1,
        tzinfo=timezone.utc,
    )

    for index in range(start, start + size):

        profile = rng.choice(profiles)

        is_income = rng.random() < 0.15

        transaction = TransactionCreate(
            user_id=profile["user_id"],
            account_id=profile["account_id"],

            category_id=(
                profile["income_id"]
                if is_income
                else profile["expense_id"]
            ),

            external_id=f"benchmark-{index}",

            amount_minor=rng.randint(
                100,
                300000 if is_income else 50000,
            ),

            type=(
                "income"
                if is_income
                else "expense"
            ),

            description="Synthetic benchmark transaction",

            occurred_at=base_date + timedelta(
                seconds=rng.randint(
                    0,
                    365 * 24 * 60 * 60,
                )
            ),
        )

        transactions.append(transaction)

    return transactions


def percentile(values, percentage):

    ordered = sorted(values)

    index = max(
        0,
        math.ceil(
            len(ordered) * percentage / 100
        ) - 1,
    )

    return ordered[index]


def verify_records(profiles):

    user_ids = [
        profile["user_id"]
        for profile in profiles
    ]

    with SessionLocal() as db:

        total = db.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(
                Transaction.user_id.in_(user_ids)
            )
        )

        duplicates = (
            select(
                Transaction.account_id,
                Transaction.external_id,
            )
            .where(
                Transaction.user_id.in_(user_ids)
            )
            .group_by(
                Transaction.account_id,
                Transaction.external_id,
            )
            .having(func.count() > 1)
            .subquery()
        )

        duplicate_count = db.scalar(
            select(func.count())
            .select_from(duplicates)
        )

    return total, duplicate_count


def cleanup(profiles):

    user_ids = [
        profile["user_id"]
        for profile in profiles
    ]

    with SessionLocal.begin() as db:

        db.execute(
            delete(Transaction).where(
                Transaction.user_id.in_(user_ids)
            )
        )

        db.execute(
            delete(Category).where(
                Category.user_id.in_(user_ids)
            )
        )

        db.execute(
            delete(Account).where(
                Account.user_id.in_(user_ids)
            )
        )

        db.execute(
            delete(User).where(
                User.id.in_(user_ids)
            )
        )


def run_benchmark(
    count,
    batch_size,
    profile_count,
    strategy,
    seed,
):

    print("\nFINPILOT INGESTION BENCHMARK")
    print("=" * 50)

    print(f"Transactions: {count:,}")
    print(f"Batch size: {batch_size:,}")
    print(f"Profiles: {profile_count:,}")
    print(f"Strategy: {strategy}")
    print(f"Seed: {seed}")

    profiles = create_benchmark_data(
        profile_count
    )

    ingestion_function = (
        ingest_bulk
        if strategy == "bulk"
        else ingest_batch
    )

    rng = random.Random(seed)

    inserted = 0
    duplicates = 0

    generation_seconds = 0
    ingestion_seconds = 0

    batch_latencies = []

    benchmark_start = perf_counter()

    try:

        for start in range(0, count, batch_size):

            size = min(
                batch_size,
                count - start,
            )

            generation_start = perf_counter()

            batch = generate_batch(
                start,
                size,
                profiles,
                rng,
            )

            generation_seconds += (
                perf_counter() - generation_start
            )

            ingestion_start = perf_counter()

            with SessionLocal.begin() as db:

                result = ingestion_function(
                    db,
                    batch,
                )

            elapsed = (
                perf_counter() - ingestion_start
            )

            ingestion_seconds += elapsed

            batch_latencies.append(
                elapsed * 1000
            )

            inserted += result.inserted
            duplicates += result.duplicates

            processed = start + size

            if (
                processed % 10000 == 0
                or processed == count
            ):

                throughput = (
                    inserted / ingestion_seconds
                )

                print(
                    f"Processed {processed:,}/{count:,}"
                    f" | {throughput:,.0f} records/sec",
                    flush=True,
                )

        total_seconds = (
            perf_counter() - benchmark_start
        )

        print("\nVerifying database records...")

        stored_records, duplicate_groups = (
            verify_records(profiles)
        )

        if stored_records != count:
            raise RuntimeError(
                "Stored record count mismatch"
            )

        if duplicate_groups != 0:
            raise RuntimeError(
                "Duplicate records detected"
            )

        # Replay the first batch to verify idempotency.

        replay_rng = random.Random(seed)

        replay_batch = generate_batch(
            0,
            min(batch_size, count),
            profiles,
            replay_rng,
        )

        replay_start = perf_counter()

        with SessionLocal.begin() as db:

            replay_result = ingestion_function(
                db,
                replay_batch,
            )

        replay_seconds = (
            perf_counter() - replay_start
        )

        if replay_result.inserted != 0:
            raise RuntimeError(
                "Replay inserted duplicate records"
            )

        if replay_result.duplicates != len(replay_batch):
            raise RuntimeError(
                "Replay duplicate count mismatch"
            )

        final_count, final_duplicate_groups = (
            verify_records(profiles)
        )

        if (
            final_count != count
            or final_duplicate_groups != 0
        ):
            raise RuntimeError(
                "Database integrity check failed"
            )

        report = {
            "strategy": strategy,
            "seed": seed,
            "requested_transactions": count,
            "profiles": profile_count,
            "batch_size": batch_size,
            "batches": len(batch_latencies),

            "inserted_transactions": inserted,
            "duplicates_during_initial_load": duplicates,

            "stored_records": final_count,
            "duplicate_key_groups": final_duplicate_groups,

            "generation_seconds": generation_seconds,
            "ingestion_seconds": ingestion_seconds,
            "generation_and_ingestion_seconds": total_seconds,

            "ingestion_records_per_second": (
                count / ingestion_seconds
            ),

            "end_to_end_records_per_second": (
                count / total_seconds
            ),

            "average_batch_latency_ms": (
                sum(batch_latencies)
                / len(batch_latencies)
            ),

            "p50_batch_latency_ms": percentile(
                batch_latencies, 50
            ),

            "p95_batch_latency_ms": percentile(
                batch_latencies, 95
            ),

            "p99_batch_latency_ms": percentile(
                batch_latencies, 99
            ),

            "replay_records": len(replay_batch),
            "replay_inserted": replay_result.inserted,
            "replay_duplicates": replay_result.duplicates,
            "replay_seconds": replay_seconds,

            "environment": {
                "platform": platform.platform(),
                "architecture": platform.machine(),
                "python_version": platform.python_version(),
            },
        }

        print("\nBENCHMARK RESULTS")
        print("=" * 50)

        print(json.dumps(report, indent=4))

        output = Path(
            f"ingestion_{strategy}_{count}"
            f"_batch{batch_size}"
            f"_profiles{profile_count}"
            f"_seed{seed}.json"
        )

        output.write_text(
            json.dumps(report, indent=4),
            encoding="utf-8",
        )

        print(f"\nResults saved to: {output}")

    finally:

        print("\nCleaning benchmark records...")

        cleanup(profiles)

        print("Cleanup complete.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--count",
        type=int,
        default=10000,
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
    )

    parser.add_argument(
        "--profiles",
        type=int,
        default=100,
    )

    parser.add_argument(
        "--strategy",
        choices=["individual", "bulk"],
        default="bulk",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    args = parser.parse_args()

    if args.count <= 0:
        parser.error("Count must be positive")

    if not 1 <= args.batch_size <= 1000:
        parser.error(
            "Batch size must be between 1 and 1000"
        )

    if args.profiles <= 0:
        parser.error("Profiles must be positive")

    run_benchmark(
        args.count,
        args.batch_size,
        args.profiles,
        args.strategy,
        args.seed,
    )