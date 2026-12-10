from backend.folder_processor import should_include_file


test_cases = {
    "project/main.py": True,
    "project/src/train.py": True,
    "project/README.md": True,
    "project/data/sales.csv": True,
    "project/notes/unit6.pdf": True,
    "project/notebooks/analysis.ipynb": True,
    "project/report.docx": True,

    "project/.venv/lib/test.py": False,
    "project/node_modules/index.js": False,
    "project/.git/config": False,
    "project/__pycache__/test.pyc": False,
    "project/.env": False,
    "project/.env.local": False,
    "project/credentials.json": False,
    "project/secrets.json": False,
    "project/image.jpg": False,
    "project/model.pkl": False,
    "project/app.exe": False,

    "../outside.py": False,
    "/absolute/path.py": False,
    "C:\\Users\\test.py": False,

    "project\\src\\main.py": True,
    "project/MAIN.PY": True
}


for path, expected in test_cases.items():

    result = should_include_file(path)

    assert result == expected, (
        f"Failed: {path}, "
        f"expected {expected}, got {result}"
    )

    print(f"PASSED: {path} -> {result}")


print(
    f"\nAll {len(test_cases)} "
    "folder filtering tests passed."
)

from backend.folder_processor import (
    normalize_relative_path,
    prepare_folder_files
)


# Test path normalization.
assert normalize_relative_path(
    "project\\src\\main.py"
) == "project/src/main.py"

print("PASSED: Windows path normalization.")


# Test invalid paths.
invalid_paths = [
    "",
    "../main.py",
    "project/../main.py",
    "/project/main.py",
    "C:\\Users\\main.py",
    "project//main.py",
    "project/./main.py",
    "project/main.py\x00"
]

for path in invalid_paths:

    try:
        normalize_relative_path(path)

    except ValueError:
        pass

    else:
        raise AssertionError(
            f"Unsafe path accepted: {path}"
        )

print("PASSED: All invalid paths rejected.")


# Test complete folder preparation.
sample_paths = [
    "project/main.py",
    "project/src/train.py",
    "project/README.md",
    "project/data/sales.csv",
    "project/notes/unit6.pdf",
    "project/.venv/lib/test.py",
    "project/.git/config",
    "project/.env",
    "project/image.jpg",
    "../outside.py",
    "project\\src\\train.py"
]

result = prepare_folder_files(sample_paths)

assert result["total_files"] == 11
assert result["included_count"] == 5
assert result["skipped_count"] == 6

print("PASSED: Folder preparation counts.")


# Test generated file metadata.
first_file = result["included_files"][0]

assert first_file["filename"] == "main.py"
assert first_file["file_type"] == "py"
assert first_file["relative_path"] == "project/main.py"

print("PASSED: File metadata generation.")


# Test duplicate detection.
assert any(
    file["reason"] == "Duplicate file path"
    for file in result["skipped_files"]
)

print("PASSED: Duplicate path detection.")


# Display included files.
print("\nINCLUDED FILES:")

for file in result["included_files"]:
    print(file["relative_path"])


# Display skipped files.
print("\nSKIPPED FILES:")

for file in result["skipped_files"]:
    print(f'{file["path"]}: {file["reason"]}')


print("\nAll folder preparation tests passed.")