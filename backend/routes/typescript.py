from typing import Literal

from fastapi import APIRouter

from pydantic import BaseModel, Field

from backend.services.typescript_ast import analyze_typescript, compare_typescript


router = APIRouter(prefix="/api/v1", tags=["TypeScript AST"])


class TypeScriptAnalysisRequest(BaseModel):
    source: str = Field(..., max_length=1024 * 1024)


@router.post("/analyze-typescript")
async def analyze_typescript_endpoint(
    request: TypeScriptAnalysisRequest,
):
    return analyze_typescript(request.source)



class TypeScriptComparisonRequest(BaseModel):
    old_source: str = Field(..., max_length=1024 * 1024)
    new_source: str = Field(..., max_length=1024 * 1024)
    direction: Literal["request", "response"] = "request"


@router.post("/compare-typescript")
async def compare_typescript_endpoint(
    request: TypeScriptComparisonRequest,
):
    return compare_typescript(
        request.old_source,
        request.new_source,
        direction=request.direction,
    )
