from unittest.mock import patch

from backend.multi_document import (
    MultiDocumentOperation,
    build_multi_document_sources,
    build_individual_document_question,
    analyze_multi_documents_individually,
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
        "filename": f"paper{i}.txt",
        "relative_path": f"Papers/paper{i}.txt",
        "file_type": "txt",
        "text": (
            "Explain machine learning. "
            "Define supervised learning. "
            "Explain decision trees. "
        ) * 50,
    }
    for i in range(1, 4)
]


QUESTION = (
    "Find repeated questions across "
    "all three documents."
)

MODEL = "qwen2.5:3b"


def mock_analysis(**kwargs):

    document = kwargs["document"]

    return {
        "answer": (
            f"Findings from {document['filename']}:\n"
            "- Explain machine learning.\n"
            "- Define supervised learning."
        ),
        "analysis_mode": "map_reduce",
        "response_complete": True,
        "total_model_calls": 3,
        "total_input_tokens": 1200,
        "total_output_tokens": 300,
        "total_duration_seconds": 10.0,
        "warnings": [],
    }


def run_analysis(**kwargs):

    arguments = {
        "question": QUESTION,
        "documents": documents,
        "model": MODEL,
    }

    arguments.update(kwargs)

    return analyze_multi_documents_individually(
        **arguments
    )


# --------------------------------------------------
# INDIVIDUAL QUESTION CONSTRUCTION
# --------------------------------------------------

sources = build_multi_document_sources(documents)

for operation in MultiDocumentOperation:

    prompt = build_individual_document_question(
        question=QUESTION,
        operation=operation,
        source=sources[0]
    )

    check(
        QUESTION in prompt,
        f"Original question preserved: {operation.value}"
    )

    check(
        "CURRENT SOURCE: D1" in prompt,
        f"Source identifier preserved: {operation.value}"
    )

    check(
        "Papers/paper1.txt" in prompt,
        f"Source path preserved: {operation.value}"
    )

    check(
        "Analyze only the current document" in prompt,
        f"Individual scope preserved: {operation.value}"
    )


# --------------------------------------------------
# SUCCESSFUL COMPREHENSIVE ANALYSIS
# --------------------------------------------------

with patch(
    "backend.multi_document.analyze_document",
    side_effect=mock_analysis
) as analyzer:

    result = run_analysis()

    check(
        analyzer.call_count == 3,
        "Every document analyzed independently"
    )

    for index, call in enumerate(
        analyzer.call_args_list,
        start=1
    ):

        check(
            call.kwargs["document"]["document_id"]
            == f"doc{index}",
            f"Correct document supplied: doc{index}"
        )

        check(
            f"CURRENT SOURCE: D{index}"
            in call.kwargs["question"],
            f"Correct source question: D{index}"
        )

    check(
        result["strategy"] == "comprehensive",
        "Comprehensive strategy recorded"
    )

    check(
        result["operation"] == "common_information",
        "Correct operation detected"
    )

    check(
        result["document_count"] == 3,
        "Document count preserved"
    )

    check(
        result["attempted_documents"] == 3,
        "All documents attempted"
    )

    check(
        result["completed_documents"] == 3,
        "All documents completed"
    )

    check(
        result["documents_with_findings"] == 3,
        "Findings preserved from all documents"
    )

    check(
        result["failed_documents"] == 0,
        "No failed documents"
    )

    check(
        result["incomplete_documents"] == 0,
        "No incomplete documents"
    )

    check(
        result["all_documents_complete"],
        "Complete processing recorded"
    )

    check(
        result["document_completion_percentage"] == 100,
        "Completion percentage correct"
    )

    check(
        result["total_model_calls"] == 9,
        "Model calls aggregated correctly"
    )

    check(
        result["total_input_tokens"] == 3600,
        "Input tokens aggregated correctly"
    )

    check(
        result["total_output_tokens"] == 900,
        "Output tokens aggregated correctly"
    )

    check(
        result["total_duration_seconds"] == 30.0,
        "Duration aggregated correctly"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic completeness not falsely verified"
    )

    check(
        not result["warnings"],
        "Successful analysis has no warnings"
    )


# --------------------------------------------------
# PARTIAL FAILURE
# --------------------------------------------------

def mock_partial_analysis(**kwargs):

    document_id = kwargs["document"]["document_id"]

    if document_id == "doc2":

        raise RuntimeError(
            "Simulated document analysis failure"
        )

    result = mock_analysis(**kwargs)

    if document_id == "doc3":

        result["response_complete"] = False

        result["warnings"] = [
            "One analysis batch was incomplete."
        ]

    return result


with patch(
    "backend.multi_document.analyze_document",
    side_effect=mock_partial_analysis
) as analyzer:

    result = run_analysis()

    check(
        analyzer.call_count == 3,
        "Processing continues after document failure"
    )

    check(
        result["completed_documents"] == 1,
        "Completed document count correct"
    )

    check(
        result["incomplete_documents"] == 1,
        "Incomplete document count correct"
    )

    check(
        result["failed_documents"] == 1,
        "Failed document count correct"
    )

    check(
        result["documents_with_findings"] == 2,
        "Partial findings preserved"
    )

    check(
        result["document_results"][1]["status"]
        == "analysis_failed",
        "Failure status recorded"
    )

    check(
        result["document_results"][2]["status"]
        == "incomplete",
        "Incomplete status recorded"
    )

    check(
        not result["all_documents_complete"],
        "Partial processing not marked complete"
    )

    check(
        result["document_completion_percentage"]
        == 33.33,
        "Partial completion percentage correct"
    )

    check(
        result["total_model_calls"] == 6,
        "Reported successful-call metrics preserved"
    )

    check(
        len(result["warnings"]) == 3,
        "Failure and incomplete warnings preserved"
    )


# --------------------------------------------------
# ALL DOCUMENTS FAIL
# --------------------------------------------------

with patch(
    "backend.multi_document.analyze_document",
    side_effect=RuntimeError("Simulated failure")
):

    result = run_analysis()

    check(
        result["failed_documents"] == 3,
        "All failures recorded"
    )

    check(
        result["documents_with_findings"] == 0,
        "No findings correctly recorded"
    )

    check(
        result["document_completion_percentage"] == 0,
        "Zero completion percentage correct"
    )

    check(
        not result["all_documents_complete"],
        "Failed collection not marked complete"
    )


# --------------------------------------------------
# INVALID REQUESTS
# --------------------------------------------------

with patch(
    "backend.multi_document.analyze_document"
) as analyzer:

    invalid_requests = [
        {"question": ""},
        {"model": ""},
        {"documents": []},
        {"documents": documents[:1]},
        {"documents": [documents[0], documents[0]]},
        {"question": "Find the revenue figures."},
        {
            "documents": [
                {
                    **documents[0],
                    "text": ""
                },
                documents[1],
            ]
        },
        {
            "documents": [
                {
                    **documents[0],
                    "text": "a" * 100000
                },
                documents[1],
            ]
        },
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
        analyzer.call_count == 0,
        "Invalid requests make no analysis calls"
    )


print("\n" + "=" * 60)

print(
    f"ALL COMPREHENSIVE ANALYSIS TESTS PASSED: {passed}"
)

print("=" * 60)