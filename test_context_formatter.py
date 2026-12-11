from backend.context_formatter import (
    format_document_context,
    format_source_availability,
)

from backend.database import get_documents
from backend.exact_retrieval import resolve_exact_retrieval


passed = 0
failed = 0


def check(name, condition):
    global passed, failed

    if condition:
        passed += 1
        print(f"[PASS] {name}")
    else:
        failed += 1
        print(f"[FAIL] {name}")


# --------------------------------------------------
# TEST 1: EMPTY CONTEXT
# --------------------------------------------------

check(
    "Empty document context",
    format_document_context([]) == ""
)

check(
    "Empty source availability",
    format_source_availability([])
    == "No retrieved sources are available."
)


# --------------------------------------------------
# TEST 2: REAL PDF RETRIEVAL
# --------------------------------------------------

documents = get_documents(24)

result = resolve_exact_retrieval(
    question="Explain pages 20-25",
    conversation_id=24,
    documents=documents
)

chunks = result["chunks"]

context = format_document_context(chunks)
availability = format_source_availability(chunks)

check("Three retrieved chunks", len(chunks) == 3)

check(
    "Two grouped source sections",
    context.count("--- BEGIN SOURCE ---") == 2
)

check(
    "Page 20 available",
    "Page 20" in availability
)

check(
    "Page 21 available",
    "Page 21" in availability
)

check(
    "Page 22 not available",
    "Page 22" not in availability
)

check(
    "Page 25 not available",
    "Page 25" not in availability
)

check(
    "Correct PDF filename",
    "IR UNIT 6.pdf" in availability
)

print("\n========== AVAILABLE SOURCES ==========")
print(availability)

print("\n========== FORMATTED PDF CONTEXT ==========")
print(context)


# --------------------------------------------------
# TEST 3: MULTIPLE PDF PAGES
# --------------------------------------------------

result = resolve_exact_retrieval(
    question="Explain pages 9-12",
    conversation_id=24,
    documents=documents
)

chunks = result["chunks"]

context = format_document_context(chunks)
availability = format_source_availability(chunks)

check(
    "Six retrieved chunks",
    len(chunks) == 6
)

check(
    "Four grouped page sections",
    context.count("--- BEGIN SOURCE ---") == 4
)

check(
    "All four pages available",
    all(
        f"Page {page}" in availability
        for page in range(9, 13)
    )
)

print("\n========== PAGES 9-12 ==========")
print(availability)
print(context)


# --------------------------------------------------
# TEST 4: MULTIPLE FILES
# --------------------------------------------------

folder_id = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"

result = resolve_exact_retrieval(
    question="Compare main.py and src/utils.py",
    conversation_id=25,
    documents=get_documents(25),
    folder_id=folder_id
)

chunks = result["chunks"]

context = format_document_context(chunks)
availability = format_source_availability(chunks)

check(
    "Two retrieved files",
    len(chunks) == 2
)

check(
    "Two grouped file sections",
    context.count("--- BEGIN SOURCE ---") == 2
)

check(
    "Main file path preserved",
    "Test_Project/main.py" in availability
)

check(
    "Utils file path preserved",
    "Test_Project/src/utils.py" in availability
)

print("\n========== FOLDER CONTEXT ==========")
print(availability)
print(context)


# --------------------------------------------------
# TEST 5: OTHER DOCUMENT FORMATS
# --------------------------------------------------

synthetic_chunks = [
    {
        "document_id": "pptx-test",
        "filename": "presentation.pptx",
        "chunk_index": 0,
        "slide_number": 3,
        "text": "[Slide 3]\nMachine Learning"
    },
    {
        "document_id": "notebook-test",
        "filename": "analysis.ipynb",
        "chunk_index": 0,
        "cell_number": 2,
        "text": "[Cell 2 - code]\nimport pandas as pd"
    },
    {
        "document_id": "excel-test",
        "filename": "sales.xlsx",
        "chunk_index": 0,
        "sheet_name": "Revenue",
        "text": "[Sheet: Revenue]\nRow 1: Sales"
    }
]

context = format_document_context(synthetic_chunks)
availability = format_source_availability(synthetic_chunks)

check(
    "PPTX slide formatting",
    "Section: Slide 3" in context
)

check(
    "Notebook cell formatting",
    "Section: Cell 2" in context
)

check(
    "Excel sheet formatting",
    "Section: Sheet: Revenue" in context
)

check(
    "Slide availability",
    "presentation.pptx: Slide 3" in availability
)

check(
    "Notebook availability",
    "analysis.ipynb: Cell 2" in availability
)

check(
    "Three separate source sections",
    context.count("--- BEGIN SOURCE ---") == 3
)


# --------------------------------------------------
# FINAL RESULTS
# --------------------------------------------------

print("\n========================================")
print("CONTEXT FORMATTER TEST RESULTS")
print("========================================")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
print(f"Total:  {passed + failed}")
print("========================================")

if failed:
    raise SystemExit(1)