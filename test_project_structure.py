from backend.project_structure import (
    build_project_structure,
    generate_project_structure
)


relative_paths = [
    "AyushAI/backend/api.py",
    "AyushAI/backend/database.py",
    "AyushAI/backend/rag.py",
    "AyushAI/backend/utils/helpers.py",
    "AyushAI/frontend/index.html",
    "AyushAI/frontend/style.css",
    "AyushAI/frontend/script.js",
    "AyushAI/README.md",
    "AyushAI/requirements.txt"
]


tree = build_project_structure(relative_paths)

assert "AyushAI" in tree

print("PASSED: Root folder preserved.")


assert "backend" in tree["AyushAI"]
assert "frontend" in tree["AyushAI"]

print("PASSED: Subdirectories preserved.")


assert "helpers.py" in (
    tree["AyushAI"]["backend"]["utils"]
)

print("PASSED: Nested directories preserved.")


assert tree["AyushAI"]["README.md"] is None

print("PASSED: Files correctly represented.")


structure = generate_project_structure(relative_paths)

for relative_path in relative_paths:

    filename = relative_path.split("/")[-1]

    assert filename in structure

print("PASSED: All filenames included.")


duplicate_paths = relative_paths + [
    "AyushAI/backend/api.py"
]

assert generate_project_structure(
    duplicate_paths
) == structure

print("PASSED: Duplicate paths handled.")


assert generate_project_structure([]) == ""

print("PASSED: Empty folder handled.")


try:

    generate_project_structure([
        "../unsafe.py"
    ])

    raise AssertionError(
        "Unsafe path was accepted."
    )

except ValueError:

    print("PASSED: Unsafe paths rejected.")


print("\nPROJECT STRUCTURE:\n")

print(structure)

print("\nAll project structure tests passed.")