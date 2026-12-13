from unittest.mock import patch

from backend.multi_document import (
    allocate_multi_document_evidence_budget,
    select_multi_document_evidence,
    retrieve_multi_document_evidence,
)


passed = 0


def check(condition, description):
    global passed

    assert condition, description

    passed += 1

    print("PASSED:", description)


def expect_value_error(function, description):

    try:
        function()

    except ValueError:
        check(True, description)

    else:
        raise AssertionError(description)


def make_chunk(document_id, index, text):

    return {
        "chunk_id": f"{document_id}_{index}",
        "document_id": document_id,
        "filename": f"{document_id}.txt",
        "chunk_index": index,
        "text": text,
    }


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


# --------------------------------------------------
# TOKEN ALLOCATION
# --------------------------------------------------

allocations = allocate_multi_document_evidence_budget(
    document_count=3,
    available_tokens=2048
)

check(
    allocations == [683, 683, 682],
    "Balanced allocation with remainder"
)

check(
    sum(allocations) == 2048,
    "Entire available budget allocated"
)

check(
    max(allocations) - min(allocations) <= 1,
    "Fair token distribution"
)

check(
    allocate_multi_document_evidence_budget(2, 256)
    == [128, 128],
    "Minimum valid allocation"
)

expect_value_error(
    lambda: allocate_multi_document_evidence_budget(1, 1000),
    "Single document rejected"
)

expect_value_error(
    lambda: allocate_multi_document_evidence_budget(3, 200),
    "Insufficient evidence budget rejected"
)

expect_value_error(
    lambda: allocate_multi_document_evidence_budget(3, 0),
    "Zero token budget rejected"
)

expect_value_error(
    lambda: allocate_multi_document_evidence_budget(3, 1000, 0),
    "Invalid minimum allocation rejected"
)


# --------------------------------------------------
# EVIDENCE SELECTION
# --------------------------------------------------

chunks = [
    make_chunk("doc1", 0, "Revenue was $100 million."),
    make_chunk("doc1", 0, "Revenue was $100 million."),
    make_chunk("doc1", 1, "Revenue was $100 million."),
    make_chunk("doc2", 0, "Unrelated document."),
    make_chunk("doc1", 2, ""),
    make_chunk("doc1", 3, "a" * 10000),
    make_chunk("doc1", 4, "Profit was $20 million."),
]

evidence = select_multi_document_evidence(
    chunks=chunks,
    document_id="doc1",
    token_budget=200
)

check(
    evidence["selected_chunk_count"] == 2,
    "Valid evidence selected"
)

check(
    evidence["duplicate_chunks"] == 2,
    "Duplicate IDs and text removed"
)

check(
    evidence["rejected_chunks"] == 2,
    "Empty and unrelated chunks rejected"
)

check(
    evidence["budget_excluded_chunks"] == 1,
    "Oversized chunk excluded"
)

check(
    evidence["used_tokens"] <= 200,
    "Evidence stays within token budget"
)

check(
    all(
        chunk["document_id"] == "doc1"
        for chunk in evidence["chunks"]
    ),
    "Document isolation preserved"
)

check(
    evidence["chunks"][0]["chunk_id"] == "doc1_0",
    "Retrieval ranking preserved"
)

check(
    evidence["chunks"][1]["chunk_id"] == "doc1_4",
    "Smaller evidence accepted after oversized chunk"
)

expect_value_error(
    lambda: select_multi_document_evidence([], "", 200),
    "Missing document ID rejected"
)

expect_value_error(
    lambda: select_multi_document_evidence([], "doc1", 0),
    "Invalid evidence budget rejected"
)


# --------------------------------------------------
# SUCCESSFUL MULTI-DOCUMENT RETRIEVAL
# --------------------------------------------------

def mock_successful_retrieval(**kwargs):

    document_id = kwargs["allowed_document_ids"][0]

    return [
        make_chunk(
            document_id,
            0,
            f"Revenue information from {document_id}."
        )
    ]


