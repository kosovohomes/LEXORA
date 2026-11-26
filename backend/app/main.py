from fastapi import FastAPI

from app.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "LEXORA development API. Legal content endpoints will be added "
        "only after source provenance and validation workflows are implemented."
    ),
)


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
