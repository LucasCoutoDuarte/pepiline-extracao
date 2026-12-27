import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.core.errors import AppError
from app.routes import documents, health, providers

logger = logging.getLogger(__name__)

app = FastAPI(title="StructDoc API", version="1.0.0")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(providers.router, prefix="/api/v1")


@app.exception_handler(AppError)
def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        {"code": exc.code, "detail": exc.message, **exc.extra}, status_code=exc.status_code
    )


@app.exception_handler(OperationalError)
def handle_database_error(_: Request, exc: OperationalError) -> JSONResponse:
    logger.error("Banco de dados indisponível: %s", exc)
    return JSONResponse(
        {"code": "DATABASE_UNAVAILABLE", "detail": "O banco de dados está indisponível."},
        status_code=503,
    )
