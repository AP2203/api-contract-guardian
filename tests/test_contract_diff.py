from copy import deepcopy

from backend.services.contract_diff import compare_openapi_specs


OLD_SPEC = {
    "openapi": "3.0.3",
    "info": {"title": "Student API", "version": "1.0.0"},
    "paths": {
        "/students": {
            "get": {},
            "post": {},
        }
    },
    "components": {
        "schemas": {
            "Student": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "name": {"type": "string"},
                    "email": {"type": "string"},
                },
                "required": ["id", "name", "email"],
            }
        }
    },
}


NEW_SPEC = {
    "openapi": "3.0.3",
    "info": {"title": "Student API", "version": "2.0.0"},
    "paths": {
        "/students": {
            "get": {},
        }
    },
    "components": {
        "schemas": {
            "Student": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                },
                "required": ["id", "name"],
            }
        }
    },
}


def test_detect_multiple_breaking_changes():
    result = compare_openapi_specs(OLD_SPEC, NEW_SPEC)

    assert result["breaking"] is True

    change_types = {
        change["type"]
        for change in result["breaking_changes"]
    }

    assert "method_removed" in change_types
    assert "type_changed" in change_types
    assert "field_removed" in change_types

    assert result["summary"]["total_breaking_changes"] == 3


def test_unchanged_api_has_no_breaking_changes():
    result = compare_openapi_specs(OLD_SPEC, deepcopy(OLD_SPEC))

    assert result["breaking"] is False
    assert result["breaking_changes"] == []
    assert result["summary"]["total_breaking_changes"] == 0


def test_adding_optional_field_is_not_breaking():
    new_spec = deepcopy(OLD_SPEC)

    new_spec["components"]["schemas"]["Student"]["properties"]["age"] = {
        "type": "integer"
    }

    result = compare_openapi_specs(OLD_SPEC, new_spec)

    assert result["breaking"] is False


def test_adding_required_field_is_breaking():
    new_spec = deepcopy(OLD_SPEC)

    schema = new_spec["components"]["schemas"]["Student"]
    schema["properties"]["phone"] = {"type": "string"}
    schema["required"].append("phone")

    result = compare_openapi_specs(OLD_SPEC, new_spec)

    assert result["breaking"] is True
    assert any(
        change["type"] == "required_field_added"
        for change in result["breaking_changes"]
    )


def test_removed_endpoint_is_breaking():
    new_spec = deepcopy(OLD_SPEC)
    del new_spec["paths"]["/students"]

    result = compare_openapi_specs(OLD_SPEC, new_spec)

    assert result["breaking"] is True
    assert result["breaking_changes"][0]["type"] == "endpoint_removed"
