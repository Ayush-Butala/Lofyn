from backend.rag import get_searchable_chunks
from backend.keyword_retrieval import retrieve_keyword_chunks


CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"


# Test 1: Conversation-wide chunks.

chunks = get_searchable_chunks(
    conversation_id=CONVERSATION_ID
)

print("CONVERSATION CHUNKS:", len(chunks))

assert chunks, "No conversation chunks found."

print("Test 1: PASSED")
print("-" * 50)


# Test 2: Folder-specific chunks.

folder_chunks = get_searchable_chunks(
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID
)

print("FOLDER CHUNKS:", len(folder_chunks))

assert folder_chunks, "No folder chunks found."

assert all(
    chunk["folder_id"] == FOLDER_ID
    for chunk in folder_chunks
)

for chunk in folder_chunks:

    print("CHUNK ID:", chunk["chunk_id"])
    print("FILE:", chunk["relative_path"])
    print("TEXT:", chunk["text"][:150])
    print("-" * 30)

print("Test 2: PASSED")
print("-" * 50)


# Test 3: Actual BM25 retrieval.

results = retrieve_keyword_chunks(
    question="utils.py",
    chunks=folder_chunks,
    n_results=3
)

for result in results:

    print("FILE:", result["relative_path"])
    print("SCORE:", result["keyword_score"])
    print("-" * 30)

assert results

assert results[0]["filename"] == "utils.py"

print("Test 3: PASSED")
print("-" * 50)


# Test 4: Invalid folder.

assert get_searchable_chunks(
    conversation_id=CONVERSATION_ID,
    folder_id="nonexistent-folder"
) == []

print("Test 4: PASSED")


# Test 5: Conversation isolation.

assert get_searchable_chunks(
    conversation_id=-999,
    folder_id=FOLDER_ID
) == []

print("Test 5: PASSED")


print("\nAll ChromaDB keyword integration tests passed.")