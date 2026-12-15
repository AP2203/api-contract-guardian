import io
import stat
from zipfile import ZipFile, ZipInfo

import pytest

from backend.services.bundle_loader import (
    BundleError,
    MAX_BUNDLE_FILE_SIZE,
    MAX_BUNDLE_FILES,
    MAX_BUNDLE_ENTRIES,
    MAX_BUNDLE_EXTRACTED_SIZE,
    MAX_BUNDLE_UPLOAD_SIZE,
    extract_zip_bundle,
)


def make_zip(files):
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        for name, content in files:
            archive.writestr(name, content)

    return buffer.getvalue()


def test_extract_valid_bundle():
    content = make_zip([
        ("openapi.yaml", b"openapi: 3.0.3"),
        ("schemas/user.yaml", b"type: object"),
    ])

    with extract_zip_bundle(content, "openapi.yaml") as (root, main):
        assert main.is_file()
        assert main.read_bytes() == b"openapi: 3.0.3"
        assert (root / "schemas/user.yaml").is_file()


def test_reject_invalid_zip():
    with pytest.raises(BundleError, match="valid ZIP"):
        with extract_zip_bundle(b"not-a-zip", "openapi.yaml"):
            pass


@pytest.mark.parametrize(
    "filename",
    [
        "../outside.yaml",
        "/etc/passwd",
        "folder/../../outside.yaml",
        r"folder\outside.yaml",
        "C:/outside.yaml",
    ],
)
def test_reject_unsafe_main_file_path(filename):
    content = make_zip([("openapi.yaml", b"openapi: 3.0.3")])

    with pytest.raises(BundleError):
        with extract_zip_bundle(content, filename):
            pass


def test_reject_zip_path_traversal():
    content = make_zip([
        ("../outside.yaml", b"unsafe"),
        ("openapi.yaml", b"openapi: 3.0.3"),
    ])

    with pytest.raises(BundleError, match="unsafe file path"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass


def test_reject_missing_main_file():
    content = make_zip([("other.yaml", b"openapi: 3.0.3")])

    with pytest.raises(BundleError, match="not found"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass


def test_reject_duplicate_paths():
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        archive.writestr("openapi.yaml", b"first")
        archive.writestr("openapi.yaml", b"second")

    with pytest.raises(BundleError, match="duplicate"):
        with extract_zip_bundle(buffer.getvalue(), "openapi.yaml"):
            pass


def test_reject_symlink_entries():
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        info = ZipInfo("link.yaml")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "openapi.yaml")

    with pytest.raises(BundleError, match="symlink"):
        with extract_zip_bundle(buffer.getvalue(), "link.yaml"):
            pass


def test_reject_encrypted_entries():
    buffer = io.BytesIO()

    with ZipFile(buffer, "w") as archive:
        info = ZipInfo("openapi.yaml")
        info.flag_bits |= 0x1
        archive.writestr(info, b"content")

    # ZIP writers may clear the encryption flag, so check only if preserved.
    with ZipFile(io.BytesIO(buffer.getvalue())) as archive:
        encrypted = bool(archive.infolist()[0].flag_bits & 0x1)

    if encrypted:
        with pytest.raises(BundleError, match="Encrypted"):
            with extract_zip_bundle(buffer.getvalue(), "openapi.yaml"):
                pass


def test_reject_file_over_size_limit():
    content = make_zip([
        ("openapi.yaml", b"a" * (MAX_BUNDLE_FILE_SIZE + 1)),
    ])

    with pytest.raises(BundleError, match="5 MB"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass


def test_reject_total_extracted_size_limit():
    content = make_zip([
        ("openapi.yaml", b"a" * (MAX_BUNDLE_FILE_SIZE)),
        ("file1.yaml", b"b" * (MAX_BUNDLE_FILE_SIZE)),
        ("file2.yaml", b"c" * (MAX_BUNDLE_FILE_SIZE)),
        ("file3.yaml", b"d" * 1),
    ])

    with pytest.raises(BundleError, match="15 MB"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass


def test_reject_too_many_files():
    files = [
        (f"file_{index}.yaml", b"x")
        for index in range(MAX_BUNDLE_FILES + 1)
    ]
    content = make_zip(files)

    with pytest.raises(BundleError, match="too many files"):
        with extract_zip_bundle(content, "file_0.yaml"):
            pass


def test_reject_upload_over_size_limit():
    content = b"x" * (MAX_BUNDLE_UPLOAD_SIZE + 1)

    with pytest.raises(BundleError, match="20 MB"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass



def test_reject_too_many_zip_entries_including_directories():
    entries = [
        (f"directory_{index}/", b"")
        for index in range(MAX_BUNDLE_ENTRIES + 1)
    ]
    content = make_zip(entries)

    with pytest.raises(BundleError, match="too many entries"):
        with extract_zip_bundle(content, "openapi.yaml"):
            pass
