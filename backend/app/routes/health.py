import logging

from fastapi import APIRouter, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.routes.documents import AppSettings, DbSession
from app.schemas.api import HealthOut, LLMHealth

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthOut)
def health(db: DbSession, settings: AppSettings, response: Response) -> HealthOut:
    try:
        db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        logger.exception("Banco de dados indisponível")
        database = "unavailable"
        response.status_code = 503
    return HealthOut(
        status=database,
        database=database,
        llm=LLMHealth(configured=settings.llm_configured, model=settings.llm_model),
    )
