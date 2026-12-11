from backend.reference_detector import (
    detect_section_references,
    detect_file_references
)


def section(section_type, start, end=None):

    return {
        "section_type": section_type,
        "start_number": start,
        "end_number": start if end is None else end
    }


section_tests = [
    (
        "Explain page 9",
        [section("page", 9)]
    ),
    (
        "Summarize pages 5-10",
        [section("page", 5, 10)]
    ),
    (
        "Explain pages 5 to 10",
        [section("page", 5, 10)]
    ),
    (
        "Explain pages 5–10",
        [section("page", 5, 10)]
    ),
    (
        "Explain pages 5—10",
        [section("page", 5, 10)]
    ),
    (
        "Explain pages 1 through 5",
        [section("page", 1, 5)]
    ),
    (
        "Explain PAGE 15",
        [section("page", 15)]
    ),
    (
        "Explain slide 5",
        [section("slide", 5)]
    ),
    (
        "Compare slides 2 to 4",
        [section("slide", 2, 4)]
    ),
    (
        "Explain cell 3",
        [section("cell", 3)]
    ),
    (
        "Explain cells 2-5",
        [section("cell", 2, 5)]
    ),
    (
        "Compare page 9 and page 15",
        [
            section("page", 9),
            section("page", 15)
        ]
    ),
    (
        "Explain page 9 and summarize page 9",
        [section("page", 9)]
    ),
    (
        "What is machine learning?",
        []
    ),
    (
        "Explain web pages",
        []
    ),
    (
        "",
        []
    )
]


print("SECTION REFERENCE TESTS")
print("=" * 50)

for index, (question, expected) in enumerate(
    section_tests,
    start=1
):

    result = detect_section_references(question)

    assert result == expected, (
        f"Expected {expected}, got {result}"
    )

    print("TEST:", index)
    print("QUESTION:", question)
    print("RESULT:", result)
    print("PASSED")
    print("-" * 50)


documents = [
    {
        "id": "doc1",
        "filename": "main.py",
        "relative_path": "Test_Project/main.py"
    },
    {
        "id": "doc2",
        "filename": "utils.py",
        "relative_path": "Test_Project/src/utils.py"
    },
    {
        "id": "doc3",
        "filename": "README.md",
        "relative_path": "Test_Project/README.md"
    },
    {
        "id": "doc4",
        "filename": "IR UNIT 6.pdf",
        "relative_path": None
    },
    {
        "id": "doc5",
        "filename": "utils.py",
        "relative_path": "Other_Project/lib/utils.py"
    }
]


file_tests = [
    ("Explain main.py", {"doc1"}),

    ("Explain utils.py", {"doc2", "doc5"}),

    ("Explain src/utils.py", {"doc2"}),

    (r"Explain src\utils.py", {"doc2"}),

    ("Explain lib/utils.py", {"doc5"}),

    ("Explain Test_Project/src/utils.py", {"doc2"}),

    ("Summarize IR UNIT 6.pdf", {"doc4"}),

    ("Explain README.md.", {"doc3"}),

    ("Compare main.py and src/utils.py", {"doc1", "doc2"}),

    ("Explain `main.py`", {"doc1"}),

    ("Explain random/utils.py", set()),

    ("Explain database.py", set()),

    ("Explain old_main.py", set()),

    ("Explain main.py.bak", set()),

    ("What is Python?", set()),

    ("", set())
]


print("\nFILE REFERENCE TESTS")
print("=" * 50)

for index, (question, expected) in enumerate(
    file_tests,
    start=1
):

    result = detect_file_references(
        question,
        documents
    )

    document_ids = {
        item["document_id"]
        for item in result
    }

    assert document_ids == expected, (
        f"Expected {expected}, got {document_ids}"
    )

    print("TEST:", index)
    print("QUESTION:", question)
    print("DOCUMENT IDS:", document_ids)
    print("PASSED")
    print("-" * 50)


# Combined file and page reference.

question = "Explain pages 9-12 of IR UNIT 6.pdf"

sections = detect_section_references(question)

files = detect_file_references(
    question,
    documents
)

assert sections == [section("page", 9, 12)]

assert len(files) == 1
assert files[0]["document_id"] == "doc4"

print("\nCombined file and page reference: PASSED")

print("\nAll 33 reference detection tests passed.")