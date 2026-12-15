import io
from zipfile import ZipFile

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


def make_zip(files):
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        for name, content in files:
            archive.writestr(name, content)

    return buffer.getvalue()


def test_validate_bundle_endpoint():
    bundle = make_zip([
        ("openapi.yaml", VALID_OPENAPI),
    ])

    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", bundle, "application/zip"),
        },
        data={"main_file": "openapi.yaml"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_validate_bundle_with_external_reference():
    main_spec = """
openapi: 3.0.3
info:
  title: Test API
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
                $ref: schemas/user.yaml
"""

    schema = """
type: object
properties:
  id:
    type: integer
"""

    bundle = make_zip([
        ("openapi.yaml", main_spec),
        ("schemas/user.yaml", schema),
    ])

    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", bundle, "application/zip"),
        },
        data={"main_file": "openapi.yaml"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_validate_invalid_zip_bundle():
    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", b"not a zip", "application/zip"),
        },
        data={"main_file": "openapi.yaml"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False


def test_validate_bundle_missing_main_file():
    bundle = make_zip([
        ("other.yaml", VALID_OPENAPI),
    ])

    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", bundle, "application/zip"),
        },
        data={"main_file": "openapi.yaml"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False


def test_validate_bundle_unsupported_extension():
    bundle = make_zip([
        ("openapi.txt", "not OpenAPI"),
    ])

    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", bundle, "application/zip"),
        },
        data={"main_file": "openapi.txt"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False


def test_validate_bundle_upload_over_size_limit():
    large_content = b"x" * (20 * 1024 * 1024 + 1)

    response = client.post(
        "/api/v1/validate-bundle",
        files={
            "file": ("bundle.zip", large_content, "application/zip"),
        },
        data={"main_file": "openapi.yaml"},
    )

    assert response.status_code == 413
