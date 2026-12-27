import logging
from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.core.errors import AppError
from app.routes import documents, health, providers

logger = logging.getLogger(__name__)

app = FastAPI(title="StructDoc API", version="1.0.0")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(providers.router, prefix="/api/v1")


@app.middleware("http")
async def block_cross_site_writes(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Impede que outro site, aberto no navegador do usuário, grave ou exclua dados (CSRF)."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and _is_cross_site(request):
        return JSONResponse(
            {"code": "CROSS_SITE_REQUEST", "detail": "Requisição de outro site recusada."},
            status_code=403,
        )
    return await call_next(request)


def _is_cross_site(request: Request) -> bool:
    # Clientes que não são navegadores, como o curl, não enviam nenhum dos dois cabeçalhos.
    if fetch_site := request.headers.get("sec-fetch-site"):
        return fetch_site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return origin is not None and urlsplit(origin).netloc != request.headers.get("host")


# Sem login, só o endereço local protege os dados. Recusar outros nomes impede que um site aponte
# o próprio domínio para 127.0.0.1 e leia a API (DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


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
