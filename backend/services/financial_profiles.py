from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.orm import Session

from backend.services.analytics import (
    get_financial_summary,
)

from optimizer import FinancialProfile


def derive_financial_profile(
    db: Session,
    user_id: UUID,
    currency: str,
    lookback_months: int,
    monthly_savings: int,
    current_balance: int,
    as_of: datetime | None = None,
):

    if not 1 <= lookback_months <= 12:

        raise ValueError(
            "Lookback must be between 1 and 12 months."
        )

    if monthly_savings < 0 or current_balance < 0:

        raise ValueError(
            "Savings and balance cannot be negative."
        )

    now = as_of or datetime.now(timezone.utc)

    if now.utcoffset() is None:

        raise ValueError(
            "Reference date must be timezone-aware."
        )

    now = now.astimezone(timezone.utc)

    end_date = datetime(
        now.year,
        now.month,
        1,
        tzinfo=timezone.utc,
    )

    month_index = (
        end_date.year * 12
        + end_date.month
        - 1
        - lookback_months
    )

    start_year, start_month = divmod(
        month_index,
        12,
    )

    start_date = datetime(
        start_year,
        start_month + 1,
        1,
        tzinfo=timezone.utc,
    )

    summaries = get_financial_summary(
        db,
        user_id,
        start_date,
        end_date,
    )

    matching_summary = next(
        (
            summary
            for summary in summaries
            if summary["currency"] == currency
        ),
        None,
    )

    if matching_summary is None:

        raise ValueError(
            "No transaction history for the selected "
            "currency and reporting period."
        )

    total_income = matching_summary[
        "income_minor"
    ]

    total_expenses = matching_summary[
        "expenses_minor"
    ]

    average_income = (
        total_income // lookback_months
    )

    average_expenses = (
        total_expenses + lookback_months - 1
    ) // lookback_months

    profile = FinancialProfile(
        monthly_income=average_income,
        essential_expenses=average_expenses,
        monthly_savings=monthly_savings,
        current_balance=current_balance,
    )

    return {
        "currency": currency,
        "lookback_months": lookback_months,
        "start_date": start_date,
        "end_date": end_date,
        "transaction_count": matching_summary[
            "transaction_count"
        ],
        "total_income_minor": total_income,
        "total_expenses_minor": total_expenses,
        "profile": profile,
    }