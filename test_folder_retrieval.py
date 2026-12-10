import tempfile
import uuid
from pathlib import Path

from backend.rag import (
    index_document,
    retrieve_relevant_chunks,
    delete_document_vectors
)


conversation_id = -100

folder_a = str(uuid.uuid4())
folder_b = str(uuid.uuid4())

document_ids = []

sample_files = [
    {
        "relative_path": "Project_A/main.py",
        "content": "from utils import add\nprint(add(5, 3))",
        "folder_id": folder_a
    },
    {
        "relative_path": "Project_A/utils.py",
        "content": "def add(a, b):\n    return a + b",
        "folder_id": folder_a
    },
    {
        "relative_path": "Project_B/utils.py",
        "content": "def multiply(a, b):\n    return a * b",
        "folder_id": folder_b
    },
    {
        "relative_path": None,
        "content": "Python supports arithmetic operations.",
        "folder_id": None
    }
]


try:

    with tempfile.TemporaryDirectory() as temp_dir:

        for file in sample_files:

            document_id = str(uuid.uuid4())
            document_ids.append(document_id)

            filename = (
                Path(file["relative_path"]).name
                if file["relative_path"]
                else "notes.txt"
            )

            file_type = Path(filename).suffix.lstrip(".")

            stored_path = (
                Path(temp_dir)
                / f"{document_id}.{file_type}"
            )

            stored_path.write_text(
                file["content"],
                encoding="utf-8"
            )

            index_document(
                file_path=stored_path,
                file_type=file_type,
                document_id=document_id,
                conversation_id=conversation_id,
                filename=filename,
                folder_id=file["folder_id"],
                relative_path=file["relative_path"]
            )

        print("\nPASSED: Test documents indexed.")

        # Test 1: Conversation-wide retrieval.
        results = retrieve_relevant_chunks(
            question="Python arithmetic operations",
            conversation_id=conversation_id,
            n_results=10,
            distance_threshold=2.0
        )

        assert len(results) == 4

        assert {
            chunk["document_id"]
            for chunk in results
        } == set(document_ids)

        print("PASSED: Conversation-wide retrieval.")

        # Test 2: Folder-specific retrieval.
        results = retrieve_relevant_chunks(
            question="How does addition work?",
            conversation_id=conversation_id,
            folder_id=folder_a,
            n_results=10,
            distance_threshold=2.0
        )

        assert len(results) == 2

        assert all(
            chunk["folder_id"] == folder_a
            for chunk in results
        )

        print("PASSED: Folder-specific retrieval.")

        # Test 3: Cross-file retrieval.
        paths = {
            chunk["relative_path"]
            for chunk in results
        }

        assert paths == {
            "Project_A/main.py",
            "Project_A/utils.py"
        }

        print("PASSED: Multiple files retrieved.")

        # Test 4: Same filename in another folder.
        results = retrieve_relevant_chunks(
            question="Arithmetic functions",
            conversation_id=conversation_id,
            folder_id=folder_b,
            n_results=10,
            distance_threshold=2.0
        )

        assert len(results) == 1

        assert (
            results[0]["relative_path"]
            == "Project_B/utils.py"
        )

        print("PASSED: Same filenames distinguished.")

        # Test 5: Standalone document compatibility.
        results = retrieve_relevant_chunks(
            question="Python arithmetic operations",
            conversation_id=conversation_id,
            n_results=10,
            distance_threshold=2.0
        )

        standalone = [
            chunk for chunk in results
            if chunk["filename"] == "notes.txt"
        ]

        assert len(standalone) == 1
        assert standalone[0]["folder_id"] is None
        assert standalone[0]["relative_path"] is None

        print("PASSED: Standalone document compatibility.")

        # Test 6: Chunk metadata.
        assert all(
            chunk["chunk_index"] is not None
            for chunk in results
        )

        print("PASSED: Chunk indices preserved.")

        # Test 7: Conversation isolation.
        results = retrieve_relevant_chunks(
            question="Python arithmetic operations",
            conversation_id=-101,
            folder_id=folder_a,
            n_results=10,
            distance_threshold=2.0
        )

        assert len(results) == 0

        print("PASSED: Conversation isolation.")

        print("\nAll folder retrieval tests passed.")

finally:

    for document_id in document_ids:
        delete_document_vectors(document_id)

    print("Test vectors cleaned up.")