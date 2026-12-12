import pytest

from backend.services.external_ref_resolver import (
    ExternalReferenceError,
    resolve_external_refs,
)


def test_resolves_external_yaml_reference(tmp_path):
    root = tmp_path / "bundle"
    schemas = root / "schemas"
    schemas.mkdir(parents=True)

    main = root / "openapi.yaml"
    main.write_text("")

    (schemas / "student.yaml").write_text(
        """
Student:
  type: object
  properties:
    id:
      type: integer
"""
    )

    spec = {
        "components": {
            "schemas": {
                "Student": {
                    "$ref": "./schemas/student.yaml#/Student"
                }
            }
        }
    }

    result = resolve_external_refs(spec, root, main)

    assert result["components"]["schemas"]["Student"]["type"] == "object"
    assert (
        result["components"]["schemas"]["Student"]["properties"]["id"]["type"]
        == "integer"
    )


def test_resolves_nested_external_references(tmp_path):
    root = tmp_path / "bundle"
    schemas = root / "schemas"
    schemas.mkdir(parents=True)

    main = root / "openapi.yaml"
    main.touch()

    (schemas / "student.yaml").write_text(
        """
Student:
  $ref: ./profile.json#/Profile
"""
    )

    (schemas / "profile.json").write_text(
        '{"Profile": {"type": "object", "properties": {"email": {"type": "string"}}}}'
    )

    spec = {
        "components": {
            "schemas": {
                "Student": {
                    "$ref": "./schemas/student.yaml#/Student"
                }
            }
        }
    }

    result = resolve_external_refs(spec, root, main)

    student = result["components"]["schemas"]["Student"]
    assert student["properties"]["email"]["type"] == "string"


def test_preserves_circular_external_reference(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    (root / "student.yaml").write_text(
        """
Student:
  type: object
  properties:
    friend:
      $ref: ./friend.yaml#/Friend
"""
    )

    (root / "friend.yaml").write_text(
        """
Friend:
  type: object
  properties:
    student:
      $ref: ./student.yaml#/Student
"""
    )

    spec = {
        "components": {
            "schemas": {
                "Student": {
                    "$ref": "./student.yaml#/Student"
                }
            }
        }
    }

    result = resolve_external_refs(spec, root, main)

    assert result["components"]["schemas"]["Student"]["type"] == "object"


def test_rejects_missing_json_pointer(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    (root / "schema.yaml").write_text(
        "Student:\n  type: object\n"
    )

    spec = {
        "components": {
            "schemas": {
                "Student": {
                    "$ref": "./schema.yaml#/Missing"
                }
            }
        }
    }

    with pytest.raises(ExternalReferenceError):
        resolve_external_refs(spec, root, main)


def test_does_not_mutate_original_specification(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    (root / "schema.yaml").write_text(
        "Student:\n  type: object\n"
    )

    spec = {
        "components": {
            "schemas": {
                "Student": {
                    "$ref": "./schema.yaml#/Student"
                }
            }
        }
    }

    original_ref = spec["components"]["schemas"]["Student"]["$ref"]

    resolve_external_refs(spec, root, main)

    assert spec["components"]["schemas"]["Student"]["$ref"] == original_ref


@pytest.mark.parametrize("pointer", ["/items/-1", "/items/01", "/items/abc"])
def test_rejects_invalid_array_indexes(pointer):
    from backend.services.external_ref_resolver import _resolve_json_pointer

    document = {"items": ["first", "second"]}

    with pytest.raises(ExternalReferenceError):
        _resolve_json_pointer(document, pointer)


def test_resolves_valid_array_index():
    from backend.services.external_ref_resolver import _resolve_json_pointer

    document = {"items": ["first", "second"]}

    assert _resolve_json_pointer(document, "/items/1") == "second"


def test_rejects_invalid_json_pointer_escape():
    from backend.services.external_ref_resolver import _resolve_json_pointer

    with pytest.raises(ExternalReferenceError):
        _resolve_json_pointer({"name": "Student"}, "/name~2")


def test_rejects_too_many_external_reference_files(tmp_path, monkeypatch):
    import backend.services.external_ref_resolver as resolver

    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    monkeypatch.setattr(resolver, "MAX_REFERENCE_FILES", 1)

    for name in ("one.yaml", "two.yaml"):
        (root / name).write_text(
            "Schema:\n  type: object\n"
        )

    spec = {
        "components": {
            "schemas": {
                "One": {"$ref": "./one.yaml#/Schema"},
                "Two": {"$ref": "./two.yaml#/Schema"},
            }
        }
    }

    with pytest.raises(ExternalReferenceError, match="Maximum number"):
        resolver.resolve_external_refs(spec, root, main)


def test_rejects_total_reference_size_limit(tmp_path, monkeypatch):
    import backend.services.external_ref_resolver as resolver

    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    (root / "one.yaml").write_text("Schema:\n  type: object\n")
    (root / "two.yaml").write_text("Schema:\n  type: object\n")

    monkeypatch.setattr(resolver, "MAX_TOTAL_REFERENCE_SIZE", 30)

    spec = {
        "components": {
            "schemas": {
                "One": {"$ref": "./one.yaml#/Schema"},
                "Two": {"$ref": "./two.yaml#/Schema"},
            }
        }
    }

    with pytest.raises(ExternalReferenceError, match="Total external"):
        resolver.resolve_external_refs(spec, root, main)


def test_rejects_excessive_document_nesting(tmp_path, monkeypatch):
    import backend.services.external_ref_resolver as resolver

    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    (root / "schema.json").write_text(
        '{"Schema": {"type": "object"}}'
    )

    monkeypatch.setattr(
        resolver, "MAX_DOCUMENT_NESTING_DEPTH", 5
    )

    nested = {"value": "end"}

    for _ in range(10):
        nested = {"child": nested}

    spec = {
        "components": {
            "schemas": {
                "Nested": {
                    "$ref": "./schema.json#/Schema",
                    "example": nested,
                }
            }
        }
    }

    with pytest.raises(
        ExternalReferenceError,
        match="Maximum document nesting depth",
    ):
        resolver.resolve_external_refs(spec, root, main)


def test_resolves_escaped_slash_in_json_pointer(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    schema = root / "schema.json"
    schema.write_text('{"My/Schema": {"type": "string"}}')

    spec = {
        "schema": {
            "$ref": "./schema.json#/My~1Schema"
        }
    }

    resolved = resolve_external_refs(spec, root, main)

    assert resolved["schema"]["type"] == "string"


def test_resolves_percent_encoded_json_pointer(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    schema = root / "schema.json"
    schema.write_text('{"My Schema": {"type": "string"}}')

    spec = {
        "schema": {
            "$ref": "./schema.json#/My%20Schema"
        }
    }

    resolved = resolve_external_refs(spec, root, main)

    assert resolved["schema"]["type"] == "string"


def test_rejects_deeply_nested_json_reference(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    # Create JSON nested beyond the parser's recursion limit.
    deeply_nested_json = "[" * 2000 + "0" + "]" * 2000
    (root / "deep.json").write_text(deeply_nested_json)

    spec = {
        "$ref": "./deep.json"
    }

    with pytest.raises(
        ExternalReferenceError,
        match="too deeply nested",
    ):
        resolve_external_refs(spec, root, main)

def test_rejects_malformed_reference_url(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main = root / "openapi.yaml"
    main.touch()

    spec = {
        "$ref": "http://[invalid"
    }

    with pytest.raises(
        ExternalReferenceError,
        match="Invalid reference URL",
    ):
        resolve_external_refs(spec, root, main)