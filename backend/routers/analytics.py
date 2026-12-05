
from uuid import UUID

from fastapi import (
    APIRouter,
    HTTPException,
)

from pydantic import AwareDatetime

from backend.database import SessionLocal

from backend.api_schemas import (
    FinancialSummaryResponse,
    CategoryBreakdownResponse,
    MonthlyCashFlowResponse,
)

from backend.services.analytics import (
    get_financial_summary,
    get_category_breakdown,
    get_monthly_cash_flow,
)


router = APIRouter(
    prefix="/analytics",
    tags=["Financial Analytics"],
)


def execute_analytics(
    function,
    response_model,
    user_id,
    start_date,
    end_date,
):
    try:
        with SessionLocal() as db:
            results = function(
                db,
                user_id,
                start_date,
                end_date,
            )

            validated_results = [
                response_model.model_validate(result)
                for result in results
            ]

        return validated_results

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


@router.get(
    "/summary",
    response_model=list[
        FinancialSummaryResponse
    ],
)
def financial_summary(
    user_id: UUID,
    start_date: AwareDatetime,
    end_date: AwareDatetime,
):
    return execute_analytics(
        get_financial_summary,
        FinancialSummaryResponse,
        user_id,
        start_date,
        end_date,
    )


@router.get(
    "/categories",
    response_model=list[
        CategoryBreakdownResponse
    ],
)
def category_breakdown(
    user_id: UUID,
    start_date: AwareDatetime,
    end_date: AwareDatetime,
):
    return execute_analytics(
        get_category_breakdown,
        CategoryBreakdownResponse,
        user_id,
        start_date,
        end_date,
    )


@router.get(
    "/monthly",
    response_model=list[
        MonthlyCashFlowResponse
    ],
)
def monthly_cash_flow(
    user_id: UUID,
    start_date: AwareDatetime,
    end_date: AwareDatetime,
):
    return execute_analytics(
        get_monthly_cash_flow,
        MonthlyCashFlowResponse,
        user_id,
        start_date,
        end_date,
    )
