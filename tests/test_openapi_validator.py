from backend.services.openapi_validator import validate_openapi_content


VALID_OPENAPI = """
openapi: 3.0.3
info:
  title: Test API
  version: 1.0.0
paths: {}
"""


def test_valid_openapi_specification():
    result = validate_openapi_content(
        VALID_OPENAPI,
        "test-api.yaml",
    )

    assert result["valid"] is True
    assert result["errors"] == []


def test_invalid_openapi_specification():
    invalid_spec = """
openapi: 3.0.3
paths: {}
"""

    result = validate_openapi_content(
        invalid_spec,
        "invalid-api.yaml",
    )

    assert result["valid"] is False
    assert len(result["errors"]) > 0


def test_unsupported_file_type():
    result = validate_openapi_content(
        "some content",
        "test.txt",
    )

    assert result["valid"] is False
    assert "Unsupported file type" in result["errors"][0]


def test_invalid_yaml_syntax():
    result = validate_openapi_content(
        "openapi: [invalid yaml",
        "broken.yaml",
    )

    assert result["valid"] is False
    assert "File parsing failed" in result["errors"][0]


def test_unsupported_openapi_version_returns_clear_error():
    content = """
openapi: "4.0.0"
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "unsupported.yaml")

    assert result["valid"] is False
    assert result["errors"]
    assert "Unsupported OpenAPI version" in result["errors"][0]
    assert "4.0.0" in result["errors"][0]


def test_invalid_openapi_version_returns_clear_error():
    content = """
openapi: "invalid"
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "invalid-version.yaml")

    assert result["valid"] is False
    assert "Unsupported OpenAPI version" in result["errors"][0]


def test_null_openapi_version_does_not_crash():
    content = """
openapi: null
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "null-version.yaml")

    assert result["valid"] is False
    assert "must be a string" in result["errors"][0]


def test_numeric_openapi_version_does_not_crash():
    content = """
openapi: 3.0
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "numeric-version.yaml")

    assert result["valid"] is False
    assert "must be a string" in result["errors"][0]


def test_missing_openapi_version_returns_clear_error():
    content = """
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "missing-version.yaml")

    assert result["valid"] is False
    assert "Missing OpenAPI version" in result["errors"][0]


def test_both_version_fields_are_rejected():
    content = """
swagger: "2.0"
openapi: "3.0.3"
info:
  title: Test API
  version: 1.0.0
paths: {}
"""
    result = validate_openapi_content(content, "ambiguous-version.yaml")

    assert result["valid"] is False
    assert "exactly one version field" in result["errors"][0]
