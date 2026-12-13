from unittest.mock import patch

from backend.multi_document import (
    MultiDocumentOperation,
    build_multi_document_targeted_messages,
    analyze_multi_documents_targeted,
)


passed = 0


def check(condition, description):
    global passed
    assert condition, description
    passed += 1
    print("PASSED:", description)


documents = [
    {
        "document_id": f"doc{i}",
        "filename": f"report{i}.txt",
        "relative_path": f"Reports/report{i}.txt",
        "file_type": "txt",
        "text": "Financial report content. " * 500,
    }
    for i in range(1, 4)
]


QUESTION = "Compare revenue across all three reports."

MODEL = "qwen2.5:3b"


def mock_retrieval(**kwargs):

    document_id = kwargs["allowed_document_ids"][0]

    revenue = {
        "doc1": 100,
        "doc2": 150,
        "doc3": 200,
    }[document_id]

    return [
        {
            "chunk_id": f"{document_id}_0",
            "document_id": document_id,
            "text": f"Revenue was ${revenue} million.",
        }
    ]


def mock_generation(done_reason="stop"):

    return {
        "answer": (
            "Revenue was $100 million [D1], "
            "$150 million [D2], "
            "and $200 million [D3]."
        ),
        "model": MODEL,
        "done": True,
        "done_reason": done_reason,
        "input_tokens": 450,
        "output_tokens": 80,
        "total_duration_seconds": 5.0,
    }


def run_analysis(**kwargs):

    arguments = {
        "question": QUESTION,
        "documents": documents,
        "model": MODEL,
        "conversation_id": 25,
        "folder_id": "test-folder",
    }

    arguments.update(kwargs)

    return analyze_multi_documents_targeted(
        **arguments
    )


# --------------------------------------------------
# SUCCESSFUL GENERATION
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=mock_retrieval
) as retrieval, patch(
    "backend.multi_document.generate_document_response",
    return_value=mock_generation()
) as generation:

    result = run_analysis()

    check(
        retrieval.call_count == 3,
        "Every selected document searched"
    )

    check(
        generation.call_count == 1,
        "Exactly one generation call"
    )

    messages = generation.call_args.kwargs["messages"]

    prompt = messages[1]["content"]

    check(
        len(messages) == 2,
        "System and user messages generated"
    )

    check(
        QUESTION in prompt,
        "Original question preserved"
    )

    check(
        "comparison" in prompt,
        "Operation included in prompt"
    )

    for index, revenue in enumerate(
        [100, 150, 200],
        start=1
    ):

        check(
            f"BEGIN SOURCE D{index}" in prompt,
            f"Source boundary preserved: D{index}"
        )

        check(
            f"${revenue} million" in prompt,
            f"Evidence preserved: D{index}"
        )

    check(
        result["strategy"] == "targeted_retrieval",
        "Targeted strategy recorded"
    )

    check(
        result["analysis_mode"] == "multi_document",
        "Multi-document analysis mode recorded"
    )

    check(
        result["documents_with_evidence"] == 3,
        "All evidence sources recorded"
    )

    check(
        result["processed_documents"] == 3,
        "Processed document count correct"
    )

    check(
        result["generation_complete"],
        "Normal generation completion recorded"
    )

    check(
        result["response_complete"],
        "Complete evidence participation recorded"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic coverage not falsely verified"
    )

    check(
        not result["full_document_coverage"],
        "Full-document coverage not falsely claimed"
    )

    check(
        result["total_model_calls"] == 1,
        "Model-call metric correct"
    )

    check(
        result["total_input_tokens"] == 450,
        "Input token metric preserved"
    )

    check(
        result["total_output_tokens"] == 80,
        "Output token metric preserved"
    )

    check(
        result["total_duration_seconds"] == 5.0,
        "Duration metric preserved"
    )

    check(
        len(result["document_evidence"]) == 3,
        "Per-document evidence metadata preserved"
    )

    check(
        not result["warnings"],
        "Successful generation has no warnings"
    )


# --------------------------------------------------
# PARTIAL EVIDENCE
# --------------------------------------------------

