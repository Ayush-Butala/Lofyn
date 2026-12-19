"""Workspace migration and persistence tests. All databases are temporary.

Run from the project root: python -m unittest -v test_workspace_persistence
No Ollama generation or indexing calls are made by these tests.
"""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import database as db


class WorkspaceDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "workspace.db"
        self.patcher = patch.object(db, "DB_PATH", self.path)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def initialize(self):
        db.initialize_db()
        return db.create_conversation()

    def test_legacy_schema_migration_preserves_chat_and_folder(self):
        # Schema used by existing installations, before this update.
        with sqlite3.connect(self.path) as conn:
            conn.executescript("""
                CREATE TABLE conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id INTEGER NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE);
                CREATE TABLE folders (
                    id TEXT PRIMARY KEY, conversation_id INTEGER NOT NULL,
                    folder_name TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE);
                CREATE TABLE documents (
                    id TEXT PRIMARY KEY, conversation_id INTEGER NOT NULL,
                    filename TEXT NOT NULL, stored_path TEXT NOT NULL,
                    file_type TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
                    folder_id TEXT REFERENCES folders(id) ON DELETE CASCADE, relative_path TEXT,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE);
                INSERT INTO conversations VALUES (33,'Reports','old','old');
                INSERT INTO messages VALUES (101,33,'user','Compare reports','old');
                INSERT INTO messages VALUES (102,33,'assistant','Alpha and Beta','old');
                INSERT INTO folders VALUES ('f1',33,'Reports','ready','old');
                INSERT INTO documents VALUES ('d1',33,'alpha.txt','stored.txt','txt','ready','old','f1','Reports/alpha.txt');
            """)
        db.initialize_db()
        db.initialize_db()  # Idempotent on repeated startup.
        self.assertEqual(db.get_conversation(33)["title"], "Reports")
        history = db.get_messages(33, include_analysis=True)
        self.assertEqual([m["id"] for m in history], [101, 102])
        self.assertEqual([m["content"] for m in history], ["Compare reports", "Alpha and Beta"])
        self.assertIsNone(history[-1]["analysis"])
        self.assertEqual(db.get_folder_documents("f1")[0]["relative_path"], "Reports/alpha.txt")
        db.add_message(33, "assistant", "New result [D1]", analysis={"sources": [{"source_id": "D1"}]})
        self.assertEqual(db.get_messages(33, include_analysis=True)[-1]["analysis"]["sources"][0]["source_id"], "D1")

    def test_fresh_schema_and_metadata_roundtrip(self):
        cid = self.initialize()
        snapshot = {"coverage": {"contributing_documents": 2}, "sources": [{"source_name": "Δ.txt", "source_id": "D1"}],
                    "warnings": [], "citation_semantics_verified": False}
        db.add_message(cid, "user", "Compare files")
        db.add_message(cid, "assistant", "Answer [D1]", analysis=snapshot)
        db.add_message(cid, "assistant", "Ordinary response")
        history = db.get_messages(cid, include_analysis=True)
        self.assertEqual(history[1]["analysis"], snapshot)
        self.assertIsNone(history[0]["analysis"])
        self.assertIsNone(history[2]["analysis"])
        self.assertTrue(all("analysis_json" not in m for m in history))
        self.assertTrue(all("analysis" not in m for m in db.get_messages(cid)))

    def test_auto_title_then_rename(self):
        cid = self.initialize()
        db.add_message(cid, "user", "  Explain   Python ")
        self.assertEqual(db.get_conversation(cid)["title"], "Explain Python")
        renamed = db.rename_conversation(cid, "  Python   notes  ")
        self.assertEqual(renamed["title"], "Python notes")
        db.add_message(cid, "user", "Another question")
        self.assertEqual(db.get_conversation(cid)["title"], "Python notes")

    def test_manual_default_title_is_not_overwritten(self):
        cid = self.initialize()
        db.rename_conversation(cid, "New conversation")
        db.add_message(cid, "user", "First message")
        self.assertEqual(db.get_conversation(cid)["title"], "New conversation")

    def test_first_message_literal_default_title_is_stable(self):
        cid = self.initialize()
        db.add_message(cid, "user", "New conversation")
        db.add_message(cid, "user", "Next question")
        self.assertEqual(db.get_conversation(cid)["title"], "New conversation")

    def test_rename_invalid_and_missing_id(self):
        cid = self.initialize()
        for invalid in ("", "   ", "x" * 121, None):
            with self.subTest(title=invalid), self.assertRaises(ValueError):
                db.rename_conversation(cid, invalid)
        self.assertIsNone(db.rename_conversation(cid + 999, "Missing"))
        self.assertEqual(db.get_conversation(cid)["title"], "New conversation")

    def test_rename_injection_like_title_is_literal(self):
        cid = self.initialize()
        title = "Title'; DROP TABLE messages; --"
        self.assertEqual(db.rename_conversation(cid, title)["title"], title)
        db.add_message(cid, "user", "Hello")
        self.assertEqual(len(db.get_messages(cid)), 1)

    def test_invalid_analysis_not_saved(self):
        cid = self.initialize()
        for role, metadata in (("user", {}), ("assistant", []), ("assistant", {"number": float("nan")})):
            with self.subTest(role=role), self.assertRaises(ValueError):
                db.add_message(cid, role, "Invalid", analysis=metadata)
        self.assertEqual(db.get_messages(cid), [])

    def test_corrupt_metadata_does_not_hide_text(self):
        cid = self.initialize()
        db.add_message(cid, "assistant", "Saved text", analysis={"a": 1})
        with db.get_connection() as conn:
            conn.execute("UPDATE messages SET analysis_json = ?", ("broken json",))
        history = db.get_messages(cid, include_analysis=True)
        self.assertEqual(history[0]["content"], "Saved text")
        self.assertIsNone(history[0]["analysis"])

    def test_delete_cascades_metadata(self):
        cid = self.initialize()
        db.add_message(cid, "assistant", "Saved result", analysis={"a": 1})
        db.delete_conversation(cid)
        self.assertEqual(db.get_messages(cid, include_analysis=True), [])

    def test_historical_evidence_remains_after_file_removal(self):
        cid = self.initialize()
        db.add_document("d1", cid, "alpha.txt", "unused.txt", "txt", "ready")
        snapshot = {"sources": [{"source_id": "D1", "document_id": "d1", "source_name": "alpha.txt"}]}
        db.add_message(cid, "assistant", "Alpha [D1]", analysis=snapshot)
        db.delete_document_record("d1")
        self.assertIsNone(db.get_document("d1"))
        self.assertEqual(db.get_messages(cid, include_analysis=True)[0]["analysis"], snapshot)


