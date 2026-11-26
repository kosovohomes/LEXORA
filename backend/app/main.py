from fastapi import FastAPI

from app.api.routes.ingestion import router as ingestion_router
from app.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description=(
        "LEXORA development API. Legal content endpoints will be added "
        "only after source provenance and validation workflows are implemented. "
        "The /v1/ingestion endpoints are internal pipeline APIs: uploaded "
        "content is never presented as legally authoritative."
    ),
)

app.include_router(ingestion_router, prefix=settings.api_v1_prefix)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    # Landing info so the bare deployment domain answers with service
    # pointers instead of FastAPI's default 404 for the root path.
    return {
        "service": settings.app_name,
        "version": app.version,
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
        "jurisdictions": "/v1/countries",
    }


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "lexora-api", "environment": settings.app_env}


@app.get("/v1/countries", tags=["jurisdictions"])
def list_countries() -> dict[str, list[dict[str, str]]]:
    # Initial metadata only; not a claim of legal-corpus completeness.
    return {
        "items": [
            {
                "code": "JO",
                "name": "Jordan",
                "coverage_status": "initialization",
                "jurisdiction_model": "national",
            },
            {
                "code": "AE",
                "name": "United Arab Emirates",
                "coverage_status": "planned",
                "jurisdiction_model": "federal_and_emirate",
            },
            {
                "code": "KW",
                "name": "Kuwait",
                "coverage_status": "planned",
                "jurisdiction_model": "national",
            },
        ]
    }
