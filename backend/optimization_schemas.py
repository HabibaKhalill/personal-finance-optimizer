
from typing import Annotated

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator,
)


PriceMinor = Annotated[
    int,
    Field(
        gt=0,
        le=10**9,
        strict=True,
    ),
]


class FinancialProfileInput(BaseModel):

    model_config = ConfigDict(extra="forbid")

    monthly_income: int = Field(
        ge=0, le=10**12, strict=True
    )

    essential_expenses: int = Field(
        ge=0, le=10**12, strict=True
    )

    monthly_savings: int = Field(
        ge=0, le=10**12, strict=True
    )

    current_balance: int = Field(
        default=0, ge=0, le=10**12, strict=True
    )


class WishlistItemInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    price: PriceMinor = Field(
        description="Reference price in minor currency units."
    )

    priority: int = Field(
        ge=1, le=5, strict=True
    )

    deadline: int = Field(
        ge=1, le=12, strict=True
    )

    monthly_prices: list[PriceMinor] | None = Field(
        default=None,
        max_length=12,
        description=(
            "Hypothetical monthly price trajectory used "
            "for scenario simulation. These values are "
            "not live prices or guaranteed forecasts. "
            "If omitted, the reference price remains constant."
        ),
    )


class OptimizationRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    currency: str = Field(
        default="GBP",
        pattern=r"^[A-Z]{3}$",
    )

    profile: FinancialProfileInput

    wishlist: list[WishlistItemInput] = Field(
        max_length=50,
    )

    months: int = Field(
        default=6,
        ge=1,
        le=12,
        strict=True,
    )

    @model_validator(mode="after")
    def validate_wishlist(self):

        names = set()

        for item in self.wishlist:

            if item.name.casefold() in names:
                raise ValueError(
                    "Wishlist item names must be unique."
                )

            names.add(item.name.casefold())

            if item.deadline > self.months:
                raise ValueError(
                    "Item deadline exceeds planning horizon."
                )

            if item.monthly_prices is not None:

                if len(item.monthly_prices) != self.months:
                    raise ValueError(
                        "Monthly price scenario must match "
                        "the planning horizon."
                    )

        return self


class ScheduledPurchase(BaseModel):

    name: str
    price_minor: int
    priority: int
    deadline: int


class MonthlyPurchasePlan(BaseModel):

    month: int
    purchases: list[ScheduledPurchase]
    total_spending_minor: int
    remaining_balance_minor: int


class OptimizationResponse(BaseModel):

    currency: str
    feasible: bool
    strategy: str

    simulation: bool = True

    assumptions: list[str] = Field(
        default_factory=lambda: [
            "Income, essential expenses and protected savings "
            "remain constant throughout the planning horizon.",
            "Prices are supplied scenario values or constant "
            "reference prices, not live market predictions.",
            "Purchase decisions use only prices revealed up "
            "to each simulated decision period.",
            "All monetary values are expressed in minor "
            "currency units.",
        ]
    )

    monthly_available_budget_minor: int

    total_items: int
    purchased_items: int
    completion_rate_percent: float

    total_priority_score: int
    maximum_priority_score: int

    total_cost_minor: int
    final_balance_minor: int | None

    schedule: list[MonthlyPurchasePlan]
    unpurchased_items: list[str]

    runtime_ms: float
