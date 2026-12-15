from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile
import io
import stat


MAX_BUNDLE_UPLOAD_SIZE = 20 * 1024 * 1024
MAX_BUNDLE_EXTRACTED_SIZE = 15 * 1024 * 1024
MAX_BUNDLE_FILE_SIZE = 5 * 1024 * 1024
MAX_BUNDLE_FILES = 101
MAX_BUNDLE_ENTRIES = 202
CHUNK_SIZE = 64 * 1024


class BundleError(ValueError):
    """Raised when an uploaded API bundle is unsafe or invalid."""


def _safe_relative_path(name: str, *, directory: bool = False) -> PurePosixPath:
    if not isinstance(name, str) or not name:
        raise BundleError("Bundle contains an invalid file path.")

    if "\x00" in name or "\\" in name or name.startswith("/"):
        raise BundleError("Bundle contains an unsafe file path.")

    raw_parts = name.split("/")

    if directory and raw_parts[-1] == "":
        raw_parts = raw_parts[:-1]

    if (
        not raw_parts
        or any(part in ("", ".", "..") for part in raw_parts)
        or raw_parts[0].endswith(":")
    ):
        raise BundleError("Bundle contains an unsafe file path.")

    return PurePosixPath(*raw_parts)


@contextmanager
def extract_zip_bundle(bundle_content: bytes, main_file: str):
    """
    Safely extract an uploaded ZIP bundle into a temporary directory.

    Yields:
        (bundle_root, main_file_path)

    The temporary directory is automatically removed after use.
    """

    if len(bundle_content) > MAX_BUNDLE_UPLOAD_SIZE:
        raise BundleError("ZIP upload exceeds the 20 MB limit.")

    main_relative_path = _safe_relative_path(main_file)

    try:
        with TemporaryDirectory(prefix="api-contract-bundle-") as temp_dir:
            bundle_root = Path(temp_dir).resolve()
            seen_paths = set()
            extracted_total = 0
            extracted_files = 0
            total_entries = 0

            try:
                archive = ZipFile(io.BytesIO(bundle_content))

            except BadZipFile as error:
                raise BundleError("Uploaded file is not a valid ZIP archive.") from error

            with archive:
                for info in archive.infolist():
                    total_entries += 1

                    if total_entries > MAX_BUNDLE_ENTRIES:
                        raise BundleError("ZIP contains too many entries.")

                    is_directory = info.is_dir()
                    relative_path = _safe_relative_path(
                        info.filename,
                        directory=is_directory,
                    )

                    path_key = relative_path.as_posix()

                    if path_key in seen_paths:
                        raise BundleError("ZIP contains duplicate file paths.")

                    seen_paths.add(path_key)

                    unix_mode = info.external_attr >> 16

                    if stat.S_ISLNK(unix_mode):
                        raise BundleError("ZIP symlink entries are not allowed.")

                    if info.flag_bits & 0x1:
                        raise BundleError("Encrypted ZIP entries are not allowed.")

                    if is_directory:
                        continue

                    extracted_files += 1

                    if extracted_files > MAX_BUNDLE_FILES:
                        raise BundleError("ZIP contains too many files.")

                    if info.file_size > MAX_BUNDLE_FILE_SIZE:
                        raise BundleError("A ZIP file exceeds the 5 MB limit.")

                    if (
                        extracted_total + info.file_size
                        > MAX_BUNDLE_EXTRACTED_SIZE
                    ):
                        raise BundleError(
                            "Total extracted ZIP size exceeds the 15 MB limit."
                        )

                    destination = bundle_root.joinpath(*relative_path.parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)

                    written = 0

                    try:
                        with archive.open(info, "r") as source:
                            with destination.open("xb") as target:
                                while True:
                                    chunk = source.read(CHUNK_SIZE)

                                    if not chunk:
                                        break

                                    written += len(chunk)

                                    if (
                                        written > MAX_BUNDLE_FILE_SIZE
                                        or extracted_total + written
                                        > MAX_BUNDLE_EXTRACTED_SIZE
                                    ):
                                        raise BundleError(
                                            "Extracted ZIP data exceeds size limits."
                                        )

                                    target.write(chunk)

                    except BundleError:
                        raise

                    except (OSError, BadZipFile, RuntimeError) as error:
                        raise BundleError(
                            "Could not safely extract the ZIP archive."
                        ) from error

                    if written != info.file_size:
                        raise BundleError("ZIP entry size does not match its contents.")

                    extracted_total += written

            main_path = bundle_root.joinpath(*main_relative_path.parts)

            if not main_path.is_file():
                raise BundleError(
                    "The specified main OpenAPI file was not found in the ZIP."
                )

            yield bundle_root, main_path

    except BundleError:
        raise

    except (OSError, BadZipFile) as error:
        raise BundleError("Could not process the uploaded ZIP bundle.") from error
