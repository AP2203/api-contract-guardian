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
