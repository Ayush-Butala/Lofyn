from backend.rag import is_searchable_chunk

test_cases = [
    ("", False),

    ("   ", False),

    ("# -----------------------", False),

    (
        "[Module code | Lines 66-68]\n"
        "# -----------------------",
        False
    ),

    (
        "[Module code | Lines 165-169]\n"
        "# -----------------------\n"
        "# UNIVERSAL DOCUMENT EXTRACTION",
        False
    ),

    (
        "def add(a, b):\n"
        "    return a + b",
        True
    ),

    (
        "# Extract text from PDF documents",
        True
    ),

    (
        "[Page 19]\n"
        "PageRank is a ranking algorithm.",
        True
    ),

    ("x = 1", True),

    ("E = mc²", True),
]

for text, expected in test_cases:
    result = is_searchable_chunk(text)

    print("INPUT:", repr(text))
    print("EXPECTED:", expected)
    print("RESULT:", result)

    assert result == expected

    print("PASSED")
    print("-" * 50)

print("All chunk filtering tests passed.")