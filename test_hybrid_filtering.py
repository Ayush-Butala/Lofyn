from backend.rag import (
    get_searchable_chunks,
    retrieve_relevant_chunks,
    retrieve_hybrid_chunks
)


CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"

UTILS_DOCUMENT_ID = "a87023a2-5264-4486-ae88-40ec2f00797a"


# Test 1: Retrieve only an allowed document.

chunks = get_searchable_chunks(
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
    allowed_document_ids=[UTILS_DOCUMENT_ID]
)

assert chunks

assert all(
    chunk["document_id"] == UTILS_DOCUMENT_ID
    for chunk in chunks
)

print("Test 1 - Document filtering: PASSED")


# Test 2: Semantic retrieval filtering.

semantic_results = retrieve_relevant_chunks(
    question="add function",
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
    allowed_document_ids=[UTILS_DOCUMENT_ID],
    n_results=1
)

assert semantic_results

assert all(
    chunk["document_id"] == UTILS_DOCUMENT_ID
    for chunk in semantic_results
)

print("Test 2 - Semantic filtering: PASSED")


# Test 3: Hybrid retrieval filtering.

hybrid_results = retrieve_hybrid_chunks(
    question="add function",
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
    allowed_document_ids=[UTILS_DOCUMENT_ID],
    n_results=3
)

assert hybrid_results

assert all(
    chunk["document_id"] == UTILS_DOCUMENT_ID
    for chunk in hybrid_results
)

print("Test 3 - Hybrid filtering: PASSED")


# Test 4: Empty allowed documents.

assert get_searchable_chunks(
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
) == []

assert retrieve_relevant_chunks(
    question="Python",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
) == []

assert retrieve_hybrid_chunks(
    question="Python",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[]
) == []

print("Test 4 - Empty allowed documents: PASSED")


# Test 5: Nonexistent document.

assert retrieve_hybrid_chunks(
    question="Python",
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=["nonexistent-document"]
) == []

print("Test 5 - Invalid document: PASSED")


# Test 6: Conversation isolation.

assert retrieve_hybrid_chunks(
    question="add function",
    conversation_id=-999,
    allowed_document_ids=[UTILS_DOCUMENT_ID]
) == []

print("Test 6 - Conversation isolation: PASSED")


# Test 7: Folder isolation.

assert retrieve_hybrid_chunks(
    question="add function",
    conversation_id=CONVERSATION_ID,
    folder_id="nonexistent-folder",
    allowed_document_ids=[UTILS_DOCUMENT_ID]
) == []

print("Test 7 - Folder isolation: PASSED")


print("\nAll hybrid filtering tests passed.")