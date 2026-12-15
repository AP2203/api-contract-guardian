from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.services.openapi_validator import validate_openapi_content
from backend.services.bundle_service import validate_openapi_bundle

router = APIRouter(prefix="/api/v1", tags=["Validation"])

MAX_FILE_SIZE = 5 * 1024 * 1024


@router.post("/validate")
async def validate_openapi(file: UploadFile = File(...)):
    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 5 MB limit.",
        )

    try:
        decoded_content = content.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="File must contain valid UTF-8 text.",
        )

    return validate_openapi_content(
        decoded_content,
        file.filename or "",
    )



MAX_BUNDLE_UPLOAD_SIZE = 20 * 1024 * 1024


@router.post("/validate-bundle")
async def validate_openapi_bundle_endpoint(
    file: UploadFile = File(...),
    main_file: str = Form(...),
):
    content = await file.read(MAX_BUNDLE_UPLOAD_SIZE + 1)

    if len(content) > MAX_BUNDLE_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="ZIP upload exceeds the 20 MB limit.",
        )

    return validate_openapi_bundle(content, main_file)
