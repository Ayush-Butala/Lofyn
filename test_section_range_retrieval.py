from backend.rag import (
    retrieve_section_range,
    retrieve_page_range,
    retrieve_page_chunks,
    retrieve_slide_chunks,
    retrieve_slide_range
)

from time import perf_counter


CONVERSATION_ID = 24

DOCUMENT_ID = "68de742e-6d6e-4870-b1ce-f256ddb3ce6e"


# Test 1: Retrieve pages 9-12.
start = perf_counter()

chunks = retrieve_page_range(
    start_page=9,
    end_page=12,
    conversation_id=CONVERSATION_ID
)

elapsed = perf_counter() - start

assert len(chunks) == 6

pages = sorted({
    chunk["page_number"]
    for chunk in chunks
})

assert pages == [9, 10, 11, 12]

assert [
    chunk["chunk_index"]
    for chunk in chunks
] == [11, 12, 13, 14, 15, 16]

print("PAGES 9-12")
print("=" * 50)

for chunk in chunks:
    print("FILE:", chunk["filename"])
    print("PAGE:", chunk["page_number"])
    print("CHUNK:", chunk["chunk_index"])
    print("PREVIEW:", chunk["text"][:150])
    print("-" * 50)

print(f"Retrieval time: {elapsed:.4f}s")
print("Test 1 - Page range: PASSED")


# Test 2: Retrieve pages 18-21.
chunks = retrieve_page_range(
    start_page=18,
    end_page=21,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 5

assert sorted({
    chunk["page_number"]
    for chunk in chunks
}) == [18, 19, 20, 21]

print("Test 2 - Final page range: PASSED")


# Test 3: Single-page range.
chunks = retrieve_page_range(
    start_page=9,
    end_page=9,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 2

print("Test 3 - Single-page range: PASSED")


# Test 4: Compare with existing page retrieval.
exact_chunks = retrieve_page_chunks(
    page_number=9,
    conversation_id=CONVERSATION_ID
)

assert [
    chunk["chunk_id"]
    for chunk in chunks
] == [
    chunk["chunk_id"]
    for chunk in exact_chunks
]

print("Test 4 - Exact page consistency: PASSED")


# Test 5: Complete PDF range.
chunks = retrieve_page_range(
    start_page=1,
    end_page=21,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 31

assert sorted({
    chunk["page_number"]
    for chunk in chunks
}) == list(range(1, 22))

print("Test 5 - Complete PDF range: PASSED")


# Test 6: Nonexistent range.
chunks = retrieve_page_range(
    start_page=100,
    end_page=110,
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 6 - Nonexistent range: PASSED")


# Test 7: Partially available range.
chunks = retrieve_page_range(
    start_page=20,
    end_page=25,
    conversation_id=CONVERSATION_ID
)

assert len(chunks) == 3

assert sorted({
    chunk["page_number"]
    for chunk in chunks
}) == [20, 21]

print("Test 7 - Partially available range: PASSED")


# Test 8: Document filtering.
chunks = retrieve_page_range(
    start_page=9,
    end_page=12,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[DOCUMENT_ID]
)

assert len(chunks) == 6

assert all(
    chunk["document_id"] == DOCUMENT_ID
    for chunk in chunks
)

print("Test 8 - Document filtering: PASSED")


# Test 9: Conversation isolation.
chunks = retrieve_page_range(
    start_page=9,
    end_page=12,
    conversation_id=23
)

assert chunks == []

print("Test 9 - Conversation isolation: PASSED")


# Test 10: Folder isolation.
chunks = retrieve_page_range(
    start_page=9,
    end_page=12,
    conversation_id=CONVERSATION_ID,
    folder_id="nonexistent-folder"
)

assert chunks == []

print("Test 10 - Folder isolation: PASSED")


# Test 11: Empty allowed documents.
chunks = retrieve_page_range(
    start_page=9,
    end_page=12,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
)

assert chunks == []

print("Test 11 - Empty allowed documents: PASSED")


# Test 12: Reversed range.
try:
    retrieve_page_range(
        start_page=12,
        end_page=9,
        conversation_id=CONVERSATION_ID
    )

except ValueError:
    print("Test 12 - Reversed range: PASSED")

else:
    raise AssertionError("Expected ValueError")


# Test 13: Invalid section number.
try:
    retrieve_page_range(
        start_page=0,
        end_page=5,
        conversation_id=CONVERSATION_ID
    )

except ValueError:
    print("Test 13 - Invalid section number: PASSED")

else:
    raise AssertionError("Expected ValueError")


# Test 14: Unsupported section type.
try:
    retrieve_section_range(
        section_type="invalid",
        start_number=1,
        end_number=5,
        conversation_id=CONVERSATION_ID
    )

except ValueError:
    print("Test 14 - Unsupported section type: PASSED")

else:
    raise AssertionError("Expected ValueError")


# Test 15: Slide lookup in PDF-only conversation.
chunks = retrieve_slide_chunks(
    slide_number=5,
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 15 - Slide type isolation: PASSED")


# Test 16: Slide range in PDF-only conversation.
chunks = retrieve_slide_range(
    start_slide=1,
    end_slide=5,
    conversation_id=CONVERSATION_ID
)

assert chunks == []

print("Test 16 - Slide range isolation: PASSED")


print("\nAll section range retrieval tests passed.")