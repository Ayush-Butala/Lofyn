from pathlib import Path
from tempfile import TemporaryDirectory

from backend.multi_document import (
    load_multi_documents,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, f"FAILED: {description}"

    passed += 1

    print(f"PASSED: {description}")


def make_document(
    document_id,
    path,
    status="ready",
    relative_path=None
):

    return {
        "id": document_id,
        "filename": path.name,
        "stored_path": str(path),
        "file_type": path.suffix.lstrip("."),
        "relative_path": relative_path,
        "status": status,
        "folder_id": None,
    }


with TemporaryDirectory() as temp_directory:

    root = Path(temp_directory)

    first_file = root / "first.txt"

    second_file = root / "second.txt"

    third_file = root / "third.py"

    empty_file = root / "empty.txt"

    missing_file = root / "missing.txt"

    first_file.write_text(
        "Machine learning is a branch of AI.",
        encoding="utf-8"
    )

    second_file.write_text(
        "Deep learning uses neural networks.",
        encoding="utf-8"
    )

    third_file.write_text(
        "def add(a, b):\n    return a + b\n",
        encoding="utf-8"
    )

    empty_file.write_text(
        "",
        encoding="utf-8"
    )

    documents = [

        make_document(
            "doc-1",
            first_file
        ),

        make_document(
            "doc-2",
            second_file
        ),

        make_document(
            "doc-3",
            third_file,
            relative_path="Project/src/third.py"
        ),
    ]

    # -----------------------------------------------------
    # 1. SUCCESSFUL DOCUMENT LOADING
    # -----------------------------------------------------

    result = load_multi_documents(
        documents
    )

    check(
        result["requested_count"] == 3,
        "Requested document count recorded"
    )

    check(
        result["loaded_count"] == 3,
        "All three documents loaded"
    )

    check(
        result["failed_count"] == 0,
        "No loading failures"
    )

    check(
        result["all_documents_loaded"],
        "Complete loading status"
    )

    check(
        result["can_analyze"],
        "Successfully loaded collection can be analyzed"
    )

    check(
        result["loading_percentage"] == 100.0,
        "Complete loading percentage"
    )

    check(
        result["warnings"] == [],
        "Successful loading produces no warnings"
    )

    check(
        result["failed_documents"] == [],
        "No failed document records"
    )

    # -----------------------------------------------------
    # 2. CONTENT AND METADATA PRESERVATION
    # -----------------------------------------------------

    loaded = result["documents"]

    check(
        loaded[0]["text"]
        == "Machine learning is a branch of AI.",
        "First document content preserved"
    )

    check(
        loaded[1]["text"]
        == "Deep learning uses neural networks.",
        "Second document content preserved"
    )

    check(
        "def add(a, b):" in loaded[2]["text"],
        "Python source content preserved"
    )

    check(
        loaded[0]["document_id"] == "doc-1",
        "Document identity preserved"
    )

    check(
        loaded[2]["relative_path"]
        == "Project/src/third.py",
        "Relative source path preserved"
    )

    check(
        loaded[2]["file_type"] == "py",
        "File type preserved"
    )

    check(
        [
            document["document_id"]
            for document in loaded
        ] == ["doc-1", "doc-2", "doc-3"],
        "Original document order preserved"
    )

    check(
        result["total_character_count"]
        == sum(
            len(document["text"])
            for document in loaded
        ),
        "Combined character count correct"
    )

    check(
        result["total_estimated_tokens"]
        == sum(
            document["estimated_tokens"]
            for document in loaded
        ),
        "Combined token count correct"
    )

    # -----------------------------------------------------
    # 3. MISSING DOCUMENT
    # -----------------------------------------------------

    missing_document = make_document(
        "doc-4",
        missing_file
    )

    result = load_multi_documents(
        documents + [missing_document]
    )

    check(
        result["requested_count"] == 4,
        "Missing document included in requested count"
    )

    check(
        result["loaded_count"] == 3,
        "Available documents still loaded"
    )

    check(
        result["failed_count"] == 1,
        "Missing document failure recorded"
    )

    check(
        result["loading_percentage"] == 75.0,
        "Partial loading percentage correct"
    )

    check(
        not result["all_documents_loaded"],
        "Partial loading not marked complete"
    )

    check(
        not result["can_analyze"],
        "Partial collection cannot silently proceed"
    )

    check(
        result["failed_documents"][0]["document_id"]
        == "doc-4",
        "Failed document identity preserved"
    )

    check(
        result["failed_documents"][0]["error_type"]
        == "FileNotFoundError",
        "Missing file error type recorded"
    )

    check(
        len(result["warnings"]) == 1,
        "Partial loading warning generated"
    )

    # -----------------------------------------------------
    # 4. EMPTY DOCUMENT
    # -----------------------------------------------------

    result = load_multi_documents(
        documents + [
            make_document(
                "doc-5",
                empty_file
            )
        ]
    )

    check(
        result["failed_count"] == 1,
        "Empty document loading failure recorded"
    )

    check(
        result["failed_documents"][0]["error_type"]
        == "ValueError",
        "Empty document error type recorded"
    )

    check(
        not result["can_analyze"],
        "Empty document prevents complete analysis"
    )

    # -----------------------------------------------------
    # 5. UNAVAILABLE DOCUMENT STATUS
    # -----------------------------------------------------

    result = load_multi_documents(
        documents + [
            make_document(
                "doc-6",
                first_file,
                status="failed"
            )
        ]
    )

    check(
        result["failed_count"] == 1,
        "Failed-status document rejected"
    )

    check(
        not result["can_analyze"],
        "Unavailable document blocks analysis"
    )

    # -----------------------------------------------------
    # 6. INSUFFICIENT SUCCESSFUL DOCUMENTS
    # -----------------------------------------------------

    result = load_multi_documents([
        documents[0],
        missing_document
    ])

    check(
        result["loaded_count"] == 1,
        "Single successful document recorded"
    )

    check(
        result["loading_percentage"] == 50.0,
        "Half-complete loading percentage"
    )

    check(
        not result["can_analyze"],
        "Single successful document cannot be analyzed"
    )

    check(
        len(result["warnings"]) == 2,
        "Insufficient document warning generated"
    )

    # -----------------------------------------------------
    # 7. ALL DOCUMENTS FAIL
    # -----------------------------------------------------

    result = load_multi_documents([

        missing_document,

        make_document(
            "doc-7",
            empty_file
        ),
    ])

    check(
        result["loaded_count"] == 0,
        "Complete loading failure recorded"
    )

    check(
        result["failed_count"] == 2,
        "All failed documents recorded"
    )

    check(
        result["loading_percentage"] == 0.0,
        "Zero loading percentage"
    )

    check(
        result["total_estimated_tokens"] == 0,
        "No tokens reported for failed documents"
    )

    check(
        not result["can_analyze"],
        "Complete loading failure blocks analysis"
    )

    # -----------------------------------------------------
    # 8. INVALID INPUTS AND RESOURCE LIMITS
    # -----------------------------------------------------

    invalid_cases = [

        (
            [],
            {},
            "Empty document collection"
        ),

        (
            documents[:1],
            {},
            "Single document collection"
        ),

        (
            documents,
            {"max_documents": 1},
            "Invalid maximum document count"
        ),

        (
            documents,
            {"max_documents": 2},
            "Document count limit exceeded"
        ),

        (
            [documents[0], documents[0]],
            {},
            "Duplicate document IDs"
        ),

        (
            [documents[0], {"filename": "unknown.txt"}],
            {},
            "Missing document ID"
        ),
    ]

    for collection, kwargs, description in invalid_cases:

        try:

            load_multi_documents(
                collection,
                **kwargs
            )

        except ValueError:

            check(
                True,
                f"{description} rejected"
            )

        else:

            check(
                False,
                f"{description} accepted"
            )


print("\n" + "=" * 60)

print(
    "ALL MULTI-DOCUMENT LOADING TESTS PASSED:",
    passed
)

print("=" * 60)