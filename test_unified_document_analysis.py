from unittest.mock import patch

from backend.document_analyzer import (
    build_document_coverage,
    analyze_document,
)


passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


small_document = {
    "document_id": "small-document",
    "filename": "utils.py",
    "relative_path": None,
    "file_type": "py",
    "text": "def add(a, b):\n    return a + b",
}


large_document = {
    "document_id": "large-document",
    "filename": "notes.pdf",
    "relative_path": None,
    "file_type": "pdf",
    "text": "Detailed document information. " * 1000,
}


question = "Summarize this document"


# ----------------------------------------
# COVERAGE TESTS
# ----------------------------------------

coverage = build_document_coverage(
    8, 8, 8, True
)

check(
    "Complete processing percentage",
    coverage["processing_percentage"] == 100
)

check(
    "Complete response percentage",
    coverage["completion_percentage"] == 100
)

check(
    "Complete analysis status",
    coverage["response_complete"]
)

check(
    "Complete analysis has no warnings",
    not coverage["warnings"]
)

check(
    "Semantic coverage not falsely guaranteed",
    not coverage["semantic_coverage_verified"]
)


coverage = build_document_coverage(
    8, 8, 5, False
)

check(
    "All batches processed",
    coverage["processing_percentage"] == 100
)

check(
    "Partial completion calculated",
    coverage["completion_percentage"] == 62.5
)

check(
    "Incomplete batches counted",
    coverage["incomplete_batches"] == 3
)

check(
    "Incomplete analysis reported",
    not coverage["response_complete"]
)

check(
    "Incomplete analysis warnings generated",
    bool(coverage["warnings"])
)


coverage = build_document_coverage(
    8, 6, 5, False
)

check(
    "Failed processing percentage calculated",
    coverage["processing_percentage"] == 75
)


coverage = build_document_coverage(
    0, 0, 0, False
)

check(
    "Empty coverage handled",
    coverage["processing_percentage"] == 0
    and coverage["completion_percentage"] == 0
)

try:

    build_document_coverage(
        5, 6, 7, True
    )

    raise AssertionError(
        "Invalid coverage accepted."
    )

except ValueError:

    check(
        "Invalid coverage counts rejected",
        True
    )


# ----------------------------------------
# DIRECT ANALYSIS
# ----------------------------------------

direct_response = {
    "answer": "This function adds two values.",
    "analysis_mode": "direct",
    "document_id": "small-document",
    "response_complete": True,
    "processed_batches": 1,
    "input_tokens": 100,
    "output_tokens": 50,
    "total_duration_seconds": 2.0,
}


with patch(
    "backend.document_analyzer.analyze_document_direct",
    return_value=direct_response,
) as direct_mock, patch(
    "backend.document_analyzer.analyze_document_map"
) as map_mock:

    result = analyze_document(
        question,
        small_document,
        "test-model",
    )

    check(
        "Small document selects direct analysis",
        result["analysis_mode"] == "direct"
    )

    check(
        "Direct analysis called once",
        direct_mock.call_count == 1
    )

    check(
        "Map analysis not called for small document",
        map_mock.call_count == 0
    )

    check(
        "Direct answer preserved",
        result["answer"] == direct_response["answer"]
    )

    check(
        "Direct coverage complete",
        result["coverage"]["response_complete"]
    )

    check(
        "Direct model call count",
        result["total_model_calls"] == 1
    )

    check(
        "Direct token metrics preserved",
        result["total_input_tokens"] == 100
        and result["total_output_tokens"] == 50
    )


# ----------------------------------------
# MAP-REDUCE ANALYSIS
# ----------------------------------------

map_response = {
    "total_batches": 8,
    "processed_batches": 8,
    "completed_batches": 8,
    "all_batches_complete": True,
    "total_model_calls": 10,
    "total_attempt_input_tokens": 8000,
    "total_attempt_output_tokens": 4000,
    "total_attempt_duration_seconds": 100.0,
    "retried_batches": 1,
    "recovered_batches": 1,
}


