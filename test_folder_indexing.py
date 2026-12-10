import tempfile
import uuid
from pathlib import Path

from backend.rag import (
    index_document,
    document_collection as collection,
    delete_document_vectors
)


document_id = str(uuid.uuid4())
folder_id = str(uuid.uuid4())

# Synthetic conversation ID used only for testing.
conversation_id = -1

try:
    with tempfile.TemporaryDirectory() as temp_dir:

        file_path = Path(temp_dir) / "utils.py"

        file_path.write_text(
            "def add(a, b):\n"
            "    return a + b\n",
            encoding="utf-8"
        )

        result = index_document(
            file_path=file_path,
            file_type="py",
            document_id=document_id,
            conversation_id=conversation_id,
            filename="utils.py",
            folder_id=folder_id,
            relative_path="project/backend/utils.py"
        )

        assert result["chunks_created"] > 0

        print("PASSED: Folder document indexed.")

        stored = collection.get(
            where={"document_id": document_id},
            include=["metadatas", "documents"]
        )

        assert len(stored["ids"]) > 0

        print("PASSED: Stored chunks retrieved.")

        for metadata in stored["metadatas"]:

            assert metadata["document_id"] == document_id

            assert metadata["folder_id"] == folder_id

            assert metadata["relative_path"] == (
                "project/backend/utils.py"
            )

            assert metadata["filename"] == "utils.py"

        print("PASSED: Folder ID preserved.")
        print("PASSED: Relative path preserved.")
        print("PASSED: Original metadata preserved.")

        print("\nSTORED METADATA:")

        for metadata in stored["metadatas"]:
            print(metadata)

        print("\nAll folder indexing tests passed.")

finally:
    delete_document_vectors(document_id)

    print("Test vectors cleaned up.")