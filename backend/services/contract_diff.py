import json
from urllib.parse import unquote

HTTP_METHODS = {
    "get", "post", "put", "patch",
    "delete", "options", "head", "trace",
}



def _resolve_local_refs(spec, value, ref_stack=frozenset()):
    """
    Resolve internal OpenAPI JSON Pointer references.

    External references are deliberately left unresolved.
    Circular references are preserved instead of recursing forever.
    """

    if isinstance(value, list):
        return [
            _resolve_local_refs(spec, item, ref_stack)
            for item in value
        ]

    if not isinstance(value, dict):
        return value

    reference = value.get("$ref")

    if isinstance(reference, str) and (
        reference == "#" or reference.startswith("#/")
    ):
        if reference in ref_stack:
            return {"$ref": reference}

        target = spec

        try:
            if reference != "#":
                pointer = reference[2:]

                for raw_token in pointer.split("/"):
                    token = unquote(raw_token)
                    token = token.replace("~1", "/").replace("~0", "~")

                    if isinstance(target, list):
                        target = target[int(token)]
                    else:
                        target = target[token]

        except (KeyError, IndexError, TypeError, ValueError):
            # Keep unresolved references unchanged.
            return {
                key: _resolve_local_refs(spec, item, ref_stack)
                for key, item in value.items()
            }

        resolved = _resolve_local_refs(
            spec,
            target,
            ref_stack | {reference},
        )

        # Preserve any sibling properties alongside the reference.
        siblings = {
            key: _resolve_local_refs(spec, item, ref_stack)
            for key, item in value.items()
            if key != "$ref"
        }

        if siblings and isinstance(resolved, dict):
            return {**resolved, **siblings}

        return resolved

    return {
        key: _resolve_local_refs(spec, item, ref_stack)
        for key, item in value.items()
    }

def _add_change(changes, change_type, location, message):
    changes.append({
        "type": change_type,
        "location": location,
        "message": message,
    })


def _get_parameters(path_item, operation):
    """
    Collect path-level and operation-level parameters.

    Operation-level parameters override path-level parameters
    having the same name and location.
    """
    parameters = {}

    for parameter in path_item.get("parameters", []):
        if "name" in parameter and "in" in parameter:
            key = (parameter["name"], parameter["in"])
            parameters[key] = parameter

    for parameter in operation.get("parameters", []):
        if "name" in parameter and "in" in parameter:
            key = (parameter["name"], parameter["in"])
            parameters[key] = parameter

    return parameters


def _compare_parameters(path, method, old_path_item,
                        new_path_item, old_operation,
                        new_operation, changes):

    old_parameters = _get_parameters(old_path_item, old_operation)
    new_parameters = _get_parameters(new_path_item, new_operation)

    for key, old_parameter in old_parameters.items():
        name, location_type = key

        location = (
            f"{method.upper()} {path} "
            f"{location_type} parameter '{name}'"
        )

        if key not in new_parameters:
            _add_change(
                changes,
                "parameter_removed",
                location,
                f"Parameter '{name}' was removed.",
            )
            continue

        new_parameter = new_parameters[key]

        old_required = old_parameter.get(
            "required",
            location_type == "path",
        )
        new_required = new_parameter.get(
            "required",
            location_type == "path",
        )

        if not old_required and new_required:
            _add_change(
                changes,
                "parameter_became_required",
                location,
                f"Parameter '{name}' is now required.",
            )

        old_type = old_parameter.get("schema", {}).get("type")
        new_type = new_parameter.get("schema", {}).get("type")

        if old_type and new_type and old_type != new_type:
            _add_change(
                changes,
                "parameter_type_changed",
                location,
                f"Parameter type changed from '{old_type}' "
                f"to '{new_type}'.",
            )

    for key, new_parameter in new_parameters.items():
        if key in old_parameters:
            continue

        name, location_type = key

        is_required = new_parameter.get(
            "required",
            location_type == "path",
        )

        if is_required:
            location = (
                f"{method.upper()} {path} "
                f"{location_type} parameter '{name}'"
            )

            _add_change(
                changes,
                "required_parameter_added",
                location,
                f"New required parameter '{name}' was added.",
            )


