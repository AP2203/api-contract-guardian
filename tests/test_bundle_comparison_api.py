import io
from zipfile import ZipFile

from fastapi.testclient import TestClient

from backend.app import app


client = TestClient(app)


OLD_SPEC = """
openapi: 3.0.3
info:
  title: Student API
  version: 1.0.0
paths:
  /students:
    get:
      responses:
        '200':
          description: Success
          content:
            application/json:
              schema:
                $ref: schemas/student.yaml
components: {}
"""

NEW_SPEC = """
openapi: 3.0.3
info:
  title: Student API
  version: 2.0.0
paths:
  /students:
    get:
      responses:
        '200':
          description: Success
          content:
            application/json:
              schema:
                $ref: schemas/student.yaml
components: {}
"""

OLD_SCHEMA = """
type: object
properties:
  id:
    type: integer
  name:
    type: string
required:
  - id
  - name
"""

NEW_SCHEMA = """
type: object
properties:
  id:
    type: string
required:
  - id
"""


def make_zip(files):
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        for name, content in files:
            archive.writestr(name, content)

    return buffer.getvalue()


def compare_bundles(old_bundle, new_bundle, headers=None):
    return client.post(
        "/api/v1/compare-bundles",
        files={
            "old_bundle": (
                "old.zip",
                old_bundle,
                "application/zip",
            ),
            "new_bundle": (
                "new.zip",
                new_bundle,
                "application/zip",
            ),
        },
        data={
            "old_main_file": "openapi.yaml",
            "new_main_file": "openapi.yaml",
        },
        headers=headers,
    )


def test_compare_bundles_detects_external_schema_changes():
    old_bundle = make_zip([
        ("openapi.yaml", OLD_SPEC),
        ("schemas/student.yaml", OLD_SCHEMA),
    ])

    new_bundle = make_zip([
        ("openapi.yaml", NEW_SPEC),
        ("schemas/student.yaml", NEW_SCHEMA),
    ])

    response = compare_bundles(old_bundle, new_bundle)

    assert response.status_code == 200

    data = response.json()

    assert data["breaking"] is True
    assert data["summary"]["total_breaking_changes"] >= 1

    change_types = {
        change["type"]
        for change in data["breaking_changes"]
    }

    assert "response_type_changed" in change_types
    assert "response_field_removed" in change_types


def test_compare_identical_bundles_has_no_breaking_changes():
    bundle = make_zip([
        ("openapi.yaml", OLD_SPEC),
        ("schemas/student.yaml", OLD_SCHEMA),
    ])

    response = compare_bundles(bundle, bundle)

    assert response.status_code == 200

    data = response.json()

    assert data["breaking"] is False
    assert data["summary"]["total_breaking_changes"] == 0


def test_compare_bundles_rejects_missing_external_reference():
    old_bundle = make_zip([
        ("openapi.yaml", OLD_SPEC),
        ("schemas/student.yaml", OLD_SCHEMA),
    ])

    new_bundle = make_zip([
        ("openapi.yaml", NEW_SPEC),
    ])

    response = compare_bundles(old_bundle, new_bundle)

    assert response.status_code == 422
    assert "does not exist" in response.json()["detail"].lower()


def test_compare_bundles_rejects_invalid_zip():
    valid_bundle = make_zip([
        ("openapi.yaml", OLD_SPEC),
        ("schemas/student.yaml", OLD_SCHEMA),
    ])

    response = compare_bundles(b"not a zip", valid_bundle)

    assert response.status_code == 422
    assert "valid zip" in response.json()["detail"].lower()


def test_compare_bundles_rejects_missing_main_file():
    old_bundle = make_zip([
        ("other.yaml", OLD_SPEC),
    ])

    new_bundle = make_zip([
        ("openapi.yaml", NEW_SPEC),
        ("schemas/student.yaml", NEW_SCHEMA),
    ])

    response = compare_bundles(old_bundle, new_bundle)

    assert response.status_code == 422
    assert "main openapi file" in response.json()["detail"].lower()


def test_compare_bundles_rejects_oversized_upload():
    large_bundle = b"x" * (20 * 1024 * 1024 + 1)

    valid_bundle = make_zip([
        ("openapi.yaml", OLD_SPEC),
        ("schemas/student.yaml", OLD_SCHEMA),
    ])

    response = compare_bundles(large_bundle, valid_bundle)

    assert response.status_code == 413
    assert "20 mb" in response.json()["detail"].lower()


def test_compare_bundles_rejects_missing_internal_reference_with_cors():
    invalid_spec = """
openapi: 3.0.3
info:
  title: Internal Ref Test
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

    bundle = make_zip([
        ("openapi.yaml", invalid_spec),
    ])

    response = compare_bundles(
        bundle,
        bundle,
        headers={"Origin": "http://localhost:5500"},
    )

    assert response.status_code == 422
    assert "/components/schemas/Missing" in response.json()["detail"]
    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:5500"
    )
