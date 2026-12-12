from backend.services.contract_diff import compare_openapi_specs


def make_spec(schema):
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Product API",
            "version": "1.0.0",
        },
        "paths": {
            "/products": {
                "get": {
                    "responses": {
                        "200": {
                            "description": "Success",
                            "content": {
                                "application/json": {
                                    "schema": schema,
                                }
                            },
                        }
                    }
                }
            }
        },
    }


def test_new_response_enum_value_is_breaking():
    old_spec = make_spec({
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": ["active", "inactive"],
            }
        },
    })

    new_spec = make_spec({
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "enum": ["active", "inactive", "pending"],
            }
        },
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_enum_value_added"
        for change in result["breaking_changes"]
    )


def test_new_response_nullable_value_is_breaking():
    old_spec = make_spec({
        "type": "object",
        "properties": {
            "email": {
                "type": "string",
                "nullable": False,
            }
        },
    })

    new_spec = make_spec({
        "type": "object",
        "properties": {
            "email": {
                "type": "string",
                "nullable": True,
            }
        },
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_became_nullable"
        for change in result["breaking_changes"]
    )


def test_array_item_type_changed_is_breaking():
    old_spec = make_spec({
        "type": "array",
        "items": {
            "type": "integer",
        },
    })

    new_spec = make_spec({
        "type": "array",
        "items": {
            "type": "string",
        },
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True


def test_array_item_field_removed_is_breaking():
    old_spec = make_spec({
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "name": {"type": "string"},
            },
        },
    })

    new_spec = make_spec({
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
            },
        },
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_field_removed"
        for change in result["breaking_changes"]
    )


def test_unchanged_advanced_schema_has_no_breaking_changes():
    schema = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "status": {
                    "type": "string",
                    "enum": ["active", "inactive"],
                },
            },
        },
    }

    result = compare_openapi_specs(
        make_spec(schema),
        make_spec(schema),
    )

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
