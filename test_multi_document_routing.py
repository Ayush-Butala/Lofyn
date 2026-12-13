from backend.query_router import (
    QueryType,
    route_query,
)


DOCUMENTS = [
    {
        "id": "doc1",
        "filename": "main.py",
        "relative_path": "Test_Project/main.py",
        "file_type": "py",
        "folder_id": "folder1",
        "status": "ready",
    },
    {
        "id": "doc2",
        "filename": "utils.py",
        "relative_path": "Test_Project/src/utils.py",
        "file_type": "py",
        "folder_id": "folder1",
        "status": "ready",
    },
    {
        "id": "doc3",
        "filename": "README.md",
        "relative_path": "Test_Project/README.md",
        "file_type": "md",
        "folder_id": "folder1",
        "status": "ready",
    },
]


TEST_CASES = [
    (
        "Compare main.py and utils.py",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Summarize all uploaded files",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain how the files work together",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain the architecture of this project",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Analyze the entire project",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain the dependencies between files",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain the data flow in this project",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Find repeated questions across all PYQs",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Find common topics across all documents",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Create consolidated notes from all PDFs",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Compare accuracy across these reports",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Summarize the entire folder",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain the relationships between main.py and utils.py",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Compare these 3 files",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Summarize this project",
        QueryType.MULTI_DOCUMENT,
    ),
    (
        "Explain main.py",
        QueryType.EXACT_RETRIEVAL,
    ),
    (
        "Summarize main.py",
        QueryType.FULL_DOCUMENT,
    ),
    (
        "Show project structure",
        QueryType.PROJECT_STRUCTURE,
    ),
    (
        "Show me page 9",
        QueryType.EXACT_RETRIEVAL,
    ),
    (
        "What is 5 + 7?",
        QueryType.GENERAL_CHAT,
    ),
    (
        "Hello",
        QueryType.GENERAL_CHAT,
    ),
    (
        "Explain machine learning",
        QueryType.HYBRID_RETRIEVAL,
    ),
]


passed = 0
failed = 0

print("\n========== MULTI-DOCUMENT ROUTING ==========\n")


for question, expected in TEST_CASES:

    actual = route_query(
        message=question,
        documents=DOCUMENTS,
        has_folder=True,
    )

    if actual == expected:

        passed += 1

        print(
            f"PASS: {question!r} -> {actual.value}"
        )

    else:

        failed += 1

        print(
            f"FAIL: {question!r}\n"
            f"  Expected: {expected.value}\n"
            f"  Actual:   {actual.value}"
        )


# --------------------------------------------------
# INSUFFICIENT DOCUMENT COUNT
# --------------------------------------------------

for documents in ([], DOCUMENTS[:1]):

    actual = route_query(
        message="Compare all documents",
        documents=documents,
    )

    if actual == QueryType.CLARIFICATION:

        passed += 1

        print(
            f"PASS: Insufficient documents ({len(documents)})"
        )

    else:

        failed += 1

        print(
            f"FAIL: Insufficient documents ({len(documents)})\n"
            f"  Expected: clarification\n"
            f"  Actual:   {actual.value}"
        )


# --------------------------------------------------
# FINAL RESULTS
# --------------------------------------------------

print("\n========== RESULTS ==========")

print("PASSED:", passed)
print("FAILED:", failed)
print("TOTAL:", passed + failed)

assert failed == 0, "Multi-document routing tests failed."

print("\nALL MULTI-DOCUMENT ROUTING TESTS PASSED")