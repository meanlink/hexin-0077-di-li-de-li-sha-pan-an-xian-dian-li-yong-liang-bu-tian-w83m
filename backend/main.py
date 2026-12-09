from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core import audit, auth_routes, errors, jobs, runtime_routes
from core.bootstrap import migrate
from core.config import PROJECT_ID, SEED_DEMO
from core.idempotency import ReplayedRequest
from core.request_context import RequestContextMiddleware
from domain.routes import router
from scripts.seed_demo import demo


@asynccontextmanager
async def lifespan(_app):
    migrate()
    if SEED_DEMO:
        try:
            demo()
        except Exception:
            logging.getLogger(__name__).exception("Demo data could not be installed")
    yield


app = FastAPI(
    title="堤粒 · 地理沙盘岸线垫粒用量与补填", version="1.0.0", lifespan=lifespan,
    docs_url=None, redoc_url=None,
)


@app.exception_handler(ReplayedRequest)
async def _replay(_request: Request, exc: ReplayedRequest):
    return JSONResponse(
        status_code=exc.status_code, content=exc.body,
        headers={"X-Idempotent-Replay": "true"},
    )


app.add_middleware(audit.AuditMiddleware)
app.add_middleware(RequestContextMiddleware)
errors.install(app)
for api in (runtime_routes.router, auth_routes.router, jobs.router, audit.router, router):
    app.include_router(api)
