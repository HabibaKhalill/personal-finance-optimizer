from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    select,
    func,
    case,
)
from sqlalchemy.orm import Session

from backend.models import (
    Account,
    Category,
    Transaction,
)


def validate_period(
    start_date: datetime,
    end_date: datetime,
):

    if (
        start_date.utcoffset() is None
        or end_date.utcoffset() is None
    ):
        raise ValueError(
            "Dates must be timezone-aware."
        )

    if start_date >= end_date:
        raise ValueError(
            "Start date must precede end date."
        )


def get_financial_summary(
    db: Session,
    user_id: UUID,
    start_date: datetime,
    end_date: datetime,
):

    validate_period(start_date, end_date)

    statement = (
        select(
            Account.currency,

            func.coalesce(
                func.sum(
                    case(
                        (
                            Transaction.type == "income",
                            Transaction.amount_minor,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("income"),

            func.coalesce(
                func.sum(
                    case(
                        (
                            Transaction.type == "expense",
                            Transaction.amount_minor,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("expenses"),

            func.count(
                Transaction.id
            ).label("transaction_count"),
        )

        .join(
            Account,
            Account.id == Transaction.account_id,
        )

        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at < end_date,
        )

        .group_by(Account.currency)
        .order_by(Account.currency)
    )

    rows = db.execute(statement).all()

    summaries = []

    for row in rows:

        income = int(row.income)
        expenses = int(row.expenses)

        net_cash_flow = income - expenses

        savings_rate = (
            round(net_cash_flow / income * 100, 2)
            if income > 0
            else None
        )

        summaries.append({
            "currency": row.currency,
            "income_minor": income,
            "expenses_minor": expenses,
            "net_cash_flow_minor": net_cash_flow,
            "savings_rate_percent": savings_rate,
            "transaction_count": row.transaction_count,
        })

    return summaries


def get_category_breakdown(
    db: Session,
    user_id: UUID,
    start_date: datetime,
    end_date: datetime,
):

    validate_period(start_date, end_date)

    statement = (
        select(
            Account.currency,

            Category.id.label("category_id"),
            Category.name.label("category"),

            func.sum(
                Transaction.amount_minor
            ).label("total"),

            func.count(
                Transaction.id
            ).label("transaction_count"),
        )

        .join(
            Account,
            Account.id == Transaction.account_id,
        )

        .join(
            Category,
            Category.id == Transaction.category_id,
        )

        .where(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at < end_date,
        )

        .group_by(
            Account.currency,
            Category.id,
            Category.name,
        )

        .order_by(
            Account.currency,
            func.sum(
                Transaction.amount_minor
            ).desc(),
            Category.id,
        )
    )

    rows = db.execute(statement).all()

    currency_totals = {}

    for row in rows:

        currency_totals[row.currency] = (
            currency_totals.get(row.currency, 0)
            + int(row.total)
        )

    breakdown = []

    for row in rows:

        total = int(row.total)

        percentage = round(
            total
            / currency_totals[row.currency]
            * 100,
            2,
        )

        breakdown.append({
            "currency": row.currency,
            "category_id": str(row.category_id),
            "category": row.category,
            "total_minor": total,
            "percentage": percentage,
            "transaction_count": row.transaction_count,
        })

    return breakdown


def get_monthly_cash_flow(
    db: Session,
    user_id: UUID,
    start_date: datetime,
    end_date: datetime,
):

    validate_period(start_date, end_date)

    month = func.date_trunc(
        "month",
        func.timezone(
            "UTC",
            Transaction.occurred_at,
        ),
    )

    statement = (
        select(
            month.label("month"),

            Account.currency,

            func.sum(
                case(
                    (
                        Transaction.type == "income",
                        Transaction.amount_minor,
                    ),
                    else_=0,
                )
            ).label("income"),

            func.sum(
                case(
                    (
                        Transaction.type == "expense",
                        Transaction.amount_minor,
                    ),
                    else_=0,
                )
            ).label("expenses"),

            func.count(
                Transaction.id
            ).label("transaction_count"),
        )

        .join(
            Account,
            Account.id == Transaction.account_id,
        )

        .where(
            Transaction.user_id == user_id,
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at < end_date,
        )

        .group_by(
            month,
            Account.currency,
        )

        .order_by(
            month,
            Account.currency,
        )
    )

    rows = db.execute(statement).all()

    return [
        {
            "month": row.month.strftime("%Y-%m"),
            "currency": row.currency,
            "income_minor": int(row.income),
            "expenses_minor": int(row.expenses),
            "net_cash_flow_minor": (
                int(row.income)
                - int(row.expenses)
            ),
            "transaction_count": row.transaction_count,
        }
        for row in rows
    ]