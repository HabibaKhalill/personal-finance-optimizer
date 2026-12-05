
import argparse
import json
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import delete, select, func
from backend.database import SessionLocal
from backend.models import User, Account, Category, Transaction


MANIFEST = Path("http_benchmark_profiles.json")


def setup_profiles(count):

    if count < 1:
        raise ValueError("Profile count must be positive.")

    if MANIFEST.exists():
        raise RuntimeError(
            "Benchmark profiles already exist. "
            "Run cleanup before creating new profiles."
        )

    profiles = []

    for index in range(count):

        profiles.append({
            "user_id": str(uuid4()),
            "account_id": str(uuid4()),
            "expense_category_id": str(uuid4()),
            "income_category_id": str(uuid4()),
            "name": f"HTTP Benchmark User {index + 1}",
        })

    # Save identifiers before inserting records so cleanup
    # remains possible if setup is interrupted.
    MANIFEST.write_text(json.dumps(profiles, indent=2))

    with SessionLocal.begin() as db:

        db.add_all([
            User(
                id=UUID(p["user_id"]),
                name=p["name"],
            )
            for p in profiles
        ])

        db.flush()

        db.add_all([
            Account(
                id=UUID(p["account_id"]),
                user_id=UUID(p["user_id"]),
                name="Benchmark Account",
                currency="GBP",
            )
            for p in profiles
        ])

        for p in profiles:

            db.add(
                Category(
                    id=UUID(p["expense_category_id"]),
                    user_id=UUID(p["user_id"]),
                    name="Benchmark Expenses",
                    type="expense",
                )
            )

            db.add(
                Category(
                    id=UUID(p["income_category_id"]),
                    user_id=UUID(p["user_id"]),
                    name="Benchmark Income",
                    type="income",
                )
            )

    print(f"Created {count:,} benchmark users.")
    print(f"Created {count:,} accounts.")
    print(f"Created {count * 2:,} categories.")
    print(f"Profile manifest: {MANIFEST}")


def load_user_ids():

    if not MANIFEST.exists():
        raise RuntimeError("Benchmark manifest not found.")

    profiles = json.loads(MANIFEST.read_text())

    return [
        UUID(p["user_id"])
        for p in profiles
    ]


def verify_profiles():

    user_ids = load_user_ids()

    with SessionLocal() as db:

        total = db.scalar(
            select(func.count())
            .select_from(Transaction)
            .where(Transaction.user_id.in_(user_ids))
        )

        duplicate_groups = (
            select(
                Transaction.account_id,
                Transaction.external_id,
            )
            .where(Transaction.user_id.in_(user_ids))
            .group_by(
                Transaction.account_id,
                Transaction.external_id,
            )
            .having(func.count() > 1)
            .subquery()
        )

        duplicates = db.scalar(
            select(func.count())
            .select_from(duplicate_groups)
        )

    print("\nBenchmark database verification")
    print("-" * 40)
    print(f"Benchmark profiles: {len(user_ids):,}")
    print(f"Stored transactions: {total:,}")
    print(f"Duplicate transaction groups: {duplicates:,}")


def cleanup_profiles():

    user_ids = load_user_ids()

    with SessionLocal.begin() as db:

        db.execute(
            delete(Transaction)
            .where(Transaction.user_id.in_(user_ids))
        )

        db.execute(
            delete(Category)
            .where(Category.user_id.in_(user_ids))
        )

        db.execute(
            delete(Account)
            .where(Account.user_id.in_(user_ids))
        )

        db.execute(
            delete(User)
            .where(User.id.in_(user_ids))
        )

    MANIFEST.unlink()

    print("Benchmark records successfully removed.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=["setup", "verify", "cleanup"],
    )

    parser.add_argument(
        "--profiles",
        type=int,
        default=1000,
    )

    args = parser.parse_args()

    if args.action == "setup":
        setup_profiles(args.profiles)

    elif args.action == "verify":
        verify_profiles()

    elif args.action == "cleanup":
        cleanup_profiles()
