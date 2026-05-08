from contextlib import asynccontextmanager
from fastapi import FastAPI, Response
from prometheus_client import CONTENT_TYPE_LATEST

from app.core.config import get_settings
from app.core.metrics import prometheus_response_bytes
from app.db.database import init_db
from app.api.routes_auth import router as auth_router
from app.api.routes_reports import router as reports_router
from app.api.routes_alerts import router as alerts_router
from app.api.routes_models import router as models_router
from app.api.routes_monitoring import router as monitoring_router
from app.api.routes_operations import router as operations_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    description="AI Powered Alert Management API for Banking MIS Platform",
    version="2.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": settings.app_name, "environment": settings.environment, "version": "2.0.0"}


@app.get("/metrics")
def prometheus_metrics():
    return Response(content=prometheus_response_bytes(), media_type=CONTENT_TYPE_LATEST)


app.include_router(auth_router)
app.include_router(reports_router)
app.include_router(alerts_router)
app.include_router(models_router)
app.include_router(monitoring_router)
app.include_router(operations_router)
