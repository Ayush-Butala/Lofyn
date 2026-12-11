from backend.rag import (
    retrieve_relevant_chunks,
    retrieve_hybrid_chunks
)

from time import perf_counter


test_cases = [
    # Python document tests
    (23, "extract_pdf_text"),
    (23, "extract_xlsx_text"),
    (23, "What file formats are supported?"),
    (23, "How does the document extraction dispatcher work?"),
    (23, "Does this code support OCR?"),

    # Academic PDF tests
    (24, "Explain the basic PageRank algorithm."),
    (24, "What is the structure of the web?"),
    (24, "Differentiate between Scrapy and Beautiful Soup."),
    (24, "Explain evaluation of web search."),
    (24, "What are the components of a web crawler?"),

    # Unrelated question tests
    (23, "What is the capital of Japan?"),
    (24, "Who invented the telephone?")
]


def display_results(results):

    if not results:
        print("No relevant chunks returned.")
        return

    for rank, chunk in enumerate(results, start=1):

        source = (
            chunk.get("relative_path")
            or chunk["filename"]
        )

        print(f"\nRank: {rank}")
        print("Source:", source)
        print("Chunk index:", chunk.get("chunk_index"))

        if "distance" in chunk:
            print("Distance:", round(chunk["distance"], 6))

        if "keyword_score" in chunk:
            print(
                "Keyword score:",
                round(chunk["keyword_score"], 6)
            )

        if "rrf_score" in chunk:
            print(
                "RRF score:",
                round(chunk["rrf_score"], 6)
            )

        print("Preview:")
        print(chunk["text"][:400])
        print("-" * 40)


for conversation_id, question in test_cases:

    print("\n" + "=" * 70)
    print("CONVERSATION:", conversation_id)
    print("QUESTION:", question)
    print("=" * 70)

    # Semantic retrieval
    start = perf_counter()

    semantic_results = retrieve_relevant_chunks(
        question=question,
        conversation_id=conversation_id,
        n_results=3
    )

    semantic_time = perf_counter() - start

    # Hybrid retrieval
    start = perf_counter()

    hybrid_results = retrieve_hybrid_chunks(
        question=question,
        conversation_id=conversation_id,
        n_results=3
    )

    hybrid_time = perf_counter() - start

    print("\n--- SEMANTIC RETRIEVAL ---")
    display_results(semantic_results)

    print("\n--- HYBRID RETRIEVAL ---")
    display_results(hybrid_results)

    print("\n--- PERFORMANCE ---")
    print(f"Semantic time: {semantic_time:.3f}s")
    print(f"Hybrid time: {hybrid_time:.3f}s")

    print("=" * 70)


print("\nRetrieval comparison completed.")