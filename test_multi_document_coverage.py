import json

from copy import deepcopy

from backend.multi_document import (
    build_multi_document_coverage,
    validate_multi_document_citations,
    build_multi_document_public_metadata,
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


sources = [

    {
        "source_id": f"D{i}",

        "document_id": f"doc{i}",

        "filename": f"paper{i}.pdf",

        "relative_path": f"Papers/paper{i}.pdf",

        "source_name": f"Papers/paper{i}.pdf",

        "file_type": "pdf",
    }

    for i in range(1, 4)
]


base_result = {
    "analysis_mode": "multi_document",
    "operation": "comparison",
    "document_count": 3,
    "sources": sources,
    "answer": "Supported findings [D1], [D2], [D3].",
    "done": True,
    "done_reason": "stop",
    "response_complete": True,
    "total_model_calls": 1,
    "total_input_tokens": 800,
    "total_output_tokens": 100,
    "total_duration_seconds": 5.0,
    "warnings": [],
}


# --------------------------------------------------
# DIRECT COMBINED COVERAGE
# --------------------------------------------------

direct_result = {
    **base_result,
    "strategy": "direct_combined",
    "processed_documents": 3,
}

coverage = build_multi_document_coverage(
    direct_result
)

check(
    coverage["selected_documents"] == 3,
    "Direct document count correct"
)

check(
    coverage["contributing_documents"] == 3,
    "All direct inputs contributed"
)

check(
    coverage["contribution_percentage"] == 100,
    "Direct contribution percentage correct"
)

check(
    coverage["response_complete"],
    "Direct response complete"
)

check(
    not coverage["semantic_coverage_verified"],
    "Semantic coverage not falsely verified"
)

check(
    not coverage["full_document_coverage"],
    "Exhaustive coverage not falsely claimed"
)


# --------------------------------------------------
# TARGETED RETRIEVAL COVERAGE
# --------------------------------------------------

targeted_result = {
    **base_result,

    "strategy": "targeted_retrieval",

    "attempted_documents": 3,

    "documents_with_evidence": 2,

    "failed_documents": 0,

    "generation_complete": True,

    "response_complete": False,

    "document_evidence": [

        {
            "source_id": "D1",
            "document_id": "doc1",
            "status": "evidence_available",
            "selected_chunk_count": 2,
            "used_tokens": 200,
            "chunks": ["PRIVATE RAW CHUNK"],
        },

        {
            "source_id": "D2",
            "document_id": "doc2",
            "status": "no_evidence",
        },

        {
            "source_id": "D3",
            "document_id": "doc3",
            "status": "evidence_available",
            "selected_chunk_count": 1,
            "used_tokens": 100,
        },
    ],
}


coverage = build_multi_document_coverage(
    targeted_result
)

check(
    coverage["coverage_type"] == "retrieved_evidence",
    "Targeted coverage type correct"
)

check(
    coverage["contributing_documents"] == 2,
    "Targeted contributing count correct"
)

check(
    coverage["non_contributing_documents"] == 1,
    "Missing evidence count correct"
)

check(
    coverage["contribution_percentage"] == 66.67,
    "Targeted contribution percentage correct"
)

check(
    coverage["completed_documents"] is None,
    "Targeted retrieval not treated as full analysis"
)

check(
    coverage["generation_complete"],
    "Generation completion preserved"
)

check(
    not coverage["response_complete"],
    "Partial evidence not marked complete"
)

check(
    bool(coverage["warnings"]),
    "Partial coverage warnings generated"
)


# --------------------------------------------------
# COMPREHENSIVE COVERAGE
# --------------------------------------------------

comprehensive_result = {
    **base_result,

    "strategy": "comprehensive",

    "attempted_documents": 3,

    "documents_with_findings": 3,

    "completed_documents": 3,

    "failed_documents": 0,

    "generation_complete": True,

    "compression_used": True,

    "document_results": [

        {
            **source,

            "status": "completed",

            "findings": "PRIVATE INDIVIDUAL FINDINGS",

            "analysis_mode": "map_reduce",

            "response_complete": True,
        }

        for source in sources
    ],
}


coverage = build_multi_document_coverage(
    comprehensive_result
)

check(
    coverage["completed_documents"] == 3,
    "Comprehensive completion count correct"
)

check(
    coverage["all_documents_contributed"],
    "All comprehensive sources contributed"
)

check(
    coverage["compression_used"],
    "Compression status preserved"
)

check(
    coverage["response_complete"],
    "Comprehensive response complete"
)


# --------------------------------------------------
# INCOMPLETE AND FALLBACK COVERAGE
# --------------------------------------------------

incomplete_result = {
    **comprehensive_result,
    "completed_documents": 2,
}

coverage = build_multi_document_coverage(
    incomplete_result
)

check(
    not coverage["response_complete"],
    "Incomplete individual analysis detected"
)

fallback_result = {
    **comprehensive_result,
    "fallback_used": True,
}

coverage = build_multi_document_coverage(
    fallback_result
)

check(
    not coverage["response_complete"],
    "Fallback not marked complete"
)

check(
    coverage["fallback_used"],
    "Fallback status preserved"
)


# --------------------------------------------------
# CITATION VALIDATION
# --------------------------------------------------

citations = validate_multi_document_citations(
    answer="Findings [D1], [D2, D3].",
    sources=sources
)

check(
    citations["cited_source_ids"]
    == ["D1", "D2", "D3"],
    "Individual and grouped citations recognized"
)

check(
    citations["citation_identifiers_valid"],
    "Valid citation identifiers accepted"
)

check(
    citations["has_evidence_citations"],
    "Evidence citations detected"
)

check(
    not citations["citation_semantics_verified"],
    "Citation accuracy not falsely verified"
)

citations = validate_multi_document_citations(
    answer="Findings [D1], [D99].",
    sources=sources
)

check(
    citations["unknown_source_ids"] == ["D99"],
    "Unknown citation detected"
)

check(
    not citations["citation_identifiers_valid"],
    "Unknown citation invalidates identifier check"
)

check(
    bool(citations["warnings"]),
    "Unknown citation warning generated"
)

citations = validate_multi_document_citations(
    answer="Findings [D1], [D2].",
    sources=sources,
    available_source_ids=["D1", "D3"]
)

check(
    citations["unavailable_source_ids"] == ["D2"],
    "Unavailable evidence reference detected"
)

check(
    citations["uncited_source_ids"] == ["D3"],
    "Uncited available source recorded"
)

citations = validate_multi_document_citations(
    answer="An answer without citations.",
    sources=sources
)

check(
    not citations["has_evidence_citations"],
    "Missing citations detected"
)

check(
    bool(citations["warnings"]),
    "Missing citation warning generated"
)

citations = validate_multi_document_citations(
    answer="Findings [d1; d2].",
    sources=sources
)

check(
    citations["cited_source_ids"] == ["D1", "D2"],
    "Case-insensitive citations recognized"
)


# --------------------------------------------------
# PUBLIC METADATA
# --------------------------------------------------

for original_result in [
    direct_result,
    targeted_result,
    comprehensive_result
]:

    original_copy = deepcopy(
        original_result
    )

    metadata = build_multi_document_public_metadata(
        original_result
    )

    serialized = json.dumps(metadata)

    check(
        metadata["strategy"]
        == original_result["strategy"],
        "Public strategy preserved"
    )

    check(
        len(metadata["sources"]) == 3,
        "Public source manifest preserved"
    )

    check(
        "coverage" in metadata,
        "Unified coverage included"
    )

    check(
        "citations" in metadata,
        "Citation validation included"
    )

    check(
        "PRIVATE RAW CHUNK" not in serialized,
        "Raw chunks excluded from metadata"
    )

    check(
        "PRIVATE INDIVIDUAL FINDINGS" not in serialized,
        "Individual findings excluded from metadata"
    )

    check(
        "answer" not in metadata,
        "Answer not duplicated in metadata"
    )

    check(
        original_result == original_copy,
        "Original result not mutated"
    )

    check(
        metadata["total_model_calls"] == 1,
        "Execution metrics preserved"
    )


metadata = build_multi_document_public_metadata(
    targeted_result
)

check(
    not metadata["sources"][1]["information_available"],
    "Missing source availability preserved"
)

check(
    metadata["document_statuses"][1]["status"]
    == "no_evidence",
    "Missing evidence status preserved"
)


# --------------------------------------------------
# INVALID INPUTS
# --------------------------------------------------

expect_value_error(
    lambda: build_multi_document_coverage({
        **direct_result,
        "document_count": 1,
    }),
    "Invalid document count rejected"
)

expect_value_error(
    lambda: build_multi_document_coverage({
        **targeted_result,
        "documents_with_evidence": 4,
    }),
    "Impossible contribution count rejected"
)

expect_value_error(
    lambda: build_multi_document_coverage({
        **targeted_result,
        "attempted_documents": 4,
    }),
    "Impossible attempted count rejected"
)

expect_value_error(
    lambda: build_multi_document_coverage({
        **comprehensive_result,
        "completed_documents": 4,
    }),
    "Impossible completed count rejected"
)

expect_value_error(
    lambda: validate_multi_document_citations(
        answer="Findings [D1].",
        sources=sources,
        available_source_ids=["D99"]
    ),
    "Unknown available source rejected"
)


print("\n" + "=" * 60)

print(
    f"ALL MULTI-DOCUMENT COVERAGE TESTS PASSED: {passed}"
)

print("=" * 60)