from backend.document_processor import extract_document_text
from backend.chunker import (
    split_text_into_chunks,
    chunk_document
)
from pathlib import Path
import time
import chromadb
import requests
import re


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
# EMBEDDING FUNCTION
# --------------------------------------------------

def get_embedding(text):
    response = requests.post(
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

        batch = texts[start:start + batch_size]

        response = requests.post(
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

        metadatas.append(metadata)

    document_collection.upsert(
        ids=chunk_ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)

def retrieve_relevant_chunks(
    question,
    conversation_id,
    n_results=3,
    distance_threshold=1.1,
    folder_id=None
):
    question_embedding = get_embedding(question)

    where_filter = {
        "conversation_id": conversation_id
    }

    # Restrict retrieval to a specific folder when requested.
    if folder_id is not None:
        where_filter = {
            "$and": [
                {"conversation_id": conversation_id},
                {"folder_id": folder_id}
            ]
        }

    results = document_collection.query(
        query_embeddings=[question_embedding],
        n_results=n_results,
        where=where_filter
    )

    print("RAW DISTANCES:", results["distances"])

    retrieved_chunks = []

    if results["documents"] and results["documents"][0]:

        for document, metadata, distance in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        ):

            if distance > distance_threshold:
                continue

            retrieved_chunks.append({
                "text": document,
                "filename": metadata["filename"],
                "document_id": metadata["document_id"],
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

    # Step 1: Extract text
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

    # Step 2: Create chunks
    chunking_start = time.perf_counter()

    chunks = chunk_document(
    extracted_text,
    file_type
    )

    chunking_time = time.perf_counter() - chunking_start

    if not chunks:
        raise ValueError("Document produced no text chunks.")

    # Step 3: Generate and store embeddings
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

def delete_document_vectors(document_id):
    document_collection.delete(
        where={"document_id": document_id}
    )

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
