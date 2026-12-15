from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


VALID_OPENAPI = """
openapi: 3.0.3
info:
  title: Test API
  version: 1.0.0
paths: {}
"""


def test_upload_valid_openapi_file():
    response = client.post(
        "/api/v1/validate",
        files={
            "file": (
                "api.yaml",
                VALID_OPENAPI,
                "application/yaml",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_upload_invalid_openapi_file():
    invalid_openapi = """
openapi: 3.0.3
paths: {}
"""

    response = client.post(
        "/api/v1/validate",
        files={
            "file": (
                "invalid.yaml",
                invalid_openapi,
                "application/yaml",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert len(response.json()["errors"]) > 0


def test_upload_unsupported_file():
    response = client.post(
        "/api/v1/validate",
        files={
            "file": (
                "document.txt",
                "Some text",
                "text/plain",
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False


def test_upload_file_exceeding_size_limit():
    large_content = b"a" * (5 * 1024 * 1024 + 1)

    response = client.post(
        "/api/v1/validate",
        files={
            "file": (
                "large.yaml",
                large_content,
                "application/yaml",
            )
        },
    )

    assert response.status_code == 413


def test_upload_openapi_with_missing_internal_reference_returns_validation_error():
    spec = """
openapi: 3.0.3
info:
  title: Ref Test
  version: 1.0.0
paths:
  /users:
    get:
      responses:
        '200':
          description: Success
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Missing'
components:
  schemas: {}
"""

    response = client.post(
        "/api/v1/validate",
        files={"file": ("api.yaml", spec, "application/yaml")},
        headers={"Origin": "http://localhost:5500"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert any(
        "/components/schemas/Missing" in error
        for error in response.json()["errors"]
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:5500"
