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
