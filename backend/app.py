import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.comparison import router as comparison_router
from backend.routes.validation import router as validation_router
from backend.routes.typescript import router as typescript_router
from backend.routes.ai import router as ai_router

app = FastAPI(
    title="API Contract Guardian",
    description=(
        "Validate OpenAPI specifications and ZIP bundles with external references, "
        "detect breaking changes between API versions, analyze TypeScript API "
        "compatibility, and generate AI-powered impact explanations and suggested fixes."
    ),
    version="1.0.0",
)


allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(validation_router)
app.include_router(comparison_router)
app.include_router(typescript_router)
app.include_router(ai_router)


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
