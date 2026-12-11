from backend.source_validator import (
    validate_section_references
)


chunks = [
    {
        "document_id": "pdf-1",
        "page_number": 20
    },
    {
        "document_id": "pdf-1",
        "page_number": 21
    }
]


tests = [
    (
        "Valid page headings",
        "### Page 20\nContent\n### Page 21\nContent",
        chunks,
        []
    ),
    (
        "Invalid page heading",
        "### Page 22\nContent",
        chunks,
        ["Page 22"]
    ),
    (
        "Multiple invalid headings",
        "**Page 22:**\nContent\n**Page 26:**\nContent",
        chunks,
        ["Page 22", "Page 26"]
    ),
    (
        "Valid and invalid headings",
        "### Page 20\nContent\n### Page 23\nContent",
        chunks,
        ["Page 23"]
    ),
    (
        "Repeated invalid headings",
        "### Page 22\nContent\n### Page 22\nContent",
        chunks,
        ["Page 22"]
    ),
    (
        "Case insensitive heading",
        "### PAGE 25\nContent",
        chunks,
        ["Page 25"]
    ),
    (
        "PageRank example",
        "Page B has a PageRank of 0.6",
        chunks,
        []
    ),
    (
        "Missing page explanation",
        "The requested page 22 is unavailable.",
        chunks,
        []
    ),
    (
        "Empty answer",
        "",
        chunks,
        []
    ),
    (
        "Empty retrieved context",
        "### Page 99",
        [],
        []
    ),
    (
        "Valid slide",
        "### Slide 3",
        [{"slide_number": 3}],
        []
    ),
    (
        "Invalid slide",
        "### Slide 4",
        [{"slide_number": 3}],
        ["Slide 4"]
    ),
    (
        "Valid notebook cell",
        "### Cell 2",
        [{"cell_number": 2}],
        []
    ),
    (
        "Invalid notebook cell",
        "### Cell 5",
        [{"cell_number": 2}],
        ["Cell 5"]
    ),
    (
        "Normal source code",
        "def add(a, b):\n    return a + b",
        [{"filename": "utils.py"}],
        []
    )
]


passed = 0
failed = 0


for name, answer, context, expected in tests:

    actual = validate_section_references(
        answer,
        context
    )

    if actual == expected:

        passed += 1
        print(f"[PASS] {name}")

    else:

        failed += 1
        print(f"[FAIL] {name}")
        print("Expected:", expected)
        print("Actual:", actual)


print("\n========================================")
print("SOURCE VALIDATOR TEST RESULTS")
print("========================================")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {passed + failed}")
print("========================================")


if failed:
    raise SystemExit(1)