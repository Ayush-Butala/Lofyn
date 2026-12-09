from backend.document_processor import extract_document_text
from pathlib import Path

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




def split_text_into_chunks(
    text,
    chunk_size=1000,
    chunk_overlap=200
):
    text = text.strip()

    if not text:
        return []

    if chunk_overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be smaller than chunk size."
        )

    # Split text into paragraphs
    paragraphs = [
        p.strip()
        for p in re.split(r"\n\s*\n", text)
        if p.strip()
    ]

    # Split oversized paragraphs into sentences
    sentences = []

    for paragraph in paragraphs:
        if len(paragraph) <= chunk_size:
            sentences.append(paragraph)
        else:
            parts = re.split(r"(?<=[.!?])\s+", paragraph)
            sentences.extend(part.strip() for part in parts if part.strip())

    chunks = []
    current_chunk = []
    current_length = 0

    for sentence in sentences:
        sentence_length = len(sentence)

        if sentence_length > chunk_size:
            # Handle exceptionally long sentences
            if current_chunk:
                chunks.append("\n".join(current_chunk))
                current_chunk = []
                current_length = 0

            for start in range(0, sentence_length, chunk_size - chunk_overlap):
                chunks.append(sentence[start:start + chunk_size].strip())

            continue

        if current_length + sentence_length + 1 <= chunk_size:
            current_chunk.append(sentence)
            current_length += sentence_length + 1

        else:
            chunks.append("\n".join(current_chunk))

            # Keep previous sentences as overlap
            overlap = []
            overlap_length = 0

            for previous in reversed(current_chunk):
                if overlap_length + len(previous) > chunk_overlap:
                    break

                overlap.insert(0, previous)
                overlap_length += len(previous)

            current_chunk = overlap + [sentence]
            current_length = sum(len(item) + 1 for item in current_chunk)

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    return chunks


def store_document_chunks(
    document_id,
    conversation_id,
    filename,
    chunks
):
    if not chunks:
        raise ValueError("No text chunks to store.")

    embeddings = [
        get_embedding(chunk)
        for chunk in chunks
    ]

    chunk_ids = [
        f"{document_id}_{index}"
        for index in range(len(chunks))
    ]

    metadatas = [
        {
            "document_id": document_id,
            "conversation_id": conversation_id,
            "filename": filename,
            "chunk_index": index
        }
        for index in range(len(chunks))
    ]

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
    distance_threshold=0.9
):
    question_embedding = get_embedding(question)

    results = document_collection.query(
        query_embeddings=[question_embedding],
        n_results=n_results,
        where={
            "conversation_id": conversation_id
        }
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
                "distance": distance
            })

    return retrieved_chunks

def index_document(
    file_path,
    file_type,
    document_id,
    conversation_id,
    filename
):
    # Step 1: Extract document text
    extracted_text = extract_document_text(
        file_path,
        file_type
    )

    if not extracted_text.strip():
        raise ValueError(
            "No readable text found in this document."
        )

    # Step 2: Split extracted text into chunks
    chunks = split_text_into_chunks(extracted_text)

    if not chunks:
        raise ValueError("Document produced no text chunks.")

    # Step 3: Generate embeddings and store chunks
    stored_count = store_document_chunks(
        document_id=document_id,
        conversation_id=conversation_id,
        filename=filename,
        chunks=chunks
    )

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
