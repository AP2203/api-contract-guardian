from pathlib import Path

import pytest

from backend.services.external_ref_resolver import (
    ExternalReferenceError,
    resolve_reference_path,
)


def test_resolves_relative_reference(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    schema = root / "student.yaml"
    schema.touch()

    result = resolve_reference_path(
        root,
        main_file,
        "./student.yaml",
    )

    assert result == schema.resolve()


def test_resolves_nested_reference(tmp_path):
    root = tmp_path / "bundle"
    schemas = root / "schemas"
    schemas.mkdir(parents=True)

    main_file = root / "openapi.yaml"
    main_file.touch()

    schema = schemas / "student.yaml"
    schema.touch()

    result = resolve_reference_path(
        root,
        main_file,
        "./schemas/student.yaml",
    )

    assert result == schema.resolve()


def test_allows_json_pointer_fragment(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    schema = root / "student.yaml"
    schema.touch()

    result = resolve_reference_path(
        root,
        main_file,
        "./student.yaml#/Student",
    )

    assert result == schema.resolve()


def test_rejects_path_traversal(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    with pytest.raises(ExternalReferenceError):
        resolve_reference_path(
            root,
            main_file,
            "../outside.yaml",
        )


def test_rejects_absolute_path(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    with pytest.raises(ExternalReferenceError):
        resolve_reference_path(
            root,
            main_file,
            "/etc/passwd",
        )


def test_rejects_remote_url(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    with pytest.raises(ExternalReferenceError):
        resolve_reference_path(
            root,
            main_file,
            "https://example.com/schema.yaml",
        )


def test_rejects_missing_file(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    with pytest.raises(ExternalReferenceError):
        resolve_reference_path(
            root,
            main_file,
            "./missing.yaml",
        )


def test_rejects_symlink_outside_bundle(tmp_path):
    root = tmp_path / "bundle"
    root.mkdir()

    main_file = root / "openapi.yaml"
    main_file.touch()

    outside = tmp_path / "outside.yaml"
    outside.touch()

    link = root / "outside-link.yaml"
    link.symlink_to(outside)

    with pytest.raises(ExternalReferenceError):
        resolve_reference_path(
            root,
            main_file,
            "./outside-link.yaml",
        )
