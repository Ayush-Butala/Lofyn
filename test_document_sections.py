from backend.database import get_documents

from backend.full_document import (
    resolve_full_document,
    load_full_document,
    prepare_document_sections,
)


passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


# ----------------------------------------
# REAL PDF TESTS
# ----------------------------------------

selection = resolve_full_document(
    "Summarize this PDF",
    get_documents(24)
)

pdf = load_full_document(
    selection["document"]
)

sections = prepare_document_sections(pdf)

print("\nPDF SECTIONS")
print("=" * 60)

for section in sections:

    print(
        f"{section['section_label']} | "
        f"Characters: {section['character_count']} | "
        f"Tokens: {section['estimated_tokens']}"
    )

check(
    "PDF contains 21 sections",
    len(sections) == 21
)

check(
    "First page preserved",
    sections[0]["section_label"] == "Page 1"
)

check(
    "Last page preserved",
    sections[-1]["section_label"] == "Page 21"
)

check(
    "All page labels preserved in order",
    [s["section_label"] for s in sections]
    == [f"Page {i}" for i in range(1, 22)]
)

check(
    "PDF content preserved",
    "".join(s["text"] for s in sections).strip()
    == pdf["text"].strip()
)

check(
    "Sequential section indices",
    [s["section_index"] for s in sections]
    == list(range(1, 22))
)


# ----------------------------------------
# REAL PYTHON FILE
# ----------------------------------------

selection = resolve_full_document(
    "Summarize document_processor.py",
    get_documents(23)
)

python_document = load_full_document(
    selection["document"]
)

python_sections = prepare_document_sections(
    python_document
)

check(
    "Python document has one section",
    len(python_sections) == 1
)

check(
    "Python source preserved exactly",
    python_sections[0]["text"]
    == python_document["text"]
)


# ----------------------------------------
# SYNTHETIC DOCUMENT TESTS
# ----------------------------------------

presentation = {
    "file_type": "pptx",
    "text": (
        "[Slide 1]\nIntroduction\n"
        "[Slide 2]\nArchitecture\n"
        "[Slide 3]\nConclusion"
    ),
}

slides = prepare_document_sections(
    presentation
)

check(
    "Presentation section count",
    len(slides) == 3
)

check(
    "Slide labels preserved",
    slides[1]["section_label"] == "Slide 2"
)


notebook = {
    "file_type": "ipynb",
    "text": (
        "[Cell 1 - markdown]\nIntroduction\n"
        "[Cell 2 - code]\nprint('Hello')"
    ),
}

cells = prepare_document_sections(
    notebook
)

check(
    "Notebook cell count",
    len(cells) == 2
)

check(
    "Notebook cell type preserved",
    cells[1]["section_label"] == "Cell 2 - code"
)


spreadsheet = {
    "file_type": "xlsx",
    "text": (
        "[Sheet: Sales]\nRow 1: Revenue\n"
        "[Sheet: Expenses]\nRow 1: Cost"
    ),
}

sheets = prepare_document_sections(
    spreadsheet
)

check(
    "Spreadsheet section count",
    len(sheets) == 2
)

check(
    "Worksheet names preserved",
    sheets[1]["section_label"] == "Sheet: Expenses"
)


# ----------------------------------------
# EDGE CASES
# ----------------------------------------

check(
    "Empty document",
    prepare_document_sections({
        "file_type": "txt",
        "text": "   ",
    }) == []
)

fallback = prepare_document_sections({
    "file_type": "pdf",
    "text": "PDF content without page markers",
})

check(
    "Missing structural markers fallback",
    len(fallback) == 1
)

prefix = prepare_document_sections({
    "file_type": "pdf",
    "text": "Introduction\n[Page 1]\nContent",
})

check(
    "Introduction before first marker preserved",
    len(prefix) == 2
    and prefix[0]["text"] == "Introduction\n"
)

plain_text = prepare_document_sections({
    "file_type": "txt",
    "text": "[Page 1]\nThis is ordinary text.",
})

check(
    "Plain text not incorrectly split",
    len(plain_text) == 1
    and plain_text[0]["section_label"]
    == "Complete document"
)

print("\n" + "=" * 60)
print(f"ALL DOCUMENT SECTION TESTS PASSED: {passed}/18")
print("=" * 60)