reduce_response = {
    "answer": "Complete document summary.",
    "analysis_mode": "map_reduce",
    "response_complete": True,
    "intermediate_reduction_complete": True,
    "final_response_complete": True,
    "reduce_model_calls": 4,
    "reduce_input_tokens": 3000,
    "reduce_output_tokens": 1000,
    "reduce_duration_seconds": 40.0,
}


with patch(
    "backend.document_analyzer.analyze_document_map",
    return_value=map_response,
) as map_mock, patch(
    "backend.document_analyzer.analyze_document_reduce",
    return_value=reduce_response,
) as reduce_mock, patch(
    "backend.document_analyzer.analyze_document_direct"
) as direct_mock:

    result = analyze_document(
        question,
        large_document,
        "test-model",
    )

    check(
        "Large document selects map-reduce",
        result["analysis_mode"] == "map_reduce"
    )

    check(
        "Map analysis called",
        map_mock.call_count == 1
    )

    check(
        "Reduce analysis called",
        reduce_mock.call_count == 1
    )

    check(
        "Direct analysis skipped",
        direct_mock.call_count == 0
    )

    check(
        "Map result passed to reduce stage",
        reduce_mock.call_args.kwargs["map_result"]
        == map_response
    )

    check(
        "Combined model call count",
        result["total_model_calls"] == 14
    )

    check(
        "Combined input token count",
        result["total_input_tokens"] == 11000
    )

    check(
        "Combined output token count",
        result["total_output_tokens"] == 5000
    )

    check(
        "Combined duration",
        result["total_duration_seconds"] == 140.0
    )

    check(
        "Retry metrics preserved",
        result["retried_batches"] == 1
        and result["recovered_batches"] == 1
    )

    check(
        "Complete map-reduce coverage",
        result["coverage"]["response_complete"]
    )


# ----------------------------------------
# INCOMPLETE ANALYSIS
# ----------------------------------------

partial_map = {
    **map_response,
    "completed_batches": 5,
    "all_batches_complete": False,
}


partial_reduce = {
    **reduce_response,
    "response_complete": False,
    "intermediate_reduction_complete": False,
    "final_response_complete": False,
}


with patch(
    "backend.document_analyzer.analyze_document_map",
    return_value=partial_map,
), patch(
    "backend.document_analyzer.analyze_document_reduce",
    return_value=partial_reduce,
):

    result = analyze_document(
        question,
        large_document,
        "test-model",
    )

    check(
        "Partial map coverage preserved",
        result["coverage"]["completion_percentage"]
        == 62.5
    )

    check(
        "Incomplete pipeline reported",
        not result["coverage"]["response_complete"]
    )

    check(
        "Intermediate reduction warning included",
        any(
            "intermediate synthesis" in warning
            for warning in result["coverage"]["warnings"]
        )
    )

    check(
        "Final truncation warning included",
        any(
            "final response" in warning
            for warning in result["coverage"]["warnings"]
        )
    )


# ----------------------------------------
# INPUT VALIDATION
# ----------------------------------------

invalid_inputs = [
    (
        "",
        small_document,
        "test-model",
        "Empty question rejected",
    ),
    (
        question,
        small_document,
        "",
        "Empty model rejected",
    ),
    (
        question,
        {**small_document, "text": ""},
        "test-model",
        "Empty document rejected",
    ),
]


for q, doc, model, label in invalid_inputs:

    try:

        analyze_document(
            q,
            doc,
            model
        )

        raise AssertionError(
            f"FAILED: {label}"
        )

    except ValueError:

        check(label, True)


# ----------------------------------------
# FINAL RESULTS
# ----------------------------------------

print("\n" + "=" * 60)

print(
    f"ALL UNIFIED DOCUMENT ANALYSIS TESTS PASSED: "
    f"{passed}/38"
)

print("=" * 60)