def _compare_schema(name, old_schema, new_schema,
                    changes, location=None):

    location = location or f"Schema: {name}"

    old_type = old_schema.get("type")
    new_type = new_schema.get("type")

    if old_type and new_type and old_type != new_type:
        _add_change(
            changes,
            "type_changed",
            location,
            f"Type changed from '{old_type}' to '{new_type}'.",
        )

    old_properties = old_schema.get("properties", {})
    new_properties = new_schema.get("properties", {})

    for property_name, old_property in old_properties.items():
        property_location = f"{location}.{property_name}"

        if property_name not in new_properties:
            _add_change(
                changes,
                "field_removed",
                property_location,
                f"Property '{property_name}' was removed.",
            )
            continue

        _compare_schema(
            name,
            old_property,
            new_properties[property_name],
            changes,
            property_location,
        )

    old_required = set(old_schema.get("required", []))
    new_required = set(new_schema.get("required", []))

    for property_name in new_required - old_required:
        _add_change(
            changes,
            "required_field_added",
            f"{location}.{property_name}",
            f"Property '{property_name}' is now required.",
        )

    old_enum = old_schema.get("enum")
    new_enum = new_schema.get("enum")

    if old_enum is not None and new_enum is not None:
        removed_values = [
            value for value in old_enum
            if value not in new_enum
        ]

        if removed_values:
            _add_change(
                changes,
                "enum_value_removed",
                location,
                f"Enum values were removed: {removed_values}.",
            )

    if (
        old_schema.get("nullable") is True
        and new_schema.get("nullable") is False
    ):
        _add_change(
            changes,
            "nullable_removed",
            location,
            "The property no longer accepts null values.",
        )

    old_items = old_schema.get("items")
    new_items = new_schema.get("items")

    if isinstance(old_items, dict) and isinstance(new_items, dict):
        _compare_schema(
            name,
            old_items,
            new_items,
            changes,
            f"{location}[]",
        )
def _compare_request_body(
    path,
    method,
    old_operation,
    new_operation,
    changes,
):
    old_body = old_operation.get("requestBody")
    new_body = new_operation.get("requestBody")

    location = f"{method.upper()} {path} request body"

    # Request body added
    if old_body is None and new_body is not None:
        if new_body.get("required", False):
            _add_change(
                changes,
                "required_request_body_added",
                location,
                "A new required request body was added.",
            )
        return

    # Request body removed
    if old_body is not None and new_body is None:
        _add_change(
            changes,
            "request_body_removed",
            location,
            "The request body was removed.",
        )
        return

    if old_body is None or new_body is None:
        return

    # Optional request body became required
    if (
        not old_body.get("required", False)
        and new_body.get("required", False)
    ):
        _add_change(
            changes,
            "request_body_became_required",
            location,
            "The existing request body is now required.",
        )

    old_content = old_body.get("content", {})
    new_content = new_body.get("content", {})

    # Compare request body media types and schemas
    for media_type, old_media in old_content.items():
        media_location = f"{location} ({media_type})"

        if media_type not in new_content:
            _add_change(
                changes,
                "request_body_media_type_removed",
                media_location,
                f"Request body media type '{media_type}' was removed.",
            )
            continue

        old_schema = old_media.get("schema")
        new_schema = new_content[media_type].get("schema")

        if isinstance(old_schema, dict) and isinstance(new_schema, dict):
            _compare_schema(
                "RequestBody",
                old_schema,
                new_schema,
                changes,
                media_location,
            )

        elif isinstance(old_schema, dict) and new_schema is None:
            _add_change(
                changes,
                "request_body_schema_removed",
                media_location,
                "The request body schema was removed.",
            )



