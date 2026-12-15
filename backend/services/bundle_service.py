import json
from pathlib import Path

import yaml
from referencing.exceptions import Unresolvable
from openapi_spec_validator import validate_spec
from openapi_spec_validator.exceptions import OpenAPISpecValidatorError
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError

from backend.services.bundle_loader import BundleError, extract_zip_bundle
from backend.services.external_ref_resolver import (
    ExternalReferenceError,
    resolve_external_refs,
)


ALLOWED_EXTENSIONS = {".json", ".yaml", ".yml"}


def validate_openapi_bundle(bundle_content: bytes, main_file: str) -> dict:
    """
    Safely extract, resolve and validate an OpenAPI ZIP bundle.
    """

    extension = Path(main_file).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        return {
            "valid": False,
            "filename": main_file,
            "errors": [
                "Unsupported file type. Use .json, .yaml, or .yml."
            ],
        }

    try:
        with extract_zip_bundle(bundle_content, main_file) as (
            bundle_root,
            main_path,
        ):
            try:
                content = main_path.read_text(encoding="utf-8")

                if extension == ".json":
                    specification = json.loads(content)
                else:
                    specification = yaml.safe_load(content)

            except (UnicodeDecodeError, json.JSONDecodeError, yaml.YAMLError):
                return {
                    "valid": False,
                    "filename": main_file,
                    "errors": ["Main OpenAPI file contains invalid JSON/YAML."],
                }

            if not isinstance(specification, dict):
                return {
                    "valid": False,
                    "filename": main_file,
                    "errors": [
                        "The OpenAPI document must contain a JSON/YAML object."
                    ],
                }

            resolved_specification = resolve_external_refs(
                specification,
                bundle_root,
                main_path,
            )

            validate_spec(resolved_specification)

            return {
                "valid": True,
                "filename": main_file,
                "errors": [],
                "message": "OpenAPI bundle is valid.",
            }

    except (BundleError, ExternalReferenceError) as error:
        return {
            "valid": False,
            "filename": main_file,
            "errors": [str(error)],
        }

    except (
        OpenAPISpecValidatorError,
        OpenAPIValidationError,
        Unresolvable,
    ) as error:
        return {
            "valid": False,
            "filename": main_file,
            "errors": [str(error)],
        }

    except RecursionError:
        return {
            "valid": False,
            "filename": main_file,
            "errors": ["OpenAPI bundle is too deeply nested."],
        }
