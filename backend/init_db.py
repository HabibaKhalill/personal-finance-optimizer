from sqlalchemy import inspect

from backend.database import (
    Base,
    engine,
    check_database_connection,
)

from backend import models


def initialize_database():
    print("Connecting to PostgreSQL...")

    if not check_database_connection():
        raise RuntimeError(
            "Database connection failed"
        )

    print("Database connection successful.")

    print("Creating database tables...")

    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)

    tables = sorted(inspector.get_table_names())

    print("\nDatabase tables:")

    for table in tables:
        print(f"  - {table}")

    print(f"\nTotal tables: {len(tables)}")
    print("Database initialization complete.")


if __name__ == "__main__":
    initialize_database()