from backend.rag import retrieve_hybrid_chunks


CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"


test_cases = [
    "utils.py",
    "Where is the add function defined?",
    "How does main.py use the add function?",
    "What is the purpose of this project?",
    "How does addition work?"
]


for question in test_cases:

    print("\nQUESTION:", question)
    print("=" * 60)

    results = retrieve_hybrid_chunks(
        question=question,
        conversation_id=CONVERSATION_ID,
        folder_id=FOLDER_ID,
        n_results=3
    )

    assert results, "No results returned."

    # Verify no duplicate chunks.
    chunk_ids = [
        chunk["chunk_id"]
        for chunk in results
    ]

    assert len(chunk_ids) == len(set(chunk_ids))

    # Verify folder isolation.
    assert all(
        chunk["folder_id"] == FOLDER_ID
        for chunk in results
    )

    # Verify descending RRF scores.
    scores = [
        chunk["rrf_score"]
        for chunk in results
    ]

    assert scores == sorted(scores, reverse=True)

    print("\nFINAL RANKING:")

    for rank, chunk in enumerate(results, start=1):

        print(
            f"{rank}. {chunk['relative_path']} | "
            f"RRF: {chunk['rrf_score']:.6f}"
        )

    print("PASSED")
    print("=" * 60)


# Test empty conversation.

assert retrieve_hybrid_chunks(
    question="Python",
    conversation_id=-999
) == []

print("\nEmpty conversation test: PASSED")


# Test result limit.

assert len(
    retrieve_hybrid_chunks(
        question="add function",
        conversation_id=CONVERSATION_ID,
        folder_id=FOLDER_ID,
        n_results=1
    )
) == 1

print("Result limit test: PASSED")


print("\nAll hybrid retrieval integration tests passed.")