import json
from copy import deepcopy
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml


class ExternalReferenceError(ValueError):
    """Raised when an external OpenAPI reference is unsafe or invalid."""


MAX_REFERENCE_FILE_SIZE = 1024 * 1024
MAX_REFERENCE_FILES = 100
MAX_TOTAL_REFERENCE_SIZE = 10 * 1024 * 1024
MAX_REFERENCE_DEPTH = 50
MAX_DOCUMENT_NESTING_DEPTH = 100


def _parse_reference_url(reference: str):
    """Parse a reference URL and handle malformed URL errors."""

    try:
        return urlsplit(reference)
    except ValueError as error:
        raise ExternalReferenceError(
            "Invalid reference URL."
        ) from error


def resolve_reference_path(
    bundle_root: Path,
    current_file: Path,
    reference: str,
) -> Path:
    """Resolve a relative reference securely inside the bundle."""

    if not isinstance(reference, str) or not reference:
        raise ExternalReferenceError(
            "Reference must be a non-empty string."
        )

    parsed = _parse_reference_url(reference)

    if parsed.scheme or parsed.netloc:
        raise ExternalReferenceError(
            "Remote references are not supported."
        )

    if parsed.query:
        raise ExternalReferenceError(
            "Query strings are not supported."
        )

    try:
        decoded_path = unquote(parsed.path, errors="strict")
    except UnicodeDecodeError as error:
        raise ExternalReferenceError(
            "Invalid encoding in reference path."
        ) from error

    if not decoded_path:
        raise ExternalReferenceError(
            "Reference must contain a file path."
        )

    if "\\" in decoded_path or "\x00" in decoded_path:
        raise ExternalReferenceError(
            "Invalid characters in reference path."
        )

    relative_path = Path(decoded_path)

    if relative_path.is_absolute():
        raise ExternalReferenceError(
            "Absolute reference paths are not allowed."
        )

    root = bundle_root.resolve()
    source = current_file.resolve()

    try:
        source.relative_to(root)
    except ValueError as error:
        raise ExternalReferenceError(
            "Current document is outside the bundle."
        ) from error

    target = (source.parent / relative_path).resolve()

    try:
        target.relative_to(root)
    except ValueError as error:
        raise ExternalReferenceError(
            "Reference points outside the bundle."
        ) from error

    try:
        if not target.is_file():
            raise ExternalReferenceError(
                f"Referenced file does not exist: {reference}"
            )

        file_size = target.stat().st_size

    except OSError as error:
        raise ExternalReferenceError(
            f"Could not inspect referenced file: {target.name}"
        ) from error

    if file_size > MAX_REFERENCE_FILE_SIZE:
        raise ExternalReferenceError(
            "Referenced file exceeds the 1 MB limit."
        )

    return target


def _load_reference_document(path: Path) -> dict | list:
    """Load a JSON or YAML reference document."""

    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ExternalReferenceError(
            f"Could not read referenced file: {path.name}"
        ) from error

    try:
        if path.suffix.lower() == ".json":
            document = json.loads(content)

        elif path.suffix.lower() in {".yaml", ".yml"}:
            document = yaml.safe_load(content)

        else:
            raise ExternalReferenceError(
                "Referenced files must use .json, .yaml, or .yml."
            )

    except RecursionError as error:
        raise ExternalReferenceError(
            f"Referenced document is too deeply nested: {path.name}"
        ) from error

    except (json.JSONDecodeError, yaml.YAMLError) as error:
        raise ExternalReferenceError(
            f"Invalid JSON/YAML in referenced file: {path.name}"
        ) from error

    if not isinstance(document, (dict, list)):
        raise ExternalReferenceError(
            "Referenced document must contain an object or array."
        )

    return document


def _resolve_json_pointer(document, fragment: str):
    """Resolve a JSON Pointer fragment."""

    if not fragment:
        return document

    # Percent-decode the complete fragment before splitting tokens.
    decoded_fragment = unquote(fragment)

    if not decoded_fragment.startswith("/"):
        raise ExternalReferenceError(
            "Invalid JSON Pointer fragment."
        )

    target = document

    try:
        for token in decoded_fragment[1:].split("/"):
            # Validate JSON Pointer escape sequences.
            index = 0

            while index < len(token):
                if token[index] == "~":
                    if (
                        index + 1 >= len(token)
                        or token[index + 1] not in ("0", "1")
                    ):
                        raise ValueError(
                            "Invalid JSON Pointer escape."
                        )

                    index += 2
                else:
                    index += 1

            # Decode JSON Pointer escape sequences.
            token = token.replace("~1", "/").replace("~0", "~")

            if isinstance(target, list):
                # Array indices must contain ASCII decimal digits.
                if not token or any(
                    character not in "0123456789"
                    for character in token
                ):
                    raise ValueError("Invalid array index.")

                if len(token) > 1 and token.startswith("0"):
                    raise ValueError("Invalid array index.")

                target = target[int(token)]

            elif isinstance(target, dict):
                target = target[token]

            else:
                raise KeyError(token)

    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ExternalReferenceError(
            f"JSON Pointer not found: #{fragment}"
        ) from error

    return target


