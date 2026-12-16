import httpx

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.services.groq_service import (
    GroqAPIError,
    GroqInputTooLargeError,
    generate_ai_analysis,
)


router = APIRouter(prefix="/api/v1/ai", tags=["AI Analysis"])


class AIAnalysisRequest(BaseModel):
    backend_diff: str = Field(..., min_length=1, max_length=500_000)
    frontend_code: str = Field(..., min_length=1, max_length=500_000)


@router.post("/analyze")
async def analyze_api_compatibility(request: AIAnalysisRequest):
    try:
        return await generate_ai_analysis(
            backend_diff=request.backend_diff,
            frontend_code=request.frontend_code,
        )

    except GroqInputTooLargeError as exc:
        raise HTTPException(
            status_code=413,
            detail="AI input exceeds the 100,000-token limit. Reduce the supplied code or diff.",
        ) from exc

    except GroqAPIError as exc:
        if exc.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="Groq usage limit reached. Please try again later.",
            ) from exc

        raise HTTPException(
            status_code=502,
            detail="AI provider request failed.",
        ) from exc

    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="AI provider request timed out.",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to the AI provider.",
        ) from exc

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="AI service is not configured.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="AI provider returned an invalid response.",
        ) from exc
