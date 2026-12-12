from backend.services.contract_diff import compare_openapi_specs


def make_spec(schema):
    return {
        "openapi": "3.1.0",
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


def test_allof_nested_field_removal_is_detected():
    old_schema = {
        "allOf": [
            {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "name": {"type": "string"},
                },
            }
        ]
    }

    new_schema = {
        "allOf": [
            {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                },
            }
        ]
    }

    result = compare_openapi_specs(
        make_spec(old_schema),
        make_spec(new_schema),
    )

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_field_removed"
        for change in result["breaking_changes"]
    )


def test_oneof_new_response_variant_is_detected():
    old_schema = {
        "oneOf": [
            {"type": "string"},
            {"type": "integer"},
        ]
    }

    new_schema = {
        "oneOf": [
            {"type": "string"},
            {"type": "integer"},
            {"type": "boolean"},
        ]
    }

    result = compare_openapi_specs(
        make_spec(old_schema),
        make_spec(new_schema),
    )

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_union_variant_added"
        for change in result["breaking_changes"]
    )


def test_anyof_new_response_variant_is_detected():
    old_schema = {
        "anyOf": [
            {"type": "string"},
            {"type": "integer"},
        ]
    }

    new_schema = {
        "anyOf": [
            {"type": "string"},
            {"type": "integer"},
            {"type": "boolean"},
        ]
    }

    result = compare_openapi_specs(
        make_spec(old_schema),
        make_spec(new_schema),
    )

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_union_variant_added"
        for change in result["breaking_changes"]
    )


def test_unchanged_composed_schema_has_no_breaking_changes():
    schema = {
        "oneOf": [
            {"type": "string"},
            {"type": "integer"},
        ],
        "description": "Product identifier",
    }

    result = compare_openapi_specs(
        make_spec(schema),
        make_spec(schema),
    )

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
