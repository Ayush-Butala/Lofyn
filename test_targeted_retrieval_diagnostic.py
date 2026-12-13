from backend.rag import (
    document_collection,
    retrieve_file_chunks,
    get_searchable_chunks,
    is_searchable_chunk,
)

CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"

DOCUMENT_ID = "848684c2-ed9a-4981-8c87-94cd809a2110"

FILENAME = "README.md"


# Test 1: Find all vectors with this document ID.

print("\n" + "=" * 60)
print("TEST 1: RAW INDEXED DOCUMENT")
print("=" * 60)

raw = document_collection.get(
    where={"document_id": DOCUMENT_ID},
    include=["documents", "metadatas"]
)

print("Indexed chunks:", len(raw["ids"]))

for chunk_id, text, metadata in zip(
    raw["ids"],
    raw["documents"],
    raw["metadatas"]
):
    print("\nCHUNK ID:", chunk_id)
    print("TEXT:", repr(text))
    print("METADATA:", metadata)
    print("SEARCHABLE:", is_searchable_chunk(text))


# Test 2: Exact retrieval with conversation scope.

print("\n" + "=" * 60)
print("TEST 2: EXACT RETRIEVAL WITHOUT FOLDER FILTER")
print("=" * 60)

chunks = retrieve_file_chunks(
    filename=FILENAME,
    conversation_id=CONVERSATION_ID,
    allowed_document_ids=[DOCUMENT_ID]
)

print("Retrieved chunks:", len(chunks))

for chunk in chunks:
    print(chunk)


# Test 3: Exact retrieval with folder scope.

print("\n" + "=" * 60)
print("TEST 3: EXACT RETRIEVAL WITH FOLDER FILTER")
print("=" * 60)

chunks = retrieve_file_chunks(
    filename=FILENAME,
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
    allowed_document_ids=[DOCUMENT_ID]
)

print("Retrieved chunks:", len(chunks))

for chunk in chunks:
    print(chunk)


# Test 4: Searchable chunk filtering.

print("\n" + "=" * 60)
print("TEST 4: SEARCHABLE CHUNKS")
print("=" * 60)

chunks = get_searchable_chunks(
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
    allowed_document_ids=[DOCUMENT_ID]
)

print("Searchable chunks:", len(chunks))

for chunk in chunks:
    print(chunk)


# Test 5: Check expected README content.

print("\n" + "=" * 60)
print("TEST 5: EXPECTED README CONTENT")
print("=" * 60)

expected_text = (
    "# Test Project\n"
    "A simple Python calculator."
)

print("TEXT:", repr(expected_text))

print(
    "SEARCHABLE:",
    is_searchable_chunk(expected_text)
)


# Test 6: Inspect all vectors in the folder.

print("\n" + "=" * 60)
print("TEST 6: FOLDER DOCUMENT INVENTORY")
print("=" * 60)

folder_results = document_collection.get(
    where={
        "$and": [
            {"conversation_id": CONVERSATION_ID},
            {"folder_id": FOLDER_ID}
        ]
    },
    include=["metadatas"]
)

for metadata in folder_results["metadatas"]:
    print(
        metadata.get("document_id"),
        metadata.get("relative_path"),
        metadata.get("chunk_index")
    )

print("\nDIAGNOSTIC COMPLETE")