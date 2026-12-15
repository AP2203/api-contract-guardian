import json

import yaml
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.services.contract_diff import compare_openapi_specs
from backend.services.openapi_validator import validate_openapi_content
from backend.services.bundle_comparison_service import (
    BundleValidationError,
    compare_openapi_bundles,
)


router = APIRouter(prefix="/api/v1", tags=["Comparison"])

MAX_FILE_SIZE = 5 * 1024 * 1024


async def load_uploaded_spec(file: UploadFile, label: str) -> dict:
    content = await file.read(MAX_FILE_SIZE + 1)
    filename = file.filename or ""

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"{label} file exceeds the 5 MB limit.",
        )

    try:
        decoded_content = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail=f"{label} file must contain valid UTF-8 text.",
        )

    validation = validate_openapi_content(decoded_content, filename)

    if not validation["valid"]:
        raise HTTPException(
            status_code=422,
            detail={
                "file": label,
                "filename": filename,
                "errors": validation.get("errors") or [
                    "OpenAPI validation failed."
                ],
            },
        )

    if filename.lower().endswith(".json"):
        return json.loads(decoded_content)

    return yaml.safe_load(decoded_content)


@router.post("/compare")
async def compare_openapi(
    old_file: UploadFile = File(...),
    new_file: UploadFile = File(...),
):
    old_spec = await load_uploaded_spec(old_file, "old_file")
    new_spec = await load_uploaded_spec(new_file, "new_file")

    return compare_openapi_specs(old_spec, new_spec)



MAX_BUNDLE_UPLOAD_SIZE = 20 * 1024 * 1024


@router.post("/compare-bundles")
async def compare_openapi_bundle_endpoint(
    old_bundle: UploadFile = File(...),
    new_bundle: UploadFile = File(...),
    old_main_file: str = Form(...),
    new_main_file: str = Form(...),
):
    old_content = await old_bundle.read(MAX_BUNDLE_UPLOAD_SIZE + 1)

    if len(old_content) > MAX_BUNDLE_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Old ZIP bundle exceeds the 20 MB limit.",
        )

    new_content = await new_bundle.read(MAX_BUNDLE_UPLOAD_SIZE + 1)

    if len(new_content) > MAX_BUNDLE_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="New ZIP bundle exceeds the 20 MB limit.",
        )

    try:
        return compare_openapi_bundles(
            old_content,
            old_main_file,
            new_content,
            new_main_file,
        )
    except BundleValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error
