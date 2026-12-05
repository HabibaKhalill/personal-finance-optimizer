from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
)

from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User

from backend.optimization_schemas import (
    OptimizationRequest,
    OptimizationResponse,
    FinancialProfileInput,
    WishlistItemInput,
)

from backend.services.financial_profiles import (
    derive_financial_profile,
)

from backend.routers.optimization import (
    create_purchase_plan,
)


router = APIRouter(
    prefix="/optimization",
    tags=["Purchase Optimization"],
)


class PersonalizedOptimizationRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    user_id: UUID

    currency: str = Field(
        default="GBP",
        pattern=r"^[A-Z]{3}$",
    )

    lookback_months: int = Field(
        default=3,
        ge=1,
        le=12,
        strict=True,
    )

    monthly_savings: int = Field(
        ge=0,
        le=10**12,
        strict=True,
    )

    current_balance: int = Field(
        ge=0,
        le=10**12,
        strict=True,
    )

    months: int = Field(
        default=6,
        ge=1,
        le=12,
        strict=True,
    )

    wishlist: list[WishlistItemInput] = Field(
        max_length=50,
    )


class PersonalizedOptimizationResponse(BaseModel):

    financial_profile: FinancialProfileInput

    historical_period: dict

    optimization: OptimizationResponse


@router.post(
    "/personalized",
    response_model=PersonalizedOptimizationResponse,
)
def personalized_optimization(
    payload: PersonalizedOptimizationRequest,
    db: Session = Depends(get_db),
):

    if db.get(User, payload.user_id) is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        historical_data = derive_financial_profile(
            db=db,
            user_id=payload.user_id,
            currency=payload.currency,
            lookback_months=payload.lookback_months,
            monthly_savings=payload.monthly_savings,
            current_balance=payload.current_balance,
        )

        profile = historical_data["profile"]

        financial_profile = FinancialProfileInput(
            monthly_income=profile.monthly_income,
            essential_expenses=profile.essential_expenses,
            monthly_savings=profile.monthly_savings,
            current_balance=profile.current_balance,
        )

        optimization_request = OptimizationRequest(
            currency=payload.currency,
            profile=financial_profile,
            wishlist=payload.wishlist,
            months=payload.months,
        )

    except ValidationError as exc:

        raise HTTPException(
            status_code=422,
            detail=exc.errors(
                include_context=False,
                include_url=False,
                include_input=False,
            ),
        ) from exc

    except ValueError as exc:

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    # Release the database connection before
    # running the computational optimizer.
    db.rollback()

    result = create_purchase_plan(
        optimization_request
    )

    return PersonalizedOptimizationResponse(
        financial_profile=financial_profile,
        historical_period={
            "currency": historical_data["currency"],
            "lookback_months": historical_data[
                "lookback_months"
            ],
            "start_date": historical_data[
                "start_date"
            ].isoformat(),
            "end_date": historical_data[
                "end_date"
            ].isoformat(),
            "transaction_count": historical_data[
                "transaction_count"
            ],
            "total_income_minor": historical_data[
                "total_income_minor"
            ],
            "total_expenses_minor": historical_data[
                "total_expenses_minor"
            ],
        },
        optimization=result,
    )