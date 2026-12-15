from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


OLD_API = """
openapi: 3.0.3
info:
  title: Student API
  version: 1.0.0
paths:
  /students:
    get:
      responses:
        "200":
          description: Student list
    post:
      responses:
        "201":
          description: Student created
components:
  schemas:
    Student:
      type: object
      properties:
        id:
          type: integer
        name:
          type: string
        email:
          type: string
      required:
        - id
        - name
        - email
"""


NEW_API = """
openapi: 3.0.3
info:
  title: Student API
  version: 2.0.0
paths:
  /students:
    get:
      responses:
        "200":
          description: Student list
components:
  schemas:
    Student:
      type: object
      properties:
        id:
          type: string
        name:
          type: string
      required:
        - id
        - name
"""


def test_compare_two_openapi_files():
    response = client.post(
        "/api/v1/compare",
        files={
            "old_file": ("old-api.yaml", OLD_API, "application/yaml"),
            "new_file": ("new-api.yaml", NEW_API, "application/yaml"),
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["breaking"] is True
    assert data["summary"]["total_breaking_changes"] == 3

    change_types = {
        change["type"]
        for change in data["breaking_changes"]
    }

    assert "method_removed" in change_types
    assert "type_changed" in change_types
    assert "field_removed" in change_types


def test_compare_rejects_invalid_openapi_file():
    invalid_api = """
openapi: 3.0.3
paths: {}
"""

    response = client.post(
        "/api/v1/compare",
        files={
            "old_file": ("old-api.yaml", OLD_API, "application/yaml"),
            "new_file": (
                "invalid-api.yaml",
                invalid_api,
                "application/yaml",
            ),
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"]["file"] == "new_file"


def test_compare_rejects_file_over_size_limit():
    large_file = b"a" * (5 * 1024 * 1024 + 1)

    response = client.post(
        "/api/v1/compare",
        files={
            "old_file": ("old-api.yaml", OLD_API, "application/yaml"),
            "new_file": ("large.yaml", large_file, "application/yaml"),
        },
    )

    assert response.status_code == 413


def test_compare_rejects_missing_internal_reference_with_cors_header():
    invalid_api = """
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
        "/api/v1/compare",
        files={
            "old_file": ("old-api.yaml", OLD_API, "application/yaml"),
            "new_file": ("new-api.yaml", invalid_api, "application/yaml"),
        },
        headers={"Origin": "http://localhost:5500"},
    )

    assert response.status_code == 422
    assert response.headers["access-control-allow-origin"] == "http://localhost:5500"
    assert any(
        "/components/schemas/Missing" in error
        for error in response.json()["detail"]["errors"]
    )
