"""Exercise real route cleanup with isolated SQLite and mocked indexing/model I/O."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import api, database, folder_ingestion
from backend.operations import check_cancelled, registry


class CancellationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        directory = Path(self.tmp.name)
        for target, name, value in [
            (database, "DB_PATH", directory / "test.db"),
            (api, "DOCUMENT_DIR", directory / "documents"),
        ]:
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        database.initialize_db()
        self.cid = database.create_conversation()
        registry.reopen()
        self.started = threading.Event()
        self.addCleanup(registry.reopen)

    def stop_when_started(self, client, path, **kwargs):
        op = client.post("/api/operations").json()["id"]
        with ThreadPoolExecutor(1) as executor:
            pending = executor.submit(
                client.post, path, headers={"X-Lofyn-Operation": op}, **kwargs
            )
            try:
                self.assertTrue(self.started.wait(3), "Operation did not start")
                client.post(f"/api/operations/{op}/cancel").raise_for_status()
                response = pending.result(timeout=5)
                self.assertEqual(response.status_code, 409, response.text)
                self.assertEqual(response.json()["detail"], "Operation cancelled.")
            finally:
                registry.cancel(op)

    def block(self, *args, **kwargs):
        self.started.set()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            check_cancelled()
            time.sleep(0.01)
        raise AssertionError("Cancellation not delivered")

    def test_chat_keeps_question_but_saves_no_fake_answer(self):
        with patch.object(api, "validate_selected_model", return_value="test:1b"), \
             patch.object(api, "ollama_post", side_effect=self.block), \
             TestClient(api.app) as client:
            self.stop_when_started(client, "/api/chat", json={
                "message": "Explain a computer", "conversation_id": self.cid, "model": "test:1b"
            })
        history = database.get_messages(self.cid)
        self.assertEqual([(m["role"], m["content"]) for m in history],
                         [("user", "Explain a computer")])

    def test_single_file_cancelled_and_vectors_cleaned(self):
        with patch.object(api, "index_document", side_effect=self.block), \
             patch.object(api, "delete_document_vectors") as cleanup, \
             TestClient(api.app) as client:
            self.stop_when_started(client, f"/api/conversations/{self.cid}/documents",
                                   files={"file": ("test.txt", b"Text")})
        docs = database.get_documents(self.cid)
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]["status"], "cancelled")
        cleanup.assert_called_once_with(docs[0]["id"])
        self.assertTrue(Path(docs[0]["stored_path"]).is_file())

    def test_folder_preserves_ready_file_and_removes_unstarted_copy(self):
        def index(**kwargs):
            if kwargs["filename"] == "a.txt":
                return {"chunks_created": 1}
            return self.block()
        with patch.object(folder_ingestion, "index_document", side_effect=index) as indexing, \
             patch.object(folder_ingestion, "delete_document_vectors") as cleanup, \
             TestClient(api.app) as client:
            self.stop_when_started(
                client, f"/api/conversations/{self.cid}/folders",
                data={"folder_name": "test", "relative_paths": ["a.txt", "b.txt", "c.txt"]},
                files=[("files", (name, b"Text")) for name in ("a.txt", "b.txt", "c.txt")],
            )
        folders = database.get_folders(self.cid)
        self.assertEqual(folders[0]["status"], "partial")
        docs = database.get_documents(self.cid)
        statuses = {d["filename"]: d["status"] for d in docs}
        self.assertEqual(statuses, {"a.txt": "ready", "b.txt": "cancelled"})
        self.assertEqual(indexing.call_count, 2)
        cancelled = next(d for d in docs if d["status"] == "cancelled")
        cleanup.assert_called_once_with(cancelled["id"])
        self.assertEqual(len(list(api.DOCUMENT_DIR.rglob("*.txt"))), 2)


if __name__ == "__main__":
    unittest.main()
