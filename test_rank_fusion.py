from backend.rank_fusion import reciprocal_rank_fusion


semantic_results = [
    {
        "chunk_id": "B",
        "text": "Chunk B",
        "distance": 0.2
    },
    {
        "chunk_id": "A",
        "text": "Chunk A",
        "distance": 0.3
    },
    {
        "chunk_id": "C",
        "text": "Chunk C",
        "distance": 0.4
    }
]


keyword_results = [
    {
        "chunk_id": "A",
        "text": "Chunk A",
        "keyword_score": 8.5
    },
    {
        "chunk_id": "D",
        "text": "Chunk D",
        "keyword_score": 6.2
    },
    {
        "chunk_id": "B",
        "text": "Chunk B",
        "keyword_score": 4.1
    }
]


results = reciprocal_rank_fusion(
    semantic_results,
    keyword_results,
    n_results=5
)


print("COMBINED RANKING")
print("-" * 50)

for result in results:

    print("CHUNK:", result["chunk_id"])
    print("SEMANTIC RANK:", result["semantic_rank"])
    print("KEYWORD RANK:", result["keyword_rank"])
    print("RRF SCORE:", result["rrf_score"])
    print("-" * 30)


# Test 1: Correct combined ranking.

assert [chunk["chunk_id"] for chunk in results] == [
    "A", "B", "D", "C"
]

print("Test 1 - Combined ranking: PASSED")


# Test 2: No duplicate chunks.

assert len(results) == 4

print("Test 2 - Deduplication: PASSED")


# Test 3: Preserve original scores.

assert results[0]["distance"] == 0.3
assert results[0]["keyword_score"] == 8.5

print("Test 3 - Score preservation: PASSED")


# Test 4: Semantic-only retrieval.

semantic_only = reciprocal_rank_fusion(
    semantic_results,
    []
)

assert semantic_only[0]["chunk_id"] == "B"

print("Test 4 - Semantic only: PASSED")


# Test 5: Keyword-only retrieval.

keyword_only = reciprocal_rank_fusion(
    [],
    keyword_results
)

assert keyword_only[0]["chunk_id"] == "A"

print("Test 5 - Keyword only: PASSED")


# Test 6: Empty results.

assert reciprocal_rank_fusion([], []) == []

print("Test 6 - Empty results: PASSED")


# Test 7: Result limit.

assert len(
    reciprocal_rank_fusion(
        semantic_results,
        keyword_results,
        n_results=2
    )
) == 2

print("Test 7 - Result limit: PASSED")


# Test 8: Duplicate within a single ranking.

duplicate_results = reciprocal_rank_fusion(
    [semantic_results[0], semantic_results[0]],
    []
)

assert len(duplicate_results) == 1
assert duplicate_results[0]["rrf_score"] == 1 / 61

print("Test 8 - Duplicate contribution: PASSED")


print("\nAll RRF tests passed successfully.")