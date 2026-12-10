import tempfile
import uuid
from pathlib import Path

import backend.database as db

from backend.folder_ingestion import ingest_folder

from backend.rag import (
    document_collection,
    delete_document_vectors
)


original_db_path = db.DB_PATH

folder_id = str(uuid.uuid4())


with tempfile.TemporaryDirectory() as temp_dir:

    temp_path = Path(temp_dir)

    db.DB_PATH = temp_path / "test.db"

    try:
        db.initialize_db()

        conversation_id = db.create_conversation()

        db.add_folder(
            folder_id,
            conversation_id,
            "Test_Project"
        )

        sample_files = {
            "Test_Project/main.py":
                "from utils import add\nprint(add(2, 3))",

            "Test_Project/utils.py":
                "def add(a, b):\n    return a + b",

            "Test_Project/README.md":
                "# Test Project\nA simple calculator.",

            "Test_Project/.env":
                "TEST_VALUE=placeholder",

            "Test_Project/broken.py":
                None
        }

        files = []

        for relative_path, content in sample_files.items():

            stored_path = temp_path / str(uuid.uuid4())

            if content is not None:
                stored_path.write_text(
                    content,
                    encoding="utf-8"
                )

            files.append({
                "relative_path": relative_path,
                "stored_path": str(stored_path)
            })

        result = ingest_folder(
            folder_id=folder_id,
            conversation_id=conversation_id,
            files=files
        )

        assert result["total_files"] == 5
        assert result["successful_count"] == 3
        assert result["failed_count"] == 1
        assert result["skipped_count"] == 1

        print("PASSED: Folder ingestion counts.")

        assert result["status"] == "partial"

        print("PASSED: Partial failure handling.")

        folder = db.get_folder(folder_id)

        assert folder["status"] == "partial"

        print("PASSED: Folder status saved.")

        documents = db.get_folder_documents(folder_id)

        ready_documents = [
            document for document in documents
            if document["status"] == "ready"
        ]

        assert len(ready_documents) == 3

        print("PASSED: Document records created.")

        stored = document_collection.get(
            where={"folder_id": folder_id},
            include=["metadatas", "documents"]
        )

        assert len(stored["ids"]) >= 3

        print("PASSED: Folder vectors stored.")

        indexed_paths = {
            metadata["relative_path"]
            for metadata in stored["metadatas"]
        }

        assert indexed_paths == {
            "Test_Project/main.py",
            "Test_Project/utils.py",
            "Test_Project/README.md"
        }

        print("PASSED: Correct files indexed.")
        print("PASSED: Excluded files not indexed.")

        print("\nINGESTION RESULT:")
        print(result)

        print("\nAll folder ingestion tests passed.")

    finally:

        try:
            stored = document_collection.get(
                where={"folder_id": folder_id},
                include=["metadatas"]
            )

            document_ids = {
                metadata["document_id"]
                for metadata in stored["metadatas"]
            }

            for document_id in document_ids:
                delete_document_vectors(document_id)

            print("Test vectors cleaned up.")

        finally:
            db.DB_PATH = original_db_path