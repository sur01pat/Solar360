import json
import os
import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin_tenants import router as admin_tenants_router
from app.api.auth import router as auth_router
from app.api.customers import router as customers_router
from app.api.dashboard import router as dashboard_router
from app.api.designs import router as designs_router
from app.api.exports import router as exports_router
from app.api.inventory import router as inventory_router
from app.api.leads import router as leads_router
from app.api.projects import router as projects_router
from app.api.registration import router as registration_router
from app.api.proposals import router as proposals_router
from app.api.search import router as search_router
from app.api.surveys import router as surveys_router
from app.api.tax_rates import router as tax_rates_router
from app.api.users import router as users_router

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger("solar360")

app = FastAPI(
    title="Solar360 API",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

allowed_origins = [
    "https://solar360-dev.iblm.in",
    "https://solar360.iblm.in",
]

if os.getenv("ENVIRONMENT") == "staging":
    staging_origin = os.getenv("FRONTEND_BASE_URL", "").rstrip("/")
    if staging_origin:
        allowed_origins.append(staging_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(designs_router)
app.include_router(leads_router)
app.include_router(customers_router)
app.include_router(admin_tenants_router)
app.include_router(users_router)
app.include_router(tax_rates_router)
app.include_router(proposals_router)
app.include_router(search_router)
app.include_router(exports_router)
app.include_router(projects_router)
app.include_router(surveys_router)
app.include_router(inventory_router)
app.include_router(registration_router)

@app.middleware("http")
async def request_logging(request: Request, call_next):
    request_id = str(uuid.uuid4())
    start_time = time.perf_counter()

    request.state.request_id = request_id

    response = await call_next(request)

    duration = round((time.perf_counter() - start_time) * 1000, 2)

    logger.info(
        json.dumps({
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration,
            "request_id": request_id,
        })
    )

    response.headers["X-Request-ID"] = request_id

    return response


@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception,
):
    request_id = getattr(request.state, "request_id", "unknown")

    logger.exception(
        "Unhandled exception request_id=%s",
        request_id,
    )

    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred.",
                "request_id": request_id,
                "details": {},
            }
        },
    )


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "version": "0.1.0",
        "environment": os.getenv("ENVIRONMENT", "local"),
    }

