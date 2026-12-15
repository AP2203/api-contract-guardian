import json
from contextlib import ExitStack, contextmanager
from pathlib import Path

import yaml
from referencing.exceptions import Unresolvable
from openapi_spec_validator import validate_spec
from openapi_spec_validator.exceptions import OpenAPISpecValidatorError
from openapi_spec_validator.validation.exceptions import OpenAPIValidationError

from backend.services.bundle_loader import BundleError, extract_zip_bundle
from backend.services.contract_diff import compare_openapi_specs
from backend.services.external_ref_resolver import (
    ExternalReferenceError,
    resolve_external_refs,
)


ALLOWED_EXTENSIONS = {".json", ".yaml", ".yml"}


class BundleValidationError(ValueError):
    """Raised when an OpenAPI bundle cannot be parsed or validated."""


@contextmanager
def load_openapi_bundle_context(bundle_content: bytes, main_file: str):
    """
    Context manager yielding a validated OpenAPI specification.
    """
    extension = Path(main_file).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise BundleValidationError(
            "Unsupported file type. Use .json, .yaml, or .yml."
        )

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

        except (UnicodeDecodeError, json.JSONDecodeError, yaml.YAMLError) as error:
            raise BundleValidationError(
                "Main OpenAPI file contains invalid JSON/YAML."
            ) from error

        if not isinstance(specification, dict):
            raise BundleValidationError(
                "The OpenAPI document must contain a JSON/YAML object."
            )

        resolved_specification = resolve_external_refs(
            specification,
            bundle_root,
            main_path,
        )

        try:
            validate_spec(resolved_specification)
        except (
            OpenAPISpecValidatorError,
            OpenAPIValidationError,
            Unresolvable,
        ) as error:
            raise BundleValidationError(str(error)) from error

        yield resolved_specification


def compare_openapi_bundles(
    old_bundle_content: bytes,
    old_main_file: str,
    new_bundle_content: bytes,
    new_main_file: str,
) -> dict:
    """
    Compare two safely extracted and validated OpenAPI ZIP bundles.
    """
    try:
        with ExitStack() as stack:
            old_spec = stack.enter_context(
                load_openapi_bundle_context(
                    old_bundle_content,
                    old_main_file,
                )
            )

            new_spec = stack.enter_context(
                load_openapi_bundle_context(
                    new_bundle_content,
                    new_main_file,
                )
            )

            return compare_openapi_specs(old_spec, new_spec)

    except (
        BundleError,
        ExternalReferenceError,
        BundleValidationError,
        OpenAPISpecValidatorError,
        OpenAPIValidationError,
        Unresolvable,
        RecursionError,
    ) as error:
        raise BundleValidationError(str(error)) from error
