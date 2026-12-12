HTTP_METHODS = {
    "get", "post", "put", "patch",
    "delete", "options", "head", "trace",
}


def _add_change(changes, change_type, location, message):
    changes.append({
        "type": change_type,
        "location": location,
        "message": message,
    })


def _compare_schema(name, old_schema, new_schema, changes, location=None):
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

    if old_schema.get("nullable") is True and new_schema.get("nullable") is False:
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


def compare_openapi_specs(old_spec: dict, new_spec: dict) -> dict:
    """
    Compare two already-validated OpenAPI specifications.

    Returns deterministic breaking-change findings.
    """

    changes = []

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
                    f"The {method.upper()} method was removed from '{path}'.",
                )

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
        "summary": {
            "total_breaking_changes": len(changes),
        },
    }
