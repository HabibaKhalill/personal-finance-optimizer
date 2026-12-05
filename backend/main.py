from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from sqlalchemy.exc import SQLAlchemyError

from backend.config import settings

from backend.database import (
    engine,
    check_database_connection,
)

from backend.routers import (
    resources,
    transactions,
    analytics,
    optimization,
    personalized,
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    print("Starting FinPilot API...")

    if not check_database_connection():

        raise RuntimeError(
            "Database connection failed."
        )

    print("PostgreSQL connection verified.")

    try:

        yield

    finally:

        engine.dispose()

        print("FinPilot API stopped.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Predictive Financial Intelligence "
        "and Purchase Optimization Platform"
    ),
    lifespan=lifespan,
)


app.include_router(
    resources.router,
    prefix="/api/v1",
)

app.include_router(
    transactions.router,
    prefix="/api/v1",
)

app.include_router(
    analytics.router,
    prefix="/api/v1",
)

app.include_router(
    optimization.router,
    prefix="/api/v1",
)

app.include_router(
    personalized.router,
    prefix="/api/v1",
)


@app.get("/", tags=["System"])
def root():

    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "description": (
            "Predictive Financial Intelligence "
            "and Purchase Optimization Platform"
        ),
        "documentation": "/docs",
    }


@app.get("/health", tags=["System"])
def health_check():

    try:

        healthy = check_database_connection()

    except SQLAlchemyError as exc:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        ) from exc

    if not healthy:

        raise HTTPException(
            status_code=503,
            detail="Database unavailable.",
        )

    return {
        "status": "healthy",
        "database": "connected",
        "version": settings.app_version,
    }