def _schema_signature(schema):
    """Create a stable signature for comparing schema branches."""
    return json.dumps(
        schema,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def _response_branch_similarity(old_branch, new_branch):
    """Estimate whether two allOf branches describe the same structure."""
    if not isinstance(old_branch, dict) or not isinstance(new_branch, dict):
        return 0

    score = 0

    if old_branch.get("type") == new_branch.get("type"):
        if old_branch.get("type") is not None:
            score += 10

    old_properties = set(old_branch.get("properties", {}))
    new_properties = set(new_branch.get("properties", {}))

    score += len(old_properties & new_properties) * 4

    for key in ("properties", "items", "required"):
        if key in old_branch and key in new_branch:
            score += 2

    return score


def _compare_response_composition(old_schema, new_schema, changes, location):
    """Compare allOf, oneOf and anyOf response schema branches."""

    # allOf: every branch contributes to the resulting schema.
    old_branches = old_schema.get("allOf", []) or []
    new_branches = new_schema.get("allOf", []) or []

    remaining_new = list(enumerate(new_branches))
    unmatched_old = []

    # Match identical branches first, regardless of their order.
    for old_index, old_branch in enumerate(old_branches):
        signature = _schema_signature(old_branch)

        match_position = next(
            (
                position
                for position, (_, candidate) in enumerate(remaining_new)
                if _schema_signature(candidate) == signature
            ),
            None,
        )

        if match_position is not None:
            remaining_new.pop(match_position)
        else:
            unmatched_old.append((old_index, old_branch))

    # Compare structurally similar branches recursively.
    for old_index, old_branch in unmatched_old:
        if remaining_new:
            best_position = max(
                range(len(remaining_new)),
                key=lambda position: _response_branch_similarity(
                    old_branch,
                    remaining_new[position][1],
                ),
            )

            score = _response_branch_similarity(
                old_branch,
                remaining_new[best_position][1],
            )
        else:
            score = 0

        branch_location = f"{location}.allOf[{old_index}]"

        if remaining_new and score > 0:
            _, new_branch = remaining_new.pop(best_position)

            if isinstance(old_branch, dict) and isinstance(new_branch, dict):
                _compare_response_schema(
                    old_branch,
                    new_branch,
                    changes,
                    branch_location,
                )
        else:
            _add_change(
                changes,
                "response_allof_branch_removed",
                branch_location,
                "An allOf response schema branch was removed or replaced.",
            )

    for new_index, _ in remaining_new:
        _add_change(
            changes,
            "response_allof_branch_added",
            f"{location}.allOf[{new_index}]",
            "A new allOf response schema constraint was added.",
        )

    # oneOf and anyOf: compare variants without depending on order.
    for keyword in ("oneOf", "anyOf"):
        old_variants = old_schema.get(keyword, []) or []
        new_variants = new_schema.get(keyword, []) or []

        unmatched_new_variants = list(new_variants)
        unmatched_old_variants = []

        for old_variant in old_variants:
            signature = _schema_signature(old_variant)

            match_position = next(
                (
                    position
                    for position, candidate in enumerate(unmatched_new_variants)
                    if _schema_signature(candidate) == signature
                ),
                None,
            )

            if match_position is None:
                unmatched_old_variants.append(old_variant)
            else:
                unmatched_new_variants.pop(match_position)

        for variant in unmatched_new_variants:
            _add_change(
                changes,
                "response_union_variant_added",
                f"{location}.{keyword}",
                f"A new {keyword} response variant was added: {variant}.",
            )

        for variant in unmatched_old_variants:
            _add_change(
                changes,
                "response_union_variant_removed",
                f"{location}.{keyword}",
                f"A {keyword} response variant was removed: {variant}.",
            )

def _compare_response_schema(old_schema, new_schema, changes, location):
    """Compare inline response schemas recursively."""

    _compare_response_composition(
        old_schema,
        new_schema,
        changes,
        location,
    )

    def get_types_and_nullable(schema):
        raw_type = schema.get("type")

        if isinstance(raw_type, str):
            types = {raw_type}
        elif isinstance(raw_type, list):
            types = {
                item for item in raw_type
                if isinstance(item, str)
            }
        else:
            types = set()

        nullable = (
            schema.get("nullable", False) is True
            or "null" in types
        )

        return types - {"null"}, nullable

    old_types, old_nullable = get_types_and_nullable(old_schema)
    new_types, new_nullable = get_types_and_nullable(new_schema)

    # Compare actual data types, ignoring the null type.
    if old_types and new_types and old_types != new_types:
        _add_change(
            changes,
            "response_type_changed",
            location,
            f"Response type changed from {sorted(old_types)} "
            f"to {sorted(new_types)}.",
        )

    # Detect newly added response enum values.
    old_enum = old_schema.get("enum")
    new_enum = new_schema.get("enum")

    if old_enum is not None and new_enum is not None:
        added_values = [
            value for value in new_enum
            if value not in old_enum
        ]

        if added_values:
            _add_change(
                changes,
                "response_enum_value_added",
                location,
                f"New response enum values were added: {added_values}.",
            )

    # A non-null response becoming nullable is breaking.
    if not old_nullable and new_nullable:
        _add_change(
            changes,
            "response_became_nullable",
            location,
            "The response field can now contain null values.",
        )

    old_properties = old_schema.get("properties", {})
    new_properties = new_schema.get("properties", {})

    for property_name, old_property in old_properties.items():
        property_location = f"{location}.{property_name}"

        if property_name not in new_properties:
            _add_change(
                changes,
                "response_field_removed",
                property_location,
                f"Response field '{property_name}' was removed.",
            )
            continue

        _compare_response_schema(
            old_property,
            new_properties[property_name],
            changes,
            property_location,
        )

    old_required = set(old_schema.get("required", []))
    new_required = set(new_schema.get("required", []))

    for property_name in old_required - new_required:
        if property_name in new_properties:
            _add_change(
                changes,
                "response_field_became_optional",
                f"{location}.{property_name}",
                f"Response field '{property_name}' is no longer guaranteed.",
            )

    old_items = old_schema.get("items")
    new_items = new_schema.get("items")

    if isinstance(old_items, dict) and isinstance(new_items, dict):
        _compare_response_schema(
            old_items,
            new_items,
            changes,
            f"{location}[]",
        )


def _compare_responses(path, method, old_operation, new_operation, changes):
    """Compare response status codes, media types, and inline schemas."""

    old_responses = old_operation.get("responses", {})
    new_responses = new_operation.get("responses", {})

    for status, old_response in old_responses.items():
        location = f"{method.upper()} {path} response {status}"

        if status not in new_responses:
            _add_change(
                changes,
                "response_status_removed",
                location,
                f"Response status '{status}' was removed.",
            )
            continue

        new_response = new_responses[status]

        old_content = old_response.get("content", {})
        new_content = new_response.get("content", {})

        for media_type, old_media in old_content.items():
            media_location = f"{location} ({media_type})"

            if media_type not in new_content:
                _add_change(
                    changes,
                    "response_media_type_removed",
                    media_location,
                    f"Response media type '{media_type}' was removed.",
                )
                continue

            old_schema = old_media.get("schema")
            new_schema = new_content[media_type].get("schema")

            if isinstance(old_schema, dict) and isinstance(new_schema, dict):
                _compare_response_schema(
                    old_schema,
                    new_schema,
                    changes,
                    media_location,
                )

            elif isinstance(old_schema, dict) and new_schema is None:
                _add_change(
                    changes,
                    "response_schema_removed",
                    media_location,
                    "The response schema was removed.",
                )


def _effective_security(spec, operation):
    """Get operation security, or inherit the document-level security."""
    if "security" in operation:
        return operation.get("security") or []

    return spec.get("security") or []


def _normalize_security(security):
    """Normalize security requirements so ordering does not matter."""
    normalized = set()

    for requirement in security:
        if not isinstance(requirement, dict):
            continue

        entry = tuple(sorted(
            (
                name,
                tuple(sorted(str(scope) for scope in (scopes or []))),
            )
            for name, scopes in requirement.items()
        ))

        normalized.add(entry)

    return normalized


def _compare_operation_security(
    path,
    method,
    old_spec,
    new_spec,
    old_operation,
    new_operation,
    changes,
    security_changes,
):
    """Compare authentication requirements for an API operation."""

    old_security = _normalize_security(
        _effective_security(old_spec, old_operation)
    )
    new_security = _normalize_security(
        _effective_security(new_spec, new_operation)
    )

    location = f"{method.upper()} {path}"

    if not old_security and new_security:
        _add_change(
            changes,
            "security_requirement_added",
            location,
            "Authentication is now required for this operation.",
        )

    elif old_security and not new_security:
        security_changes.append({
            "type": "security_requirement_removed",
            "location": location,
            "message": "Authentication is no longer required.",
        })

    elif old_security != new_security:
        removed_requirements = old_security - new_security
        added_requirements = new_security - old_security

        if removed_requirements:
            _add_change(
                changes,
                "security_requirement_changed",
                location,
                "An existing authentication requirement was changed or removed.",
            )

        elif added_requirements:
            security_changes.append({
                "type": "security_requirement_relaxed",
                "location": location,
                "message": "An additional authentication alternative was added.",
            })


def _collect_used_security_schemes(spec):
    """Collect security scheme names used by document and operations."""

    names = set()

    for requirement in spec.get("security", []) or []:
        if isinstance(requirement, dict):
            names.update(requirement.keys())

    for path_item in spec.get("paths", {}).values():
        if not isinstance(path_item, dict):
            continue

        for method in HTTP_METHODS:
            operation = path_item.get(method)

            if not isinstance(operation, dict):
                continue

            for requirement in _effective_security(spec, operation):
                if isinstance(requirement, dict):
                    names.update(requirement.keys())

    return names


def _security_scheme_contract(scheme):
    """Keep only fields that affect authentication behaviour."""

    if not isinstance(scheme, dict):
        return None

    relevant_fields = (
        "type",
        "scheme",
        "in",
        "name",
        "openIdConnectUrl",
        "flows",
    )

    return {
        key: scheme[key]
        for key in relevant_fields
        if key in scheme
    }


def _compare_security_schemes(old_spec, new_spec, changes):
    """Detect changes to authentication schemes that are actually used."""

    old_used = _collect_used_security_schemes(old_spec)
    new_used = _collect_used_security_schemes(new_spec)

    old_schemes = old_spec.get("components", {}).get(
        "securitySchemes", {}
    )
    new_schemes = new_spec.get("components", {}).get(
        "securitySchemes", {}
    )

    for name in sorted(old_used & new_used):
        old_contract = _security_scheme_contract(
            old_schemes.get(name)
        )
        new_contract = _security_scheme_contract(
            new_schemes.get(name)
        )

        if old_contract != new_contract:
            _add_change(
                changes,
                "security_scheme_changed",
                f"Security scheme: {name}",
                f"Authentication scheme '{name}' was changed.",
            )

def compare_openapi_specs(old_spec: dict, new_spec: dict) -> dict:
    """
    Compare two already-validated OpenAPI specifications.

    Returns deterministic breaking-change findings.
    """

    old_spec = _resolve_local_refs(old_spec, old_spec)
    new_spec = _resolve_local_refs(new_spec, new_spec)

    changes = []
    security_changes = []

    old_paths = old_spec.get("paths", {})
    new_paths = new_spec.get("paths", {})

    # Compare paths and HTTP methods.
    for path, old_path_item in old_paths.items():
        if path not in new_paths:
            _add_change(
                changes,
                "endpoint_removed",
                path,
                f"Endpoint '{path}' was removed.",
            )
            continue

        new_path_item = new_paths[path]

        for method in HTTP_METHODS:
            if method not in old_path_item:
                continue

            if method not in new_path_item:
                _add_change(
                    changes,
                    "method_removed",
                    f"{method.upper()} {path}",
                    f"The {method.upper()} method was removed "
                    f"from '{path}'.",
                )
                continue

            _compare_parameters(
                path,
                method,
                old_path_item,
                new_path_item,
                old_path_item[method],
                new_path_item[method],
                changes,
            )

            _compare_request_body(
                path,
                method,
                old_path_item[method],
                new_path_item[method],
                changes,
            )

            _compare_responses(
                path,
                method,
                old_path_item[method],
                new_path_item[method],
                changes,
            )

            _compare_operation_security(
                path,
                method,
                old_spec,
                new_spec,
                old_path_item[method],
                new_path_item[method],
                changes,
                security_changes,
            )

    _compare_security_schemes(old_spec, new_spec, changes)

    # Compare reusable component schemas.
    old_schemas = (
        old_spec.get("components", {}).get("schemas", {})
    )
    new_schemas = (
        new_spec.get("components", {}).get("schemas", {})
    )

    for schema_name, old_schema in old_schemas.items():
        if schema_name not in new_schemas:
            _add_change(
                changes,
                "schema_removed",
                f"Schema: {schema_name}",
                f"Schema '{schema_name}' was removed.",
            )
            continue

        _compare_schema(
            schema_name,
            old_schema,
            new_schemas[schema_name],
            changes,
        )

    return {
        "breaking": len(changes) > 0,
        "breaking_changes": changes,
        "security_changes": security_changes,
        "summary": {
            "total_breaking_changes": len(changes),
        },
    }
