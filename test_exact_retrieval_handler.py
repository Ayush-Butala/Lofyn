from backend.exact_retrieval import resolve_exact_retrieval
from backend.database import get_documents


def resolve(question, conversation_id, folder_id=None):

    result = resolve_exact_retrieval(
        question=question,
        conversation_id=conversation_id,
        documents=get_documents(conversation_id),
        folder_id=folder_id
    )

    print("QUESTION:", question)
    print("HANDLED:", result["handled"])
    print("CHUNKS:", len(result["chunks"]))
    print("MESSAGE:", result["message"])
    print("WARNINGS:", result["warnings"])

    for chunk in result["chunks"]:

        print(
            "SOURCE:",
            chunk.get("relative_path")
            or chunk["filename"],
            "| CHUNK:",
            chunk["chunk_index"]
        )

    print("-" * 60)

    return result


# Test 1: Exact page.
result = resolve("Explain page 9", 24)

assert result["handled"]
assert len(result["chunks"]) == 2
assert result["message"] is None

print("Test 1: PASSED")


# Test 2: Exact page range.
result = resolve("Explain pages 9-12", 24)

assert result["handled"]
assert len(result["chunks"]) == 6

print("Test 2: PASSED")


# Test 3: Combined filename and page range.
result = resolve(
    "Explain pages 9-12 of IR UNIT 6.pdf",
    24
)

assert result["handled"]
assert len(result["chunks"]) == 6
assert not result["warnings"]

print("Test 3: PASSED")


# Test 4: Exact filename.
result = resolve("Explain utils.py", 25)

assert result["handled"]
assert len(result["chunks"]) == 1
assert result["chunks"][0]["filename"] == "utils.py"

print("Test 4: PASSED")


# Test 5: Exact relative path.
result = resolve("Explain src/utils.py", 25)

assert result["handled"]
assert len(result["chunks"]) == 1

print("Test 5: PASSED")


# Test 6: Multiple files.
result = resolve(
    "Compare main.py and src/utils.py",
    25
)

assert result["handled"]
assert len(result["chunks"]) == 2

assert {
    chunk["filename"]
    for chunk in result["chunks"]
} == {"main.py", "utils.py"}

print("Test 6: PASSED")


# Test 7: Nonexistent page.
result = resolve("Explain page 999", 24)

assert result["handled"]
assert result["chunks"] == []
assert result["message"] is not None

print("Test 7: PASSED")


# Test 8: Partially available range.
result = resolve("Explain pages 20-25", 24)

assert result["handled"]
assert len(result["chunks"]) == 3
assert result["warnings"]

print("Test 8: PASSED")


# Test 9: General question.
result = resolve("What is machine learning?", 24)

assert not result["handled"]
assert result["chunks"] == []

print("Test 9: PASSED")


# Test 10: Invalid range.
result = resolve("Explain pages 12-9", 24)

assert result["handled"]
assert result["message"] is not None
assert result["chunks"] == []

print("Test 10: PASSED")


# Test 11: Unsupported document type in conversation.
result = resolve("Explain slide 5", 24)

assert result["handled"]
assert result["message"] is not None

print("Test 11: PASSED")


# Test 12: Overlapping page references.
result = resolve(
    "Explain pages 9-12 and page 9",
    24
)

assert result["handled"]
assert len(result["chunks"]) == 6

print("Test 12: PASSED")


# Test 13: Folder filtering.
result = resolve(
    "Explain utils.py",
    25,
    folder_id="e005112e-9c84-4be3-b145-6c1cea7c2ea0"
)

assert result["handled"]
assert len(result["chunks"]) == 1

print("Test 13: PASSED")


# Test 14: Ambiguous filename.
documents = [
    {
        "id": "test-doc-1",
        "filename": "utils.py",
        "relative_path": "Project_A/utils.py",
        "status": "ready"
    },
    {
        "id": "test-doc-2",
        "filename": "utils.py",
        "relative_path": "Project_B/utils.py",
        "status": "ready"
    }
]

result = resolve_exact_retrieval(
    question="Explain utils.py",
    conversation_id=25,
    documents=documents
)

assert result["handled"]
assert result["chunks"] == []
assert result["message"] is not None
assert "Project_A/utils.py" in result["message"]
assert "Project_B/utils.py" in result["message"]

print("Test 14: PASSED")


print("\nAll exact retrieval handler tests passed.")
