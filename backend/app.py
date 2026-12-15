from fastapi import FastAPI

from backend.routes.comparison import router as comparison_router
from backend.routes.validation import router as validation_router

app = FastAPI(
    title="API Contract Guardian",
    description=(
        "Validate OpenAPI specifications, validate ZIP bundles "
        "with external references, and detect breaking changes "
        "between API versions and API bundles."
    ),
    version="1.0.0",
)

app.include_router(validation_router)
app.include_router(comparison_router)


@app.get("/")
async def root():
    return {
        "name": "API Contract Guardian",
        "status": "running",
        "version": "1.0.0",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "api-contract-guardian",
    }