class WorkspaceAPITests(unittest.TestCase):
    def setUp(self):
        from backend import api
        self.api = api
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        database_patch = patch.object(db, "DB_PATH", Path(tmp.name) / "api.db")
        database_patch.start()
        self.addCleanup(database_patch.stop)
        db.initialize_db()
        self.cid = db.create_conversation()

    def test_rename_and_history_routes(self):
        api = self.api
        result = api.update_conversation_title(self.cid, api.RenameConversationRequest(title="Custom title"))
        self.assertEqual(result["conversation"]["title"], "Custom title")
        db.add_message(self.cid, "assistant", "Result", analysis={"coverage": {"selected_documents": 2}})
        self.assertEqual(api.list_messages(self.cid)["messages"][0]["analysis"]["coverage"]["selected_documents"], 2)
        with self.assertRaises(api.HTTPException) as ctx:
            api.update_conversation_title(self.cid, api.RenameConversationRequest(title="   "))
        self.assertEqual(ctx.exception.status_code, 422)
        with self.assertRaises(api.HTTPException) as ctx:
            api.update_conversation_title(self.cid + 999, api.RenameConversationRequest(title="Missing"))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_multi_document_chat_saves_actual_returned_metadata(self):
        api = self.api
        expected = {"strategy": "direct_combined", "sources": [{"source_id": "D1", "source_name": "alpha.txt"}],
                    "coverage": {"selected_documents": 2}}
        with patch.multiple(api,
            route_query=lambda **kwargs: api.QueryType.MULTI_DOCUMENT,
            prepare_contextual_request=lambda **kwargs: {"is_follow_up": False},
            validate_selected_model=lambda request: "mock-model",
            execute_multi_document_analysis=lambda **kwargs: {"answer": "Evidence [D1]", "analysis": expected}):
            response = api.chat(api.ChatRequest(message="Compare alpha and beta", conversation_id=self.cid, model="mock-model"))
        history = api.list_messages(self.cid)["messages"]
        self.assertEqual(history[-1]["content"], response.response)
        self.assertEqual(history[-1]["analysis"], response.analysis)
        self.assertEqual(history[-1]["analysis"], expected)

    def test_full_document_chat_saves_actual_returned_metadata(self):
        api = self.api
        document = {"document_id": "d1", "filename": "alpha.txt", "relative_path": "alpha.txt"}
        result = {"answer": "Summary", "analysis_mode": "direct", "coverage": {"warnings": []},
                  "total_model_calls": 1, "total_input_tokens": 50, "total_output_tokens": 10, "total_duration_seconds": 1.2}
        with patch.multiple(api,
            route_query=lambda **kwargs: api.QueryType.FULL_DOCUMENT,
            prepare_contextual_request=lambda **kwargs: {"is_follow_up": False},
            validate_selected_model=lambda request: "mock-model",
            resolve_full_document=lambda **kwargs: {"document": document},
            load_full_document=lambda doc: doc,
            analyze_document=lambda **kwargs: result):
            response = api.chat(api.ChatRequest(message="Summarize alpha.txt", conversation_id=self.cid, model="mock-model"))
        history = api.list_messages(self.cid)["messages"]
        self.assertEqual(history[-1]["content"], response.response)
        self.assertEqual(history[-1]["analysis"], response.analysis)
        self.assertEqual(history[-1]["analysis"]["document_id"], "d1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