with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=mock_successful_retrieval
) as mock_retrieve:

    result = retrieve_multi_document_evidence(
        question="Compare revenue across all three reports.",
        documents=documents,
        conversation_id=25,
        folder_id="test-folder"
    )

    check(
        mock_retrieve.call_count == 3,
        "Each document searched independently"
    )

    for index, call in enumerate(
        mock_retrieve.call_args_list,
        start=1
    ):

        check(
            call.kwargs["allowed_document_ids"]
            == [f"doc{index}"],
            f"Individual document filter preserved: doc{index}"
        )

        check(
            call.kwargs["conversation_id"] == 25,
            f"Conversation isolation: doc{index}"
        )

        check(
            call.kwargs["folder_id"] == "test-folder",
            f"Folder isolation: doc{index}"
        )

    check(
        result["strategy"] == "targeted_retrieval",
        "Targeted strategy recorded"
    )

    check(
        result["document_count"] == 3,
        "Selected document count preserved"
    )

    check(
        result["attempted_documents"] == 3,
        "All documents attempted"
    )

    check(
        result["documents_with_evidence"] == 3,
        "Evidence retrieved from every document"
    )

    check(
        result["all_documents_have_evidence"],
        "Complete document participation recorded"
    )

    check(
        result["evidence_coverage_percentage"] == 100,
        "Evidence participation percentage correct"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic completeness not falsely claimed"
    )

    check(
        result["used_evidence_tokens"]
        <= result["available_evidence_tokens"],
        "Combined evidence budget respected"
    )

    check(
        not result["warnings"],
        "Successful retrieval has no warnings"
    )

    check(
        [
            source["source_id"]
            for source in result["sources"]
        ] == ["D1", "D2", "D3"],
        "Stable source mapping preserved"
    )


# --------------------------------------------------
# PARTIAL RETRIEVAL FAILURE
# --------------------------------------------------

def mock_partial_retrieval(**kwargs):

    document_id = kwargs["allowed_document_ids"][0]

    if document_id == "doc1":

        return [
            make_chunk("doc1", 0, "Revenue: $100 million.")
        ]

    if document_id == "doc2":

        return []

    raise RuntimeError("Simulated retrieval failure")


with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=mock_partial_retrieval
):

    result = retrieve_multi_document_evidence(
        question="Compare revenue across all three reports.",
        documents=documents,
        conversation_id=25
    )

    check(
        result["documents_with_evidence"] == 1,
        "Successful evidence preserved after failures"
    )

    check(
        result["documents_without_evidence"] == 2,
        "Missing evidence count correct"
    )

    check(
        result["failed_documents"] == 1,
        "Retrieval failure count correct"
    )

    check(
        result["document_results"][1]["status"]
        == "no_evidence",
        "Empty retrieval distinguished from failure"
    )

    check(
        result["document_results"][2]["status"]
        == "retrieval_failed",
        "Retrieval failure status recorded"
    )

    check(
        result["evidence_coverage_percentage"] == 33.33,
        "Partial evidence percentage correct"
    )

    check(
        not result["all_documents_have_evidence"],
        "Incomplete evidence participation recorded"
    )

    check(
        len(result["warnings"]) == 2,
        "Missing evidence and failure warnings generated"
    )


# --------------------------------------------------
# OVERSIZED EVIDENCE
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks",
    side_effect=lambda **kwargs: [
        make_chunk(
            kwargs["allowed_document_ids"][0],
            0,
            "a" * 100000
        )
    ]
):

    result = retrieve_multi_document_evidence(
        question="Compare revenue.",
        documents=documents,
        conversation_id=25
    )

    check(
        result["documents_with_evidence"] == 0,
        "Oversized evidence not silently included"
    )

    check(
        all(
            item["status"] == "budget_excluded"
            for item in result["document_results"]
        ),
        "Budget exclusion distinguished from missing evidence"
    )

    check(
        result["used_evidence_tokens"] == 0,
        "Excluded evidence consumes no evidence tokens"
    )


# --------------------------------------------------
# INVALID REQUESTS
# --------------------------------------------------

with patch(
    "backend.multi_document.retrieve_hybrid_chunks"
) as mock_retrieve:

    expect_value_error(
        lambda: retrieve_multi_document_evidence(
            "", documents, 25
        ),
        "Empty question rejected"
    )

    expect_value_error(
        lambda: retrieve_multi_document_evidence(
            "Compare revenue.", documents[:1], 25
        ),
        "Single document retrieval rejected"
    )

    expect_value_error(
        lambda: retrieve_multi_document_evidence(
            "Compare revenue.",
            [documents[0], documents[0]],
            25
        ),
        "Duplicate document IDs rejected"
    )

    expect_value_error(
        lambda: retrieve_multi_document_evidence(
            "Compare revenue.",
            documents,
            25,
            chunks_per_document=0
        ),
        "Invalid chunk limit rejected"
    )

    check(
        mock_retrieve.call_count == 0,
        "Invalid requests make no retrieval calls"
    )


print("\n" + "=" * 60)

print(
    f"ALL MULTI-DOCUMENT TARGETED TESTS PASSED: {passed}"
)

print("=" * 60)