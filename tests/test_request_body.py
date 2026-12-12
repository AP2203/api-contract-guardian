from backend.services.contract_diff import compare_openapi_specs


def make_spec(request_body=None):
    operation = {
        "responses": {
            "200": {
                "description": "Success"
            }
        }
    }

    if request_body is not None:
        operation["requestBody"] = request_body

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Order API",
            "version": "1.0.0",
        },
        "paths": {
            "/orders": {
                "post": operation
            }
        },
    }


def json_body(properties, required=None, body_required=False):
    schema = {
        "type": "object",
        "properties": properties,
    }

    if required is not None:
        schema["required"] = required

    return {
        "required": body_required,
        "content": {
            "application/json": {
                "schema": schema
            }
        },
    }


def test_removed_request_body_field_is_breaking():
    old_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
        "email": {"type": "string"},
    }, required=["customer_id"]))

    new_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }, required=["customer_id"]))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "field_removed"
        for change in result["breaking_changes"]
    )


def test_request_body_field_type_changed_is_breaking():
    old_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }))

    new_spec = make_spec(json_body({
        "customer_id": {"type": "string"},
    }))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "type_changed"
        for change in result["breaking_changes"]
    )


def test_new_required_request_body_field_is_breaking():
    old_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }, required=["customer_id"]))

    new_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
        "email": {"type": "string"},
    }, required=["customer_id", "email"]))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "required_field_added"
        for change in result["breaking_changes"]
    )


def test_optional_request_body_field_added_is_not_breaking():
    old_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }))

    new_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
        "email": {"type": "string"},
    }))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False


def test_new_required_request_body_is_breaking():
    old_spec = make_spec()

    new_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }, body_required=True))

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "required_request_body_added"
        for change in result["breaking_changes"]
    )


def test_removed_request_body_is_breaking():
    old_spec = make_spec(json_body({
        "customer_id": {"type": "integer"},
    }))

    new_spec = make_spec()

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "request_body_removed"
        for change in result["breaking_changes"]
    )
