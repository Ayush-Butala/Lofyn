
from backend.document_processor import extract_document_text
from backend.chunker import (
    split_text_into_chunks,
    chunk_document
)
from pathlib import Path
from backend.keyword_retrieval import retrieve_keyword_chunks
from backend.rank_fusion import reciprocal_rank_fusion
from backend.chunk_metadata import extract_chunk_metadata
import time
import chromadb
import requests
import re
from backend.operations import check_cancelled, progress, ollama_post


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
VECTOR_DIR = BASE_DIR / "data" / "vector_store"

OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "nomic-embed-text"


# --------------------------------------------------
# CHROMADB INITIALIZATION
# --------------------------------------------------

VECTOR_DIR.mkdir(parents=True, exist_ok=True)

chroma_client = chromadb.PersistentClient(
    path=str(VECTOR_DIR)
)

document_collection = chroma_client.get_or_create_collection(
    name="ayushai_documents",
    metadata={"hnsw:space": "cosine"}
)


# --------------------------------------------------
# EMBEDDING FUNCTIONS
# --------------------------------------------------

def get_embedding(text):
    response = ollama_post(requests.post,
        OLLAMA_EMBED_URL,
        json={
            "model": EMBEDDING_MODEL,
            "input": text
        },
        timeout=120
    )

    response.raise_for_status()

    return response.json()["embeddings"][0]


def get_embeddings(texts, batch_size=16):
    if batch_size <= 0:
        raise ValueError("Batch size must be positive.")

    all_embeddings = []

    total_batches = (
        len(texts) + batch_size - 1
    ) // batch_size

    for start in range(0, len(texts), batch_size):

        progress(f"Embedding batch {start // batch_size + 1}/{total_batches}")
        batch = texts[start:start + batch_size]

        response = ollama_post(requests.post,
            OLLAMA_EMBED_URL,
            json={
                "model": EMBEDDING_MODEL,
                "input": batch
            },
            timeout=180
        )

        response.raise_for_status()

        batch_embeddings = response.json()["embeddings"]

        if len(batch_embeddings) != len(batch):
            raise ValueError(
                "Embedding count does not match input count."
            )

        all_embeddings.extend(batch_embeddings)

        current_batch = start // batch_size + 1

        print(
            f"Embedding batch {current_batch}/{total_batches} "
            f"completed ({len(all_embeddings)}/{len(texts)} chunks)"
        )

    return all_embeddings


# --------------------------------------------------
# DOCUMENT CHUNK STORAGE
# --------------------------------------------------

def store_document_chunks(
    document_id,
    conversation_id,
    filename,
    chunks,
    folder_id=None,
    relative_path=None
):
    if not chunks:
        raise ValueError("No text chunks to store.")

    embeddings = get_embeddings(
        chunks,
        batch_size=16
    )

    chunk_ids = [
        f"{document_id}_{index}"
        for index in range(len(chunks))
    ]

    metadatas = []

    for index in range(len(chunks)):
        check_cancelled()

        metadata = {
            "document_id": document_id,
            "conversation_id": conversation_id,
            "filename": filename,
            "chunk_index": index
        }

        if folder_id is not None:
            metadata["folder_id"] = folder_id

        if relative_path is not None:
            metadata["relative_path"] = relative_path

        # Extract structural information from the chunk.
        metadata.update(
        extract_chunk_metadata(chunks[index])
        )

        metadatas.append(metadata)

    progress("Saving searchable index")
    document_collection.upsert(
        ids=chunk_ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)


# --------------------------------------------------
# SHARED RETRIEVAL FILTER
# --------------------------------------------------

