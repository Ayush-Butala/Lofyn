from backend.database import (
    initialize_db,
    get_connection,
    get_conversations
)


# Record existing conversations and documents.
conversations_before = get_conversations()

with get_connection() as connection:
    documents_before = connection.execute(
        "SELECT COUNT(*) FROM documents"
    ).fetchone()[0]


# Run the database migration.
initialize_db()

# Run it again to verify repeated execution.
initialize_db()


with get_connection() as connection:

    tables = {
        row["name"]
        for row in connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()
    }

    assert "folders" in tables
    print("PASSED: Folders table exists.")

    columns = {
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(documents)"
        ).fetchall()
    }

    assert "folder_id" in columns
    print("PASSED: folder_id column exists.")

    assert "relative_path" in columns
    print("PASSED: relative_path column exists.")

    documents_after = connection.execute(
        "SELECT COUNT(*) FROM documents"
    ).fetchone()[0]

    assert documents_before == documents_after
    print("PASSED: Existing document count preserved.")

    violations = connection.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    assert not violations
    print("PASSED: Foreign key integrity.")


conversations_after = get_conversations()

assert conversations_before == conversations_after
print("PASSED: Existing conversations preserved.")

print("PASSED: Migration can run repeatedly.")

print(f"\nExisting conversations: {len(conversations_after)}")
print(f"Existing documents: {documents_after}")

print("\nAll database migration tests passed.")