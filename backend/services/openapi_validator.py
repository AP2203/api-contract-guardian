import json
from pathlib import Path

import yaml
from referencing.exceptions import Unresolvable
from openapi_spec_validator import validate_spec
from openapi_spec_validator.exceptions import OpenAPISpecValidatorError
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError, ValidatorDetectError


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

    version_fields = [key for key in ("swagger", "openapi") if key in specification]

    if not version_fields:
        return {
            "valid": False,
            "filename": filename,
            "errors": ["Missing OpenAPI version. Declare swagger: '2.0' or an openapi 3.x version."],
        }

    if len(version_fields) != 1:
        return {
            "valid": False,
            "filename": filename,
            "errors": ["Declare exactly one version field: swagger or openapi."],
        }

    version_field = version_fields[0]
    version = specification[version_field]

    if not isinstance(version, str):
        return {
            "valid": False,
            "filename": filename,
            "errors": [f"The '{version_field}' version field must be a string."],
        }

    try:
        validate_spec(specification)

    except ValidatorDetectError:
        return {
            "valid": False,
            "filename": filename,
            "errors": [
                f"Unsupported OpenAPI version: {version!r}. "
                "Supported versions are Swagger 2.0 and OpenAPI 3.0, 3.1, and 3.2."
            ],
        }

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
