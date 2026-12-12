from backend.services.contract_diff import compare_openapi_specs


def make_spec(response):
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Student API",
            "version": "1.0.0",
        },
        "paths": {
            "/students/{student_id}": {
                "get": {
                    "responses": {
                        "200": response,
                    }
                }
            }
        },
    }


def json_response(properties, required=None):
    schema = {
        "type": "object",
        "properties": properties,
    }

    if required is not None:
        schema["required"] = required

    return {
        "description": "Successful response",
        "content": {
            "application/json": {
                "schema": schema,
            }
        },
    }


def test_removed_response_field_is_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "email": {"type": "string"},
    }, required=["id", "name", "email"]))

    new_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "name": {"type": "string"},
    }, required=["id", "name"]))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_field_removed"
        for change in result["breaking_changes"]
    )


def test_response_field_type_changed_is_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
    }))

    new_spec = make_spec(json_response({
        "id": {"type": "string"},
    }))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_type_changed"
        for change in result["breaking_changes"]
    )


def test_optional_response_field_added_is_not_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
    }))

    new_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "email": {"type": "string"},
    }))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False


def test_new_required_response_field_is_not_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
    }, required=["id"]))

    new_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "name": {"type": "string"},
    }, required=["id", "name"]))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False


def test_required_response_field_becoming_optional_is_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "name": {"type": "string"},
    }, required=["id", "name"]))

    new_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "name": {"type": "string"},
    }, required=["id"]))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_field_became_optional"
        for change in result["breaking_changes"]
    )


def test_nested_response_field_removed_is_breaking():
    old_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "address": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "postal_code": {"type": "string"},
            },
        },
    }))

    new_spec = make_spec(json_response({
        "id": {"type": "integer"},
        "address": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
            },
        },
    }))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "response_field_removed"
        for change in result["breaking_changes"]
    )
