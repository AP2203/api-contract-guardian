import io
from zipfile import ZipFile

from backend.services.bundle_service import validate_openapi_bundle


VALID_OPENAPI = """
openapi: 3.0.3
info:
  title: Test API
  version: 1.0.0
paths:
  /users:
    get:
      responses:
        '200':
          description: Successful response
"""


def make_zip(files):
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        for name, content in files:
            archive.writestr(name, content)

    return buffer.getvalue()


def test_validate_valid_bundle():
    bundle = make_zip([
        ("openapi.yaml", VALID_OPENAPI),
    ])

    result = validate_openapi_bundle(bundle, "openapi.yaml")

    assert result["valid"] is True
    assert result["errors"] == []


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
          description: Successful response
          content:
            application/json:
              schema:
                $ref: schemas/user.yaml
"""

    user_schema = """
type: object
properties:
  id:
    type: integer
"""

    bundle = make_zip([
        ("openapi.yaml", main_spec),
        ("schemas/user.yaml", user_schema),
    ])

    result = validate_openapi_bundle(bundle, "openapi.yaml")

    assert result["valid"] is True
    assert result["errors"] == []


def test_reject_bundle_with_missing_external_reference():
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
          description: Successful response
          content:
            application/json:
              schema:
                $ref: schemas/missing.yaml
"""

    bundle = make_zip([
        ("openapi.yaml", main_spec),
    ])

    result = validate_openapi_bundle(bundle, "openapi.yaml")

    assert result["valid"] is False
    assert "does not exist" in result["errors"][0]


def test_reject_invalid_openapi_bundle():
    invalid_spec = """
openapi: 3.0.3
info:
  title: Test API
paths: {}
"""

    bundle = make_zip([
        ("openapi.yaml", invalid_spec),
    ])

    result = validate_openapi_bundle(bundle, "openapi.yaml")

    assert result["valid"] is False
    assert result["errors"]


def test_reject_unsupported_main_file_extension():
    bundle = make_zip([
        ("openapi.txt", "not an OpenAPI file"),
    ])

    result = validate_openapi_bundle(bundle, "openapi.txt")

    assert result["valid"] is False
    assert "Unsupported file type" in result["errors"][0]


def test_reject_invalid_main_file_yaml():
    bundle = make_zip([
        ("openapi.yaml", "openapi: [invalid"),
    ])

    result = validate_openapi_bundle(bundle, "openapi.yaml")

    assert result["valid"] is False
    assert "invalid JSON/YAML" in result["errors"][0]
