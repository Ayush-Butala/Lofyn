import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


# Store application data outside the backend source files.
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "ayushai.db"
MAX_CONVERSATION_TITLE_LENGTH = 120

DATA_DIR.mkdir(parents=True, exist_ok=True)


def current_time():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    # Enable foreign-key enforcement for this connection.
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_db():
    with get_connection() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'New conversation',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                title_is_custom INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                role TEXT NOT NULL
                    CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                analysis_json TEXT,

                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS
                idx_messages_conversation
            ON messages(conversation_id, id);

            CREATE TABLE IF NOT EXISTS folders (
            id TEXT PRIMARY KEY,
            conversation_id INTEGER NOT NULL,
            folder_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'uploading',
            created_at TEXT NOT NULL,

            FOREIGN KEY (conversation_id)
            REFERENCES conversations(id)
            ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS
            idx_folders_conversation
            ON folders(conversation_id);

            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                conversation_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'uploading',
                created_at TEXT NOT NULL,

                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS
                idx_documents_conversation
            ON documents(conversation_id);
        """)
        # Non-destructive migrations for databases created before workspace
        # restoration and conversation renaming. Serialize schema upgrades.
        connection.execute("BEGIN IMMEDIATE")
        message_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(messages)")
        }
        if "analysis_json" not in message_columns:
            connection.execute("ALTER TABLE messages ADD COLUMN analysis_json TEXT")

        conversation_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(conversations)")
        }
        if "title_is_custom" not in conversation_columns:
            connection.execute(
                "ALTER TABLE conversations ADD COLUMN title_is_custom "
                "INTEGER NOT NULL DEFAULT 0"
            )

        # Check the existing documents table structure.
        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(documents)"
            ).fetchall()
        }

        # Add folder association if it does not exist.
        if "folder_id" not in columns:
            connection.execute("""
                ALTER TABLE documents
                ADD COLUMN folder_id TEXT
                REFERENCES folders(id)
                ON DELETE CASCADE
            """)

        # Preserve the original file location within a folder.
        if "relative_path" not in columns:
            connection.execute("""
                ALTER TABLE documents
                ADD COLUMN relative_path TEXT
            """)

        # Improve folder-based document lookups.
        connection.execute("""
            CREATE INDEX IF NOT EXISTS
                idx_documents_folder
            ON documents(folder_id)
        """)


def create_conversation():
    timestamp = current_time()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO conversations (title, created_at, updated_at)
            VALUES (?, ?, ?)
            """,
            ("New conversation", timestamp, timestamp)
        )

        return cursor.lastrowid


def add_message(conversation_id, role, content, *, analysis=None):
    if role not in ("user", "assistant"):
        raise ValueError("Role must be 'user' or 'assistant'.")
    if analysis is not None:
        if role != "assistant" or not isinstance(analysis, dict):
            raise ValueError("Analysis must be a dictionary on an assistant message.")
        analysis_json = json.dumps(analysis, ensure_ascii=False, allow_nan=False)
    else:
        analysis_json = None

    timestamp = current_time()

    with get_connection() as connection:
        # Lock short read/modify/write title updates against concurrent renames.
        connection.execute("BEGIN IMMEDIATE")
        conversation = connection.execute(
            "SELECT id, title, title_is_custom FROM conversations WHERE id = ?",
            (conversation_id,)
        ).fetchone()

        if conversation is None:
            raise ValueError("Conversation does not exist.")

        # A manually chosen title must never be overwritten by auto-titling,
        # even if the chosen title is literally "New conversation".
        auto_title = (
            role == "user"
            and not conversation["title_is_custom"]
            and conversation["title"] == "New conversation"
            and connection.execute(
                "SELECT 1 FROM messages WHERE conversation_id = ? AND role = 'user' LIMIT 1",
                (conversation_id,),
            ).fetchone() is None
        )

        connection.execute(
            """
            INSERT INTO messages
                (conversation_id, role, content, created_at, analysis_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (conversation_id, role, content, timestamp, analysis_json)
        )

        # Use the first user message as the conversation title.
        if auto_title:
            title = " ".join(content.split())[:60] or "New conversation"

            connection.execute(
                """
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, timestamp, conversation_id)
            )
        else:
            connection.execute(
                """
                UPDATE conversations
                SET updated_at = ?
                WHERE id = ?
                """,
                (timestamp, conversation_id)
            )


