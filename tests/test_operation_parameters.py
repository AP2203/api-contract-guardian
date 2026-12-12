from backend.services.contract_diff import compare_openapi_specs


def make_spec(parameters):
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Student API",
            "version": "1.0.0",
        },
        "paths": {
            "/students": {
                "get": {
                    "parameters": parameters,
                    "responses": {
                        "200": {
                            "description": "Success"
                        }
                    },
                }
            }
        },
    }


def test_required_parameter_added_is_breaking():
    old_spec = make_spec([
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer"},
        }
    ])

    new_spec = make_spec([
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer"},
        },
        {
            "name": "cursor",
            "in": "query",
            "required": True,
            "schema": {"type": "string"},
        },
    ])

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "required_parameter_added"
        for change in result["breaking_changes"]
    )


def test_parameter_type_changed_is_breaking():
    old_spec = make_spec([
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer"},
        }
    ])

    new_spec = make_spec([
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "string"},
        }
    ])

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "parameter_type_changed"
        for change in result["breaking_changes"]
    )


def test_removed_parameter_is_breaking():
    old_spec = make_spec([
        {
            "name": "page",
            "in": "query",
            "schema": {"type": "integer"},
        }
    ])

    new_spec = make_spec([])

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "parameter_removed"
        for change in result["breaking_changes"]
    )


def test_adding_optional_parameter_is_not_breaking():
    old_spec = make_spec([])

    new_spec = make_spec([
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer"},
        }
    ])

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False
