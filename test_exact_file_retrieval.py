from backend.rag import retrieve_file_chunks
from time import perf_counter


CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"

UTILS_DOCUMENT_ID = "a87023a2-5264-4486-ae88-40ec2f00797a"


# Test 1: Exact filename.
start = perf_counter()

chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID
)

elapsed = perf_counter() - start

assert len(chunks) == 1
assert chunks[0]["filename"] == "utils.py"

print("FILE:", chunks[0]["filename"])
print("PATH:", chunks[0]["relative_path"])
print("TEXT:", chunks[0]["text"])
print(f"Retrieval time: {elapsed:.4f}s")

print("Test 1 - Exact filename: PASSED")


# Test 2: Complete relative path.
chunks = retrieve_file_chunks(
    filename="Test_Project/src/utils.py",
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 1
assert chunks[0]["document_id"] == UTILS_DOCUMENT_ID

print("Test 2 - Complete path: PASSED")


# Test 3: Partial relative path.
chunks = retrieve_file_chunks(
    filename="src/utils.py",
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 1
assert chunks[0]["document_id"] == UTILS_DOCUMENT_ID

print("Test 3 - Partial path: PASSED")


# Test 4: Windows-style path.
chunks = retrieve_file_chunks(
    filename=r"src\utils.py",
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 1
assert chunks[0]["document_id"] == UTILS_DOCUMENT_ID

print("Test 4 - Windows path: PASSED")


# Test 5: Incorrect path.
chunks = retrieve_file_chunks(
    filename="random/utils.py",
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 5 - Incorrect path: PASSED")


# Test 6: Nonexistent file.
chunks = retrieve_file_chunks(
    filename="database.py",
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 6 - Nonexistent file: PASSED")


# Test 7: Multi-chunk Python file.
chunks = retrieve_file_chunks(
    filename="document_processor.py",
    conversation_id=23
)

assert len(chunks) == 14

assert [
    chunk["chunk_index"] for chunk in chunks
] == list(range(14))

print("Test 7 - Multi-chunk Python file: PASSED")


# Test 8: Complete indexed PDF.
chunks = retrieve_file_chunks(
    filename="IR UNIT 6.pdf",
    conversation_id=24
)

assert len(chunks) == 31

assert [
    chunk["chunk_index"] for chunk in chunks
] == list(range(31))

print("Test 8 - Complete indexed PDF: PASSED")


# Test 9: Conversation isolation.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=23
)

assert chunks == []

print("Test 9 - Conversation isolation: PASSED")


# Test 10: Valid folder filtering.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID
)

assert len(chunks) == 1

print("Test 10 - Valid folder filtering: PASSED")


# Test 11: Invalid folder filtering.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID,
    folder_id="nonexistent-folder"
)

assert chunks == []

print("Test 11 - Invalid folder filtering: PASSED")


# Test 12: Allowed document filtering.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[UTILS_DOCUMENT_ID]
)

assert len(chunks) == 1

print("Test 12 - Document filtering: PASSED")


# Test 13: Invalid document filtering.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=["nonexistent-document"]
)

assert chunks == []

print("Test 13 - Invalid document filtering: PASSED")


# Test 14: Empty allowed documents.
chunks = retrieve_file_chunks(
    filename="utils.py",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
)

assert chunks == []

print("Test 14 - Empty allowed documents: PASSED")


# Test 15: Empty filename.
chunks = retrieve_file_chunks(
    filename="",
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 15 - Empty filename: PASSED")


print("\nAll exact file retrieval tests passed.")