def partial_retrieval(**kwargs):

    document_id = kwargs["allowed_document_ids"][0]

    if document_id == "doc2":
        return []

    return mock_retrieval(**kwargs)


with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=partial_retrieval
), patch(
    "backend.multi_document.generate_document_response",
    return_value={
        **mock_generation(),
        "answer": (
            "Revenue was $100 million [D1] "
            "and $200 million [D3]."
        ),
    }
) as generation:

    result = run_analysis()

    prompt = generation.call_args.kwargs[
        "messages"
    ][1]["content"]

    check(
        generation.call_count == 1,
        "Partial evidence still supports generation"
    )

    check(
        "BEGIN SOURCE D2" in prompt,
        "Missing source remains visible"
    )

    check(
        "no_evidence" in prompt,
        "Missing evidence status included"
    )

    check(
        result["documents_with_evidence"] == 2,
        "Partial evidence count correct"
    )

    check(
        result["evidence_coverage_percentage"] == 66.67,
        "Partial evidence percentage correct"
    )

    check(
        result["generation_complete"],
        "Generation completed normally"
    )

    check(
        not result["response_complete"],
        "Partial analysis not marked complete"
    )

    check(
        "Evidence limitation:" in result["answer"],
        "Deterministic limitation notice appended"
    )

    check(
        "D2 (Reports/report2.txt)" in result["answer"],
        "Missing source explicitly identified"
    )


# --------------------------------------------------
# NO EVIDENCE
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    return_value=[]
), patch(
    "backend.multi_document.generate_document_response"
) as generation:

    result = run_analysis()

    check(
        generation.call_count == 0,
        "No generation without evidence"
    )

    check(
        result["total_model_calls"] == 0,
        "Zero model calls recorded"
    )

    check(
        result["done_reason"] == "no_evidence",
        "No-evidence completion reason recorded"
    )

    check(
        not result["response_complete"],
        "No-evidence analysis marked incomplete"
    )

    check(
        result["documents_without_evidence"] == 3,
        "All missing sources recorded"
    )

    check(
        bool(result["answer"]),
        "Helpful fallback response returned"
    )


# --------------------------------------------------
# TRUNCATED GENERATION
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=mock_retrieval
), patch(
    "backend.multi_document.generate_document_response",
    return_value=mock_generation("length")
):

    result = run_analysis()

    check(
        not result["generation_complete"],
        "Truncated generation detected"
    )

    check(
        not result["response_complete"],
        "Truncated response marked incomplete"
    )

    check(
        bool(result["warnings"]),
        "Truncation warning generated"
    )


# --------------------------------------------------
# INVALID REQUESTS
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks"
) as retrieval, patch(
    "backend.multi_document.generate_document_response"
) as generation:

    invalid_requests = [
        {"model": ""},
        {"question": ""},
        {"question": "Summarize all three documents."},
        {"documents": documents[:1]},
        {"documents": [documents[0], documents[0]]},
    ]

    for arguments in invalid_requests:

        try:
            run_analysis(**arguments)

        except ValueError:
            check(
                True,
                f"Invalid request rejected: "
                f"{list(arguments.keys())}"
            )

        else:
            raise AssertionError(
                "Invalid request was accepted."
            )

    check(
        retrieval.call_count == 0,
        "Invalid requests make no retrieval calls"
    )

    check(
        generation.call_count == 0,
        "Invalid requests make no generation calls"
    )


# --------------------------------------------------
# FINAL PROMPT BUDGET VALIDATION
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=mock_retrieval
), patch(
    "backend.multi_document.build_multi_document_targeted_messages",
    return_value=[
        {
            "role": "system",
            "content": "System instructions."
        },
        {
            "role": "user",
            "content": "a" * 100000
        },
    ]
), patch(
    "backend.multi_document.generate_document_response"
) as generation:

    try:
        run_analysis()

    except ValueError:
        check(
            True,
            "Oversized final prompt rejected"
        )

    else:
        raise AssertionError(
            "Oversized prompt was accepted."
        )

    check(
        generation.call_count == 0,
        "Oversized prompt makes no generation calls"
    )


print("\n" + "=" * 60)

print(
    f"ALL TARGETED GENERATION TESTS PASSED: {passed}"
)

print("=" * 60)