def resolve_external_refs(
    specification: dict,
    bundle_root: Path,
    main_file: Path,
) -> dict:
    """
    Resolve external file references inside an uploaded bundle.

    Internal references remain unchanged for the existing local resolver.
    Circular external references are preserved to prevent infinite recursion.
    """

    root = bundle_root.resolve()
    main = main_file.resolve()

    # Ensure the main document is inside the bundle.
    try:
        main.relative_to(root)

    except ValueError as error:
        raise ExternalReferenceError(
            "Main document is outside the bundle."
        ) from error

    cache = {}
    total_reference_size = 0

    def load_document(path: Path):
        """Load and cache a referenced document with size limits."""

        nonlocal total_reference_size

        if path not in cache:
            if len(cache) >= MAX_REFERENCE_FILES:
                raise ExternalReferenceError(
                    "Maximum number of external reference files exceeded."
                )

            try:
                file_size = path.stat().st_size

            except OSError as error:
                raise ExternalReferenceError(
                    f"Could not inspect referenced file: {path.name}"
                ) from error

            if file_size > MAX_REFERENCE_FILE_SIZE:
                raise ExternalReferenceError(
                    "Referenced file exceeds the 1 MB limit."
                )

            if (
                total_reference_size + file_size
                > MAX_TOTAL_REFERENCE_SIZE
            ):
                raise ExternalReferenceError(
                    "Total external reference size exceeds the 10 MB limit."
                )

            cache[path] = _load_reference_document(path)
            total_reference_size += file_size

        return cache[path]

    def walk(
        value,
        current_file: Path,
        ref_stack: frozenset,
        ref_depth: int,
        nesting_depth: int,
    ):
        """Recursively resolve external references."""

        if nesting_depth > MAX_DOCUMENT_NESTING_DEPTH:
            raise ExternalReferenceError(
                "Maximum document nesting depth exceeded."
            )

        # Handle arrays.
        if isinstance(value, list):
            return [
                walk(
                    item,
                    current_file,
                    ref_stack,
                    ref_depth,
                    nesting_depth + 1,
                )
                for item in value
            ]

        # Return primitive values unchanged.
        if not isinstance(value, dict):
            return value

        reference = value.get("$ref")

        # Resolve external references only.
        if isinstance(reference, str) and not reference.startswith("#"):
            if ref_depth >= MAX_REFERENCE_DEPTH:
                raise ExternalReferenceError(
                    "Maximum external reference depth exceeded."
                )

            # Parse the reference safely.
            parsed = _parse_reference_url(reference)

            target_path = resolve_reference_path(
                root,
                current_file,
                reference,
            )

            target_document = load_document(target_path)

            target = _resolve_json_pointer(
                target_document,
                parsed.fragment,
            )

            reference_key = (
                target_path,
                parsed.fragment,
            )

            # Preserve circular references.
            if reference_key in ref_stack:
                return {"$ref": reference}

            # Safely copy the referenced target.
            try:
                target_copy = deepcopy(target)

            except RecursionError as error:
                raise ExternalReferenceError(
                    "Referenced document is too deeply nested."
                ) from error

            # Resolve nested references.
            resolved = walk(
                target_copy,
                target_path,
                ref_stack | {reference_key},
                ref_depth + 1,
                nesting_depth + 1,
            )

            # Process additional properties beside $ref.
            siblings = {
                key: walk(
                    item,
                    current_file,
                    ref_stack,
                    ref_depth,
                    nesting_depth + 1,
                )
                for key, item in value.items()
                if key != "$ref"
            }

            if siblings and isinstance(resolved, dict):
                return {
                    **resolved,
                    **siblings,
                }

            return resolved

        # Process normal dictionaries and internal references.
        return {
            key: walk(
                item,
                current_file,
                ref_stack,
                ref_depth,
                nesting_depth + 1,
            )
            for key, item in value.items()
        }

    # Safely copy the original specification.
    try:
        specification_copy = deepcopy(specification)

    except RecursionError as error:
        raise ExternalReferenceError(
            "Specification is too deeply nested."
        ) from error

    return walk(
        specification_copy,
        main,
        frozenset(),
        0,
        0,
    )