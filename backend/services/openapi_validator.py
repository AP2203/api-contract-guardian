import json
from pathlib import Path

import yaml
from referencing.exceptions import Unresolvable
from openapi_spec_validator import validate_spec
from openapi_spec_validator.exceptions import OpenAPISpecValidatorError
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError


ALLOWED_EXTENSIONS = {".json", ".yaml", ".yml"}


def validate_openapi_content(content: str, filename: str) -> dict:
    """
    Parse and validate an OpenAPI JSON or YAML document.
    """

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        return {
            "valid": False,
            "filename": filename,
            "errors": [
                "Unsupported file type. Upload a .json, .yaml, or .yml file."
            ],
        }

    try:
        if extension == ".json":
            specification = json.loads(content)
        else:
            specification = yaml.safe_load(content)

    except (json.JSONDecodeError, yaml.YAMLError) as error:
        return {
            "valid": False,
            "filename": filename,
            "errors": [f"File parsing failed: {error}"],
        }

    if not isinstance(specification, dict):
        return {
            "valid": False,
            "filename": filename,
            "errors": ["The OpenAPI document must contain a JSON/YAML object."],
        }

    try:
        validate_spec(specification)

    except (
        OpenAPISpecValidatorError,
        OpenAPIValidationError,
        Unresolvable,
    ) as error:
        return {
            "valid": False,
            "filename": filename,
            "errors": [str(error)],
        }

    return {
        "valid": True,
        "filename": filename,
        "errors": [],
        "message": "OpenAPI specification is valid.",
    }
