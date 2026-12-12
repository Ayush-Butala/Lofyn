from backend.database import get_documents

from backend.full_document import (
    resolve_full_document,
    load_full_document,
)


def test_document(
    conversation_id,
    question
):
    print("\n" + "=" * 60)
    print("CONVERSATION:", conversation_id)
    print("QUESTION:", question)
    print("=" * 60)

    documents = get_documents(
        conversation_id
    )

    selection = resolve_full_document(
        question,
        documents
    )

    assert selection["document"] is not None, (
        selection["message"]
    )

    result = load_full_document(
        selection["document"]
    )

    print("FILENAME:", result["filename"])
    print("FILE TYPE:", result["file_type"])
    print("CHARACTERS:", result["character_count"])
    print("ESTIMATED TOKENS:", result["estimated_tokens"])

    print("\nFIRST 500 CHARACTERS:")
    print(result["text"][:500])

    print("\nLAST 500 CHARACTERS:")
    print(result["text"][-500:])

    assert result["character_count"] > 0
    assert result["estimated_tokens"] > 0

    print("\nTEST PASSED")

    return result


# Test 1: Complete PDF

pdf = test_document(
    24,
    "Summarize this PDF"
)

assert "[Page 1]" in pdf["text"]
assert "[Page 21]" in pdf["text"]

print("PDF FIRST AND LAST PAGE CHECK: PASSED")


# Test 2: Complete Python file

test_document(
    23,
    "Summarize document_processor.py"
)


# Test 3: Python file inside a folder

test_document(
    25,
    "Summarize src/utils.py"
)


# Test 4: Markdown document

test_document(
    25,
    "Summarize README.md"
)


# Test 5: Missing original file

try:

    load_full_document({
        "id": "missing-test",
        "filename": "missing.pdf",
        "file_type": "pdf",
        "status": "ready",
        "stored_path": "nonexistent_test_file.pdf",
    })

except FileNotFoundError:

    print("\nMISSING FILE TEST: PASSED")

else:

    raise AssertionError(
        "Missing file was not detected."
    )


# Test 6: Document not ready

try:

    load_full_document({
        "id": "failed-test",
        "filename": "failed.pdf",
        "status": "failed",
    })

except ValueError:

    print("DOCUMENT STATUS TEST: PASSED")

else:

    raise AssertionError(
        "Invalid document status was not detected."
    )


print("\n" + "=" * 60)
print("ALL FULL-DOCUMENT LOADING TESTS PASSED")
print("=" * 60)