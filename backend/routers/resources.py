from fastapi import APIRouter, Depends, HTTPException

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db

from backend.models import (
    User,
    Account,
    Category,
)

from backend.api_schemas import (
    UserCreate,
    UserResponse,
    AccountCreate,
    AccountResponse,
    CategoryCreate,
    CategoryResponse,
)


router = APIRouter(tags=["Resources"])


def persist_resource(db, resource):

    try:

        db.add(resource)
        db.commit()
        db.refresh(resource)

        return resource

    except IntegrityError as exc:

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Resource violates database constraints.",
        ) from exc


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=201,
)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
):

    user = User(
        **payload.model_dump()
    )

    return persist_resource(db, user)


@router.post(
    "/accounts",
    response_model=AccountResponse,
    status_code=201,
)
def create_account(
    payload: AccountCreate,
    db: Session = Depends(get_db),
):

    if db.get(User, payload.user_id) is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    account = Account(
        **payload.model_dump()
    )

    return persist_resource(db, account)


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=201,
)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
):

    if db.get(User, payload.user_id) is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    category = Category(
        **payload.model_dump()
    )

    return persist_resource(db, category)