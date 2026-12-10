import requests

from pathlib import Path
from backend.database import (
    get_folder,
    get_folder_documents
)

from backend.rag import document_collection


BASE_URL = "http://127.0.0.1:8000"

FOLDER_ID = "0a5d33bb-7e2b-493d-a65b-4ffb078a6776"

CONVERSATION_ID = 25


# Record the folder's existing files.
folder = get_folder(FOLDER_ID)

assert folder is not None

documents = get_folder_documents(FOLDER_ID)

assert len(documents) == 3

stored_paths = [
    Path(document["stored_path"])
    for document in documents
]

assert all(path.exists() for path in stored_paths)

print("PASSED: Folder and physical files exist.")


# Verify existing vectors.
stored = document_collection.get(
    where={"folder_id": FOLDER_ID},
    include=["metadatas"]
)

assert len(stored["ids"]) > 0

print("PASSED: Folder vectors exist.")


# Delete through the API.
response = requests.delete(
    f"{BASE_URL}/api/folders/{FOLDER_ID}",
    timeout=60
)

response.raise_for_status()

result = response.json()

assert result["deleted"] is True
assert result["documents_deleted"] == 3

print("PASSED: Folder deletion API.")


# Verify SQLite cleanup.
assert get_folder(FOLDER_ID) is None

assert get_folder_documents(FOLDER_ID) == []

print("PASSED: SQLite records removed.")


# Verify physical file cleanup.
assert all(
    not path.exists()
    for path in stored_paths
)

print("PASSED: Physical files removed.")


# Verify ChromaDB cleanup.
stored = document_collection.get(
    where={"folder_id": FOLDER_ID},
    include=["metadatas"]
)

assert len(stored["ids"]) == 0

print("PASSED: ChromaDB vectors removed.")


# Verify conversation still exists.
response = requests.get(
    f"{BASE_URL}/api/conversations/"
    f"{CONVERSATION_ID}/messages",
    timeout=30
)

assert response.status_code == 200

print("PASSED: Conversation preserved.")


# Verify deleted folder cannot be retrieved.
response = requests.get(
    f"{BASE_URL}/api/folders/{FOLDER_ID}/documents",
    timeout=30
)

assert response.status_code == 404

print("PASSED: Deleted folder returns 404.")

print("\nAll folder deletion tests passed.")