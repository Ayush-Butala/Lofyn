def reciprocal_rank_fusion(
    semantic_results: list[dict],
    keyword_results: list[dict],
    n_results: int = 5,
    k: int = 60,
    semantic_weight: float = 1.0,
    keyword_weight: float = 1.0
) -> list[dict]:

    if k <= 0:
        raise ValueError("RRF constant must be positive.")

    if semantic_weight < 0 or keyword_weight < 0:
        raise ValueError("Retrieval weights cannot be negative.")

    if semantic_weight + keyword_weight == 0:
        raise ValueError("At least one weight must be positive.")

    if n_results <= 0:
        return []

    fused_chunks = {}

    retrieval_results = [
        ("semantic", semantic_results, semantic_weight),
        ("keyword", keyword_results, keyword_weight)
    ]

    for retrieval_type, results, weight in retrieval_results:

        if weight == 0:
            continue

        seen_chunks = set()

        for rank, chunk in enumerate(results, start=1):

            chunk_id = chunk["chunk_id"]

            if chunk_id in seen_chunks:
                continue

            seen_chunks.add(chunk_id)

            if chunk_id not in fused_chunks:
                fused_chunks[chunk_id] = {
                    **chunk,
                    "rrf_score": 0.0,
                    "semantic_rank": None,
                    "keyword_rank": None
                }

            fused_chunk = fused_chunks[chunk_id]

            if "distance" in chunk:
                fused_chunk["distance"] = chunk["distance"]

            if "keyword_score" in chunk:
                fused_chunk["keyword_score"] = chunk["keyword_score"]

            fused_chunk["rrf_score"] += weight / (k + rank)

            fused_chunk[f"{retrieval_type}_rank"] = rank

    ranked_chunks = sorted(
        fused_chunks.values(),
        key=lambda chunk: chunk["rrf_score"],
        reverse=True
    )

    return ranked_chunks[:n_results]