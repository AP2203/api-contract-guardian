from copy import deepcopy

from backend.services.contract_diff import compare_openapi_specs


BASE_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "Student API",
        "version": "1.0.0",
    },
    "security": [
        {"BearerAuth": []},
        {"ApiKeyAuth": []},
    ],
    "paths": {
        "/students": {
            "get": {
                "summary": "Get students",
                "responses": {
                    "200": {
                        "description": "Successful response",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type": "integer"},
                                    },
                                }
                            }
                        },
                    }
                },
            }
        }
    },
    "components": {
        "securitySchemes": {
            "BearerAuth": {
                "type": "http",
                "scheme": "bearer",
            },
            "ApiKeyAuth": {
                "type": "apiKey",
                "in": "header",
                "name": "X-API-Key",
            },
        }
    },
}


def test_identical_specs_have_no_changes():
    result = compare_openapi_specs(
        BASE_SPEC,
        deepcopy(BASE_SPEC),
    )

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
    assert result["security_changes"] == []


def test_description_only_changes_are_not_breaking():
    new_spec = deepcopy(BASE_SPEC)

    new_spec["info"]["description"] = "Updated documentation"

    operation = new_spec["paths"]["/students"]["get"]
    operation["summary"] = "Updated summary"

    operation["responses"]["200"]["description"] = (
        "Updated response documentation"
    )

    result = compare_openapi_specs(BASE_SPEC, new_spec)

    assert result["breaking"] is False
    assert result["breaking_changes"] == []


def test_reordering_security_alternatives_is_not_breaking():
    new_spec = deepcopy(BASE_SPEC)

    new_spec["security"].reverse()

    result = compare_openapi_specs(BASE_SPEC, new_spec)

    assert result["breaking"] is False
    assert result["security_changes"] == []


def test_adding_unused_security_scheme_is_not_breaking():
    new_spec = deepcopy(BASE_SPEC)

    new_spec["components"]["securitySchemes"]["UnusedAuth"] = {
        "type": "http",
        "scheme": "basic",
    }

    result = compare_openapi_specs(BASE_SPEC, new_spec)

    assert result["breaking"] is False
    assert result["security_changes"] == []


def test_security_description_change_is_not_breaking():
    new_spec = deepcopy(BASE_SPEC)

    new_spec["components"]["securitySchemes"]["BearerAuth"][
        "description"
    ] = "Updated authentication documentation"

    result = compare_openapi_specs(BASE_SPEC, new_spec)

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
