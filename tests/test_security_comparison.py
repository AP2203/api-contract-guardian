from backend.services.contract_diff import compare_openapi_specs


def make_spec(scheme, security):
    operation = {
        "responses": {
            "200": {"description": "Success"}
        }
    }

    if security is not None:
        operation["security"] = security

    spec = {
        "openapi": "3.0.3",
        "info": {
            "title": "Student API",
            "version": "1.0.0",
        },
        "paths": {
            "/students": {
                "get": operation
            }
        },
    }

    if scheme is not None:
        spec["components"] = {
            "securitySchemes": {
                "Auth": scheme
            }
        }

    return spec


def test_new_authentication_requirement_is_breaking():
    old_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [],
    )

    new_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [{"Auth": []}],
    )

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "security_requirement_added"
        for change in result["breaking_changes"]
    )


def test_authentication_scheme_type_changed_is_breaking():
    old_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [{"Auth": []}],
    )

    new_spec = make_spec(
        {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
        },
        [{"Auth": []}],
    )

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "security_scheme_changed"
        for change in result["breaking_changes"]
    )


def test_removed_authentication_is_security_regression():
    old_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [{"Auth": []}],
    )

    new_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [],
    )

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False
    assert any(
        change["type"] == "security_requirement_removed"
        for change in result["security_changes"]
    )


def test_adding_optional_auth_scheme_is_not_breaking():
    old_spec = make_spec(None, [])

    new_spec = make_spec(
        {"type": "http", "scheme": "bearer"},
        [],
    )

    result = compare_openapi_specs(old_spec, new_spec)

    assert result["breaking"] is False
    assert result["security_changes"] == []
