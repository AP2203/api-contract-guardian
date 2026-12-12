from backend.services.contract_diff import compare_openapi_specs


def make_spec(schema):
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Student API",
            "version": "1.0.0",
        },
        "paths": {
            "/students/{student_id}": {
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


def test_response_becoming_nullable_is_breaking():
    old_spec = make_spec({
        "type": "string",
    })

    new_spec = make_spec({
        "type": ["string", "null"],
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_became_nullable"
        for change in result["breaking_changes"]
    )


def test_response_becoming_non_nullable_is_not_breaking():
    old_spec = make_spec({
        "type": ["string", "null"],
    })

    new_spec = make_spec({
        "type": "string",
    })

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_unchanged_openapi_31_nullable_schema():
    schema = {
        "type": ["string", "null"],
    }

    result = compare_openapi_specs(
        make_spec(schema),
        make_spec(schema),
    )

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
