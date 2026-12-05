from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Transaction

from backend.schemas import (
    TransactionCreate,
    TransactionResponse,
    TransactionResult,
    TransactionBatchCreate,
    TransactionBatchResult,
)

from backend.services.transactions import (
    ingest_transaction,
    IdempotencyConflictError,
)

from backend.services.bulk_ingestion import (
    ingest_bulk,
)


router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


@router.post(
    "",
    response_model=TransactionResult,
    status_code=201,
    responses={
        200: {
            "description": "Existing transaction replay"
        },
        409: {
            "description": "Transaction conflict"
        },
    },
)
def create_transaction(
    payload: TransactionCreate,
    response: Response,
    db: Session = Depends(get_db),
):

    try:

        result = ingest_transaction(
            db,
            payload,
        )

        db.commit()

        response.status_code = (
            201 if result.created else 200
        )

        return result

    except IdempotencyConflictError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Transaction violates database constraints.",
        ) from exc


@router.post(
    "/batch",
    response_model=TransactionBatchResult,
)
def create_transaction_batch(
    payload: TransactionBatchCreate,
    db: Session = Depends(get_db),
):

    try:

        result = ingest_bulk(
            db,
            payload.transactions,
        )

        db.commit()

        return result

    except IdempotencyConflictError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Batch violates database constraints.",
        ) from exc


@router.get(
    "",
    response_model=list[TransactionResponse],
)
def list_transactions(
    user_id: UUID,
    account_id: UUID | None = None,
    limit: int = Query(
        default=100,
        ge=1,
        le=1000,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
):

    statement = select(Transaction).where(
        Transaction.user_id == user_id
    )

    if account_id is not None:

        statement = statement.where(
            Transaction.account_id == account_id
        )

    statement = (
        statement
        .order_by(
            Transaction.occurred_at.desc(),
            Transaction.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )

    return db.execute(
        statement
    ).scalars().all()