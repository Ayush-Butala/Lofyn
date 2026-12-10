import tempfile
from pathlib import Path

import backend.database as db


original_db_path = db.DB_PATH

with tempfile.TemporaryDirectory() as temp_dir:

    db.DB_PATH = Path(temp_dir) / "test.db"

    try:
        db.initialize_db()

        conversation_id = db.create_conversation()
        other_conversation_id = db.create_conversation()

        folder_id = "test-folder-001"

        # Test 1: Folder creation.
        db.add_folder(
            folder_id,
            conversation_id,
            "Test_Project"
        )

        folder = db.get_folder(folder_id)

        assert folder is not None
        assert folder["folder_name"] == "Test_Project"
        assert folder["status"] == "uploading"

        print("PASSED: Folder creation.")

        # Test 2: Conversation folder retrieval.
        folders = db.get_folders(conversation_id)

        assert len(folders) == 1
        assert folders[0]["id"] == folder_id

        print("PASSED: Folder retrieval.")

        # Test 3: Folder document insertion.
        db.add_document(
            document_id="doc-001",
            conversation_id=conversation_id,
            filename="utils.py",
            stored_path="test/utils1.py",
            file_type="py",
            status="ready",
            folder_id=folder_id,
            relative_path="training/utils.py"
        )

        db.add_document(
            document_id="doc-002",
            conversation_id=conversation_id,
            filename="utils.py",
            stored_path="test/utils2.py",
            file_type="py",
            status="ready",
            folder_id=folder_id,
            relative_path="prediction/utils.py"
        )

        documents = db.get_folder_documents(folder_id)

        assert len(documents) == 2

        print("PASSED: Folder document insertion.")

        # Test 4: Relative path preservation.
        paths = {
            document["relative_path"]
            for document in documents
        }

        assert paths == {
            "training/utils.py",
            "prediction/utils.py"
        }

        print("PASSED: Relative paths preserved.")

        # Test 5: Individual document compatibility.
        db.add_document(
            document_id="doc-003",
            conversation_id=conversation_id,
            filename="notes.pdf",
            stored_path="test/notes.pdf",
            file_type="pdf",
            status="ready"
        )

        document = db.get_document("doc-003")

        assert document["folder_id"] is None
        assert document["relative_path"] is None

        assert len(db.get_documents(conversation_id)) == 3

        print("PASSED: Individual document compatibility.")

        # Test 6: Folder status update.
        assert db.update_folder_status(folder_id, "ready")

        assert db.get_folder(folder_id)["status"] == "ready"

        print("PASSED: Folder status update.")

        # Test 7: Reject cross-conversation association.
        try:
            db.add_document(
                document_id="invalid-doc",
                conversation_id=other_conversation_id,
                filename="invalid.py",
                stored_path="test/invalid.py",
                file_type="py",
                folder_id=folder_id,
                relative_path="invalid.py"
            )

        except ValueError:
            print("PASSED: Cross-conversation association rejected.")

        else:
            raise AssertionError(
                "Invalid folder association was accepted."
            )

        # Test 8: Folder deletion and cascade.
        assert db.delete_folder_record(folder_id)

        assert db.get_folder(folder_id) is None
        assert db.get_document("doc-001") is None
        assert db.get_document("doc-002") is None

        print("PASSED: Folder cascade deletion.")

        # Test 9: Independent document preserved.
        assert db.get_document("doc-003") is not None

        print("PASSED: Independent document preserved.")

        # Test 10: Foreign key integrity.
        with db.get_connection() as connection:
            violations = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            assert not violations

        print("PASSED: Foreign key integrity.")

        print("\nAll 10 folder database tests passed.")

    finally:
        db.DB_PATH = original_db_path