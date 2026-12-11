from backend.keyword_retrieval import retrieve_keyword_chunks


chunks = [
    {
        "document_id": "doc1",
        "chunk_index": 0,
        "filename": "document_processor.py",
        "relative_path": "backend/document_processor.py",
        "text": "def extract_pdf_text(file_path): Extract text from PDF pages."
    },
    {
        "document_id": "doc1",
        "chunk_index": 1,
        "filename": "document_processor.py",
        "relative_path": "backend/document_processor.py",
        "text": "def extract_docx_text(file_path): Extract Word document paragraphs."
    },
    {
        "document_id": "doc2",
        "chunk_index": 0,
        "filename": "database.py",
        "relative_path": "backend/database.py",
        "text": "def initialize_db(): Create SQLite database tables."
    },
    {
        "document_id": "doc3",
        "chunk_index": 0,
        "filename": "utils.py",
        "relative_path": "src/utils.py",
        "text": "def add(a, b): return a + b"
    },
    {
        "document_id": "doc4",
        "chunk_index": 0,
        "filename": "notes.pdf",
        "relative_path": None,
        "text": "Machine learning uses algorithms to learn patterns from data."
    },
    {
        "document_id": "doc5",
        "chunk_index": 0,
        "filename": "README.md",
        "relative_path": None,
        "text": "AyushAI is a local artificial intelligence assistant."
    }
]


test_cases = [
    ("extract_pdf_text", "doc1", 0),
    ("initialize_db", "doc2", 0),
    ("src/utils.py", "doc3", 0),
    ("Machine learning", "doc4", 0),
    ("extract_docx_text", "doc1", 1),
    ("AyushAI", "doc5", 0)
]


for question, expected_doc, expected_chunk in test_cases:

    results = retrieve_keyword_chunks(
        question,
        chunks,
        n_results=3
    )

    print(f"QUESTION: {question}")

    for result in results:

        print(
            f"FILE: {result['filename']} | "
            f"CHUNK: {result['chunk_index']} | "
            f"SCORE: {result['keyword_score']:.4f}"
        )

    assert results, "No results returned."

    assert results[0]["document_id"] == expected_doc
    assert results[0]["chunk_index"] == expected_chunk

    print("PASSED")
    print("-" * 50)


# Test unrelated query.
assert retrieve_keyword_chunks(
    "xyznonexistentword",
    chunks
) == []

print("Unrelated query test: PASSED")


# Test empty corpus.
assert retrieve_keyword_chunks(
    "Python",
    []
) == []

print("Empty corpus test: PASSED")


# Test empty question.
assert retrieve_keyword_chunks(
    "",
    chunks
) == []

print("Empty question test: PASSED")


# Test result limit.
assert len(
    retrieve_keyword_chunks(
        "extract text",
        chunks,
        n_results=1
    )
) == 1

print("Result limit test: PASSED")


print("\nAll BM25 keyword retrieval tests passed.")