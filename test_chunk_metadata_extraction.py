from backend.chunk_metadata import extract_chunk_metadata


test_cases = [
    (
        "[Page 9]\nEvaluation of web search",
        {
            "section_type": "page",
            "page_number": 9
        }
    ),
    (
        "[Page 21]\nBeautiful Soup",
        {
            "section_type": "page",
            "page_number": 21
        }
    ),
    (
        "[Slide 5]\nMachine Learning",
        {
            "section_type": "slide",
            "slide_number": 5
        }
    ),
    (
        "[Sheet: Sales Data]\nRow 1: Revenue",
        {
            "section_type": "sheet",
            "sheet_name": "Sales Data"
        }
    ),
    (
        "[Cell 3 - code]\nprint('Hello')",
        {
            "section_type": "cell",
            "cell_number": 3,
            "cell_type": "code"
        }
    ),
    (
        "[Function: extract_pdf_text | Lines 40-52]\n"
        "def extract_pdf_text(file_path):",
        {
            "section_type": "function",
            "symbol_name": "extract_pdf_text",
            "start_line": 40,
            "end_line": 52
        }
    ),
    (
        "[Class: DocumentProcessor | Lines 10-50]",
        {
            "section_type": "class",
            "symbol_name": "DocumentProcessor",
            "start_line": 10,
            "end_line": 50
        }
    ),
    (
        "[Module code | Lines 1-39]\nimport re",
        {
            "section_type": "module",
            "start_line": 1,
            "end_line": 39
        }
    ),
    (
        "# Test Project\nA simple Python calculator.",
        {}
    ),
    (
        "",
        {}
    ),
    (
        "This document discusses Page 9.",
        {}
    ),
    (
        "[Page invalid]",
        {}
    )
]


for index, (text, expected) in enumerate(
    test_cases,
    start=1
):
    result = extract_chunk_metadata(text)

    print("TEST:", index)
    print("INPUT:", repr(text))
    print("EXPECTED:", expected)
    print("RESULT:", result)

    assert result == expected

    print("PASSED")
    print("-" * 50)


print("All metadata extraction tests passed.")