from pathlib import PurePosixPath

from backend.document_processor import SUPPORTED_FILE_TYPES


EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
    ".ipynb_checkpoints",
    "dist",
    "build"
}


EXCLUDED_FILES = {
    ".env",
    ".gitignore",
    ".DS_Store",
    "thumbs.db",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_ed25519"
}

def normalize_relative_path(relative_path):

    if not isinstance(relative_path, str):
        raise ValueError("Relative path must be a string.")

    normalized_path = relative_path.replace("\\", "/")

    if not normalized_path.strip():
        raise ValueError("Relative path cannot be empty.")

    if (
        normalized_path.startswith("/")
        or ":" in normalized_path
        or "\x00" in normalized_path
    ):
        raise ValueError("Unsafe relative path.")

    parts = normalized_path.split("/")

    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("Invalid path component.")

    if any(not part.strip() for part in parts):
        raise ValueError("Empty path component.")

    return "/".join(parts)

def should_include_file(relative_path):

    try:
        normalized_path = normalize_relative_path(
            relative_path
        )
    except ValueError:
        return False

    path = PurePosixPath(normalized_path)

    # Exclude unnecessary directories.
    for part in path.parts[:-1]:
        if part.lower() in EXCLUDED_DIRECTORIES:
            return False

    filename = path.name.lower()

    # Exclude sensitive and unnecessary files.
    if filename in {
        name.lower() for name in EXCLUDED_FILES
    }:
        return False

    if filename.startswith(".env."):
        return False

    extension = path.suffix.lower().lstrip(".")

    return extension in SUPPORTED_FILE_TYPES

def prepare_folder_files(relative_paths):

    included_files = []
    skipped_files = []
    seen_paths = set()

    for original_path in relative_paths:

        try:
            normalized_path = normalize_relative_path(
                original_path
            )

        except ValueError:
            skipped_files.append({
                "path": original_path,
                "reason": "Invalid or unsafe path"
            })
            continue

        if not should_include_file(normalized_path):
            skipped_files.append({
                "path": original_path,
                "reason": "Excluded or unsupported file"
            })
            continue

        if normalized_path in seen_paths:
            skipped_files.append({
                "path": original_path,
                "reason": "Duplicate file path"
            })
            continue

        seen_paths.add(normalized_path)

        path = PurePosixPath(normalized_path)

        included_files.append({
            "original_path": original_path,
            "relative_path": normalized_path,
            "filename": path.name,
            "file_type": path.suffix.lower().lstrip(".")
        })

    return {
        "included_files": included_files,
        "skipped_files": skipped_files,
        "total_files": len(relative_paths),
        "included_count": len(included_files),
        "skipped_count": len(skipped_files)
    }