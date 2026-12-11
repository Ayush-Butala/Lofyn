from backend.rag import retrieve_page_chunks
from time import perf_counter


CONVERSATION_ID = 24

DOCUMENT_ID = "68de742e-6d6e-4870-b1ce-f256ddb3ce6e"


# Test 1: Retrieve page 9.
start = perf_counter()

chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID
)

elapsed = perf_counter() - start

assert len(chunks) == 2

assert all(
    chunk["page_number"] == 9
    for chunk in chunks
)

assert [chunk["chunk_index"] for chunk in chunks] == [11, 12]

print("PAGE 9")
print("=" * 50)

for chunk in chunks:
    print("FILE:", chunk["filename"])
    print("PAGE:", chunk["page_number"])
    print("CHUNK INDEX:", chunk["chunk_index"])
    print("TEXT:", chunk["text"])
    print("-" * 50)

print(f"Retrieval time: {elapsed:.4f}s")
print("Test 1 - Exact page retrieval: PASSED")


# Test 2: Retrieve the first page.
chunks = retrieve_page_chunks(
    page_number=1,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 2
assert all(chunk["page_number"] == 1 for chunk in chunks)

print("Test 2 - First page: PASSED")


# Test 3: Retrieve the last page.
chunks = retrieve_page_chunks(
    page_number=21,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 1
assert chunks[0]["page_number"] == 21

print("Test 3 - Last page: PASSED")


# Test 4: Nonexistent page.
chunks = retrieve_page_chunks(
    page_number=999,
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 4 - Nonexistent page: PASSED")


# Test 5: Conversation isolation.
chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=23
)

assert chunks == []

print("Test 5 - Conversation isolation: PASSED")


# Test 6: Allowed document filtering.
chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[DOCUMENT_ID]
)

assert len(chunks) == 2

assert all(
    chunk["document_id"] == DOCUMENT_ID
    for chunk in chunks
)

print("Test 6 - Document filtering: PASSED")


# Test 7: Invalid document.
chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=["nonexistent-document"]
)

assert chunks == []

print("Test 7 - Invalid document: PASSED")


# Test 8: Empty allowed document list.
chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
)

assert chunks == []

print("Test 8 - Empty allowed documents: PASSED")


# Test 9: Folder isolation.
chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID,
    folder_id="nonexistent-folder"
)

assert chunks == []

print("Test 9 - Folder isolation: PASSED")


# Test 10: Invalid page number.
try:
    retrieve_page_chunks(
        page_number=0,
        conversation_id=CONVERSATION_ID
    )

except ValueError:
    print("Test 10 - Invalid page number: PASSED")

else:
    raise AssertionError("Expected ValueError")


print("\nAll exact page retrieval tests passed.")