def get_conversations():
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, title, created_at, updated_at
            FROM conversations
            ORDER BY updated_at DESC, id DESC
            """
        ).fetchall()

        return [dict(row) for row in rows]


def get_messages(conversation_id, *, include_analysis=False):
    """Keep model history compact; expose saved analysis only to callers requesting it."""
    columns = "id, conversation_id, role, content, created_at"
    if include_analysis:
        columns += ", analysis_json"

    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT {columns}
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,)
        ).fetchall()

        messages = [dict(row) for row in rows]

    if include_analysis:
        for message in messages:
            raw = message.pop("analysis_json")
            analysis = None
            if raw is not None:
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, dict):
                        analysis = parsed
                except (ValueError, TypeError):
                    # An unreadable metadata snapshot should not hide chat text.
                    pass
            message["analysis"] = analysis

    return messages


def rename_conversation(conversation_id, title):
    """Assign a manual title. Return the updated row, or None if absent."""
    if not isinstance(title, str):
        raise ValueError("Title must be text.")
    title = " ".join(title.split())
    if not title or len(title) > MAX_CONVERSATION_TITLE_LENGTH:
        raise ValueError(
            f"Title must contain between 1 and {MAX_CONVERSATION_TITLE_LENGTH} characters."
        )

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE conversations
            SET title = ?, title_is_custom = 1, updated_at = ?
            WHERE id = ?
            """,
            (title, current_time(), conversation_id),
        )
        if not cursor.rowcount:
            return None
        row = connection.execute(
            "SELECT id, title, created_at, updated_at FROM conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        return dict(row)


def get_conversation(conversation_id):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, title, created_at, updated_at
            FROM conversations
            WHERE id = ?
            """,
            (conversation_id,)
        ).fetchone()

        return dict(row) if row else None


def delete_conversation(conversation_id):
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM conversations WHERE id = ?",
            (conversation_id,)
        )

        return cursor.rowcount > 0

def add_document(
    document_id,
    conversation_id,
    filename,
    stored_path,
    file_type,
    status="uploading",
    folder_id=None,
    relative_path=None
):
    timestamp = current_time()

    with get_connection() as connection:

        # Validate folder association.
        if folder_id is not None:
            folder = connection.execute(
                """
                SELECT conversation_id
                FROM folders
                WHERE id = ?
                """,
                (folder_id,)
            ).fetchone()

            if folder is None:
                raise ValueError("Folder does not exist.")

            if folder["conversation_id"] != conversation_id:
                raise ValueError(
                    "Folder belongs to a different conversation."
                )

            if not relative_path or not relative_path.strip():
                raise ValueError(
                    "Folder documents require a relative path."
                )

        elif relative_path is not None:
            raise ValueError(
                "Relative path requires a folder association."
            )

        connection.execute(
            """
            INSERT INTO documents (
                id,
                conversation_id,
                filename,
                stored_path,
                file_type,
                status,
                created_at,
                folder_id,
                relative_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                conversation_id,
                filename,
                stored_path,
                file_type,
                status,
                timestamp,
                folder_id,
                relative_path
            )
        )


def get_documents(conversation_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, conversation_id, filename,
                stored_path, file_type, status, created_at,
                folder_id, relative_path
            FROM documents
            WHERE conversation_id = ?
            ORDER BY created_at ASC
            """,
            (conversation_id,)
        ).fetchall()

        return [dict(row) for row in rows]


def get_document(document_id):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, conversation_id, filename,
                stored_path, file_type, status, created_at,
                folder_id, relative_path
            FROM documents
            WHERE id = ?
            """,
            (document_id,)
        ).fetchone()

        return dict(row) if row else None


def update_document_status(document_id, status):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE documents
            SET status = ?
            WHERE id = ?
            """,
            (status, document_id)
        )

        return cursor.rowcount > 0


def delete_document_record(document_id):
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM documents WHERE id = ?",
            (document_id,)
        )

        return cursor.rowcount > 0

def add_folder(
    folder_id,
    conversation_id,
    folder_name,
    status="uploading"
):
    timestamp = current_time()

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO folders (
                id,
                conversation_id,
                folder_name,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                folder_id,
                conversation_id,
                folder_name,
                status,
                timestamp
            )
        )

def get_folders(conversation_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, conversation_id, folder_name,
                   status, created_at
            FROM folders
            WHERE conversation_id = ?
            ORDER BY created_at ASC
            """,
            (conversation_id,)
        ).fetchall()

        return [dict(row) for row in rows]

def get_folder(folder_id):
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT id, conversation_id, folder_name,
                   status, created_at
            FROM folders
            WHERE id = ?
            """,
            (folder_id,)
        ).fetchone()

        return dict(row) if row else None

def update_folder_status(folder_id, status):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE folders
            SET status = ?
            WHERE id = ?
            """,
            (status, folder_id)
        )

        return cursor.rowcount > 0

def delete_folder_record(folder_id):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM folders
            WHERE id = ?
            """,
            (folder_id,)
        )

        return cursor.rowcount > 0

def get_folder_documents(folder_id):
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, conversation_id, filename,
                   stored_path, file_type, status,
                   created_at, folder_id, relative_path
            FROM documents
            WHERE folder_id = ?
            ORDER BY relative_path ASC
            """,
            (folder_id,)
        ).fetchall()

        return [dict(row) for row in rows]