def build_retrieval_filter(
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> dict:
    """Build a shared metadata filter for document retrieval."""

    conditions = [
        {"conversation_id": conversation_id}
    ]

    if folder_id is not None:

        conditions.append({
            "folder_id": folder_id
        })

    if allowed_document_ids is not None:

        if not allowed_document_ids:
            raise ValueError(
                "Allowed document IDs cannot be empty."
            )

        conditions.append({
            "document_id": {
                "$in": allowed_document_ids
            }
        })

    if len(conditions) == 1:
        return conditions[0]

    return {
        "$and": conditions
    }


# --------------------------------------------------
# SEARCHABLE CHUNK RETRIEVAL
# --------------------------------------------------

def get_searchable_chunks(
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve stored chunks for keyword-based searching."""

    if allowed_document_ids == []:
        return []

    where_filter = build_retrieval_filter(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    results = document_collection.get(
        where=where_filter,
        include=["documents", "metadatas"]
    )

    chunks = []

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        if not is_searchable_chunk(document):
            continue

        chunks.append({
            **metadata,
            "chunk_id": chunk_id,
            "text": document,
            "chunk_index": metadata.get("chunk_index"),
            "folder_id": metadata.get("folder_id"),
            "relative_path": metadata.get("relative_path")
        })

    return chunks
# -----------------------------------------------------------------
def is_searchable_chunk(text: str) -> bool:
    """Reject empty chunks and decorative code separators."""

    text = re.sub(
        r"^\[Module code \| Lines \d+-\d+\]\s*",
        "",
        text.strip()
    )

    if not text.strip():
        return False

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    meaningful_lines = [
        line
        for line in lines
        if not re.fullmatch(r"[\s#=\-_*\/]+", line)
    ]

    if not meaningful_lines:
        return False

    # Ignore isolated uppercase section headings.
    if len(meaningful_lines) == 1:
        line = meaningful_lines[0]

        if line.startswith("#"):
            heading = line.lstrip("#").strip()

            if heading.isupper():
                return False

    return True

# --------------------------------------------------
# SEMANTIC RETRIEVAL
# --------------------------------------------------

def retrieve_relevant_chunks(
    question,
    conversation_id,
    n_results=3,
    distance_threshold=1.1,
    folder_id=None,
    allowed_document_ids=None
):
    if allowed_document_ids == []:
        return []

    where_filter = build_retrieval_filter(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    question_embedding = get_embedding(question)

    results = document_collection.query(
        query_embeddings=[question_embedding],
        n_results=n_results,
        where=where_filter
    )

    print("RAW DISTANCES:", results["distances"])

    retrieved_chunks = []

    if results["documents"] and results["documents"][0]:

        for chunk_id, document, metadata, distance in zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        ):

            if distance > distance_threshold:
                continue

            if not is_searchable_chunk(document):
                continue

            retrieved_chunks.append({
                **metadata,
                "chunk_id": chunk_id,
                "text": document,
                "chunk_index": metadata.get("chunk_index"),
                "folder_id": metadata.get("folder_id"),
                "relative_path": metadata.get("relative_path"),
                "distance": distance
            })

    print("ACCEPTED CHUNKS:", len(retrieved_chunks))

    for chunk in retrieved_chunks:

        source = (
            chunk["relative_path"]
            or chunk["filename"]
        )

        print("SOURCE:", source)
        print("DISTANCE:", chunk["distance"])
        print("PREVIEW:", chunk["text"][:150])
        print("-" * 40)

    return retrieved_chunks


# --------------------------------------------------
# HYBRID RETRIEVAL
# --------------------------------------------------

def retrieve_hybrid_chunks(
    question: str,
    conversation_id: int,
    n_results: int = 5,
    distance_threshold: float = 1.1,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve chunks using semantic search, BM25 and RRF."""

    if not question.strip() or n_results <= 0:
        return []

    # Retrieve more candidates before final ranking.
    candidate_count = n_results * 2

    # Step 1: Load searchable document chunks.
    searchable_chunks = get_searchable_chunks(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    if not searchable_chunks:
        return []

    candidate_count = min(
        candidate_count,
        len(searchable_chunks)
    )

    # Step 2: Semantic retrieval.
    semantic_results = retrieve_relevant_chunks(
        question=question,
        conversation_id=conversation_id,
        n_results=candidate_count,
        distance_threshold=distance_threshold,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    # Step 3: Keyword retrieval.
    keyword_results = retrieve_keyword_chunks(
        question=question,
        chunks=searchable_chunks,
        n_results=candidate_count
    )

    # Step 4: Combine both rankings.
    hybrid_results = reciprocal_rank_fusion(
    semantic_results=semantic_results,
    keyword_results=keyword_results,
    n_results=n_results,
    semantic_weight=0.5,
    keyword_weight=0.5
    )

    # Temporary debugging information.
    print("HYBRID RETRIEVAL")
    print("SEMANTIC RESULTS:", len(semantic_results))
    print("KEYWORD RESULTS:", len(keyword_results))
    print("HYBRID RESULTS:", len(hybrid_results))

    for chunk in hybrid_results:

        source = (
            chunk.get("relative_path")
            or chunk["filename"]
        )

        print("SOURCE:", source)
        print("SEMANTIC RANK:", chunk["semantic_rank"])
        print("KEYWORD RANK:", chunk["keyword_rank"])
        print("RRF SCORE:", chunk["rrf_score"])
        print("-" * 40)

    return hybrid_results


# --------------------------------------------------
# DOCUMENT INDEXING
# --------------------------------------------------

def index_document(
    file_path,
    file_type,
    document_id,
    conversation_id,
    filename,
    folder_id=None,
    relative_path=None
):
    total_start = time.perf_counter()

    progress("Extracting text")
    # Step 1: Extract text.
    extraction_start = time.perf_counter()

    extracted_text = extract_document_text(
        file_path,
        file_type
    )

    extraction_time = time.perf_counter() - extraction_start

    if not extracted_text.strip():
        raise ValueError(
            "No readable text found in this document."
        )

    progress("Splitting text into chunks")
    # Step 2: Create chunks.
    chunking_start = time.perf_counter()

    chunks = chunk_document(
        extracted_text,
        file_type
    )

    chunking_time = time.perf_counter() - chunking_start

    if not chunks:
        raise ValueError("Document produced no text chunks.")

    check_cancelled()
    # Step 3: Generate and store embeddings.
    indexing_start = time.perf_counter()

    stored_count = store_document_chunks(
        document_id=document_id,
        conversation_id=conversation_id,
        filename=filename,
        chunks=chunks,
        folder_id=folder_id,
        relative_path=relative_path
    )

    indexing_time = time.perf_counter() - indexing_start
    total_time = time.perf_counter() - total_start

    print("\n--- INDEXING PERFORMANCE ---")
    print(f"File: {filename}")
    print(f"Characters: {len(extracted_text)}")
    print(f"Chunks: {stored_count}")
    print(f"Extraction: {extraction_time:.2f}s")
    print(f"Chunking: {chunking_time:.2f}s")
    print(f"Embedding and storage: {indexing_time:.2f}s")
    print(f"Total time: {total_time:.2f}s")
    print("----------------------------\n")

    return {
        "document_id": document_id,
        "filename": filename,
        "chunks_created": stored_count,
        "characters_extracted": len(extracted_text)
    }


# --------------------------------------------------
# DOCUMENT VECTOR DELETION
# --------------------------------------------------

def delete_document_vectors(document_id):
    document_collection.delete(
        where={"document_id": document_id}
    )


# --------------------------------------------------
# DEVELOPMENT TESTING
# --------------------------------------------------

if __name__ == "__main__":

    from backend.document_processor import extract_txt_text
    from pathlib import Path

    file_path = Path("sample.txt")

    text = extract_txt_text(file_path)

    chunks = split_text_into_chunks(
        text,
        chunk_size=1000,
        chunk_overlap=200
    )

    print("Total characters:", len(text))
    print("Total chunks:", len(chunks))

    for index, chunk in enumerate(chunks, start=1):
        print(f"\nCHUNK {index}")
        print("Length:", len(chunk))
        print("START:")
        print(chunk[:200])
        print("\nEND:")
        print(chunk[-200:])
        print("-" * 50)

def retrieve_page_chunks(
    page_number: int,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve all indexed chunks belonging to an exact page."""

    if page_number <= 0:
        raise ValueError("Page number must be positive.")

    if allowed_document_ids == []:
        return []

    # Preserve existing conversation and document isolation.
    base_filter = build_retrieval_filter(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    conditions = base_filter.get(
        "$and",
        [base_filter]
    )

    where_filter = {
        "$and": [
            *conditions,
            {"section_type": "page"},
            {"page_number": page_number}
        ]
    }

    # Direct metadata lookup without embeddings.
    results = document_collection.get(
        where=where_filter,
        include=["documents", "metadatas"]
    )

    chunks = []

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        chunks.append({
            "chunk_id": chunk_id,
            "text": document,
            **metadata
        })

    # Preserve document reading order.
    chunks.sort(
        key=lambda chunk: (
            chunk["document_id"],
            chunk["chunk_index"]
        )
    )

    return chunks

def retrieve_file_chunks(
    filename: str,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve indexed chunks matching a filename or relative path."""

    if not filename or not filename.strip():
        return []

    if allowed_document_ids == []:
        return []

    # Normalize Windows and Unix-style paths.
    requested_path = filename.strip().replace("\\", "/")

    base_filter = build_retrieval_filter(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    results = document_collection.get(
        where=base_filter,
        include=["documents", "metadatas"]
    )

    chunks = []

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        stored_filename = metadata.get("filename", "")

        stored_path = (
            metadata.get("relative_path") or stored_filename
        ).replace("\\", "/")

        # Match a relative path.
        if "/" in requested_path:

            matches = (
                stored_path == requested_path
                or stored_path.endswith("/" + requested_path)
            )

        # Match an exact filename.
        else:

            matches = stored_filename == requested_path

        if not matches:
            continue

        chunks.append({
            "chunk_id": chunk_id,
            "text": document,
            **metadata
        })

    # Preserve original file reading order.
    chunks.sort(
        key=lambda chunk: (
            chunk["document_id"],
            chunk["chunk_index"]
        )
    )

    return chunks

def retrieve_section_range(
    section_type: str,
    start_number: int,
    end_number: int,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:
    """Retrieve indexed pages, slides or notebook cells in a range."""

    section_fields = {
        "page": "page_number",
        "slide": "slide_number",
        "cell": "cell_number"
    }

    if section_type not in section_fields:
        raise ValueError("Unsupported section type.")

    if start_number <= 0 or end_number <= 0:
        raise ValueError("Section numbers must be positive.")

    if start_number > end_number:
        raise ValueError(
            "Start number cannot exceed end number."
        )

    if allowed_document_ids == []:
        return []

    number_field = section_fields[section_type]

    base_filter = build_retrieval_filter(
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )

    conditions = base_filter.get(
        "$and",
        [base_filter]
    )

    where_filter = {
        "$and": [
            *conditions,
            {"section_type": section_type},
            {
                number_field: {
                    "$gte": start_number
                }
            },
            {
                number_field: {
                    "$lte": end_number
                }
            }
        ]
    }

    results = document_collection.get(
        where=where_filter,
        include=["documents", "metadatas"]
    )

    chunks = []

    for chunk_id, document, metadata in zip(
        results["ids"],
        results["documents"],
        results["metadatas"]
    ):

        chunks.append({
            "chunk_id": chunk_id,
            "text": document,
            **metadata
        })

    chunks.sort(
        key=lambda chunk: (
            chunk["document_id"],
            chunk[number_field],
            chunk["chunk_index"]
        )
    )

    return chunks

def retrieve_page_range(
    start_page: int,
    end_page: int,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:

    return retrieve_section_range(
        section_type="page",
        start_number=start_page,
        end_number=end_page,
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )


def retrieve_slide_chunks(
    slide_number: int,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:

    return retrieve_section_range(
        section_type="slide",
        start_number=slide_number,
        end_number=slide_number,
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )


def retrieve_slide_range(
    start_slide: int,
    end_slide: int,
    conversation_id: int,
    folder_id: str | None = None,
    allowed_document_ids: list[str] | None = None
) -> list[dict]:

    return retrieve_section_range(
        section_type="slide",
        start_number=start_slide,
        end_number=end_slide,
        conversation_id=conversation_id,
        folder_id=folder_id,
        allowed_document_ids=allowed_document_ids
    )