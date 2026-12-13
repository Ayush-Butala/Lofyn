from copy import deepcopy
from unittest.mock import patch

from backend.multi_document import (
    build_multi_document_fallback_answer,
    synthesize_multi_document_findings,
    analyze_multi_documents_comprehensive,
)


passed = 0

QUESTION = "Find repeated questions across all three papers."

MODEL = "qwen2.5:3b"


def check(condition, description):

    global passed

    assert condition, description

    passed += 1

    print("PASSED:", description)


def make_individual_result():

    document_results = [

        {
            "source_id": f"D{i}",
            "document_id": f"doc{i}",
            "source_name": f"Papers/paper{i}.pdf",
            "filename": f"paper{i}.pdf",
            "status": "completed",
            "findings": (
                "Page 1: Explain PageRank.\n"
                f"Page 2: Unique question {i}."
            ),
            "response_complete": True,
        }

        for i in range(1, 4)
    ]

    return {
        "operation": "common_information",

        "document_count": 3,

        "attempted_documents": 3,

        "completed_documents": 3,

        "incomplete_documents": 0,

        "failed_documents": 0,

        "documents_with_findings": 3,

        "all_documents_complete": True,

        "document_completion_percentage": 100.0,

        "estimated_document_tokens": 4000,

        "document_results": document_results,

        "sources": [
            {
                "source_id": item["source_id"],
                "document_id": item["document_id"],
                "source_name": item["source_name"],
            }
            for item in document_results
        ],

        "total_model_calls": 9,

        "total_input_tokens": 3600,

        "total_output_tokens": 900,

        "total_duration_seconds": 30.0,

        "warnings": [],
    }


def mock_generation(**kwargs):

    return {
        "answer": (
            "## Repeated questions\n\n"
            "Explain PageRank — observed in 3/3 "
            "documents [D1], [D2], [D3]."
        ),
        "model": MODEL,
        "done": True,
        "done_reason": "stop",
        "input_tokens": 800,
        "output_tokens": 100,
        "total_duration_seconds": 5.0,
    }


def run_synthesis(individual_result=None, **kwargs):

    if individual_result is None:

        individual_result = make_individual_result()

    return synthesize_multi_document_findings(
        question=QUESTION,
        individual_result=individual_result,
        model=MODEL,
        **kwargs
    )


# --------------------------------------------------
# FALLBACK ANSWER
# --------------------------------------------------

individual_result = make_individual_result()

fallback = build_multi_document_fallback_answer(
    individual_result=individual_result,
    reason="Simulated synthesis failure."
)

check(
    "Simulated synthesis failure." in fallback,
    "Fallback reason preserved"
)

for i in range(1, 4):

    check(
        f"[D{i}]" in fallback,
        f"Fallback preserves source D{i}"
    )

    check(
        f"Unique question {i}." in fallback,
        f"Fallback preserves original findings D{i}"
    )


# --------------------------------------------------
# SUCCESSFUL SYNTHESIS
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_generation
) as generator:

    result = run_synthesis()

    check(
        generator.call_count == 1,
        "Exactly one final synthesis call"
    )

    check(
        result["synthesis_complete"],
        "Synthesis completed"
    )

    check(
        result["generation_complete"],
        "Generation completed"
    )

    check(
        result["response_complete"],
        "Complete response recorded"
    )

    check(
        not result["fallback_used"],
        "Fallback not required"
    )

    check(
        not result["compression_used"],
        "Unnecessary compression avoided"
    )

    check(
        result["total_model_calls"] == 1,
        "Model call metric correct"
    )

    check(
        result["total_input_tokens"] == 800,
        "Input tokens preserved"
    )

    check(
        result["total_output_tokens"] == 100,
        "Output tokens preserved"
    )

    check(
        result["total_duration_seconds"] == 5.0,
        "Generation duration preserved"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic coverage not falsely verified"
    )

    check(
        not result["warnings"],
        "Successful synthesis has no warnings"
    )


# --------------------------------------------------
# PARTIAL DOCUMENT FAILURE
# --------------------------------------------------

partial_result = make_individual_result()

partial_result["document_results"][1].update({
    "status": "analysis_failed",
    "findings": "",
    "response_complete": False,
})

partial_result.update({
    "completed_documents": 2,
    "failed_documents": 1,
    "documents_with_findings": 2,
    "all_documents_complete": False,
    "document_completion_percentage": 66.67,
})


def mock_partial_generation(**kwargs):

    result = mock_generation(**kwargs)

    result["answer"] = (
        "Explain PageRank — observed in "
        "D1 and D3."
    )

    return result


with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_partial_generation
) as generator:

    result = run_synthesis(partial_result)

    check(
        generator.call_count == 1,
        "Partial findings still synthesized"
    )

    check(
        result["generation_complete"],
        "Partial synthesis generation completed"
    )

    check(
        not result["response_complete"],
        "Partial evidence not marked complete"
    )

    check(
        "Evidence limitation" in result["answer"],
        "Evidence limitation appended"
    )

    check(
        "D2 (Papers/paper2.pdf)" in result["answer"],
        "Failed source identified"
    )

    check(
        not result["fallback_used"],
        "Partial evidence does not force fallback"
    )


# --------------------------------------------------
# NO FINDINGS
# --------------------------------------------------

empty_result = make_individual_result()

for document in empty_result["document_results"]:

    document.update({
        "status": "analysis_failed",
        "findings": "",
        "response_complete": False,
    })

empty_result.update({
    "completed_documents": 0,
    "failed_documents": 3,
    "documents_with_findings": 0,
    "all_documents_complete": False,
    "document_completion_percentage": 0.0,
})


with patch(
    "backend.multi_document.generate_document_response"
) as generator:

    result = run_synthesis(empty_result)

    check(
        generator.call_count == 0,
        "No generation without findings"
    )

    check(
        result["fallback_used"],
        "Fallback used without findings"
    )

    check(
        result["done_reason"] == "no_findings",
        "Missing findings reason preserved"
    )

    check(
        not result["response_complete"],
        "Missing findings not marked complete"
    )


# --------------------------------------------------
# FINAL GENERATION FAILURE
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=RuntimeError("Simulated failure")
):

    result = run_synthesis()

    check(
        result["fallback_used"],
        "Generation failure activates fallback"
    )

    check(
        result["done_reason"] == "synthesis_failed",
        "Generation failure reason preserved"
    )

    check(
        "Unique question 1." in result["answer"],
        "Original findings survive generation failure"
    )

    check(
        not result["response_complete"],
        "Failed generation not marked complete"
    )


# --------------------------------------------------
# TRUNCATED GENERATION
# --------------------------------------------------

def mock_truncated_generation(**kwargs):

    result = mock_generation(**kwargs)

    result["done_reason"] = "length"

    return result


with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_truncated_generation
):

    result = run_synthesis()

    check(
        result["fallback_used"],
        "Truncated synthesis activates fallback"
    )

    check(
        result["done_reason"] == "synthesis_incomplete",
        "Truncation reason preserved"
    )

    check(
        not result["generation_complete"],
        "Truncated generation not marked complete"
    )

    check(
        result["total_model_calls"] == 1,
        "Truncated call metrics preserved"
    )


# --------------------------------------------------
# UNRESOLVED CONTEXT OVERFLOW
# --------------------------------------------------

large_result = make_individual_result()

for document in large_result["document_results"]:

    document["findings"] *= 1000


with patch(
    "backend.multi_document.generate_document_response"
) as generator:

    result = run_synthesis(large_result)

    check(
        generator.call_count == 0,
        "Oversized prompts never sent to model"
    )

    check(
        result["fallback_used"],
        "Context overflow activates fallback"
    )

    check(
        result["done_reason"] == "context_overflow",
        "Context overflow reason preserved"
    )

    check(
        not result["response_complete"],
        "Context overflow not marked complete"
    )


# --------------------------------------------------
# COMPRESSION AND FINAL SYNTHESIS
# --------------------------------------------------

compression_result = make_individual_result()

for document in compression_result["document_results"]:

    document["findings"] *= 60


def mock_adaptive_generation(**kwargs):

    system_prompt = kwargs["messages"][0]["content"]

    if "compressing findings from one" in system_prompt:

        user_prompt = kwargs["messages"][1]["content"]

        for i in range(1, 4):

            if f"SOURCE: D{i}\n" in user_prompt:

                return {
                    "answer": (
                        "Page 1: Explain PageRank.\n"
                        f"Page 2: Unique question {i}."
                    ),
                    "done": True,
                    "done_reason": "stop",
                    "input_tokens": 1000,
                    "output_tokens": 40,
                    "total_duration_seconds": 5.0,
                }

        raise AssertionError(
            "Compression source not identified."
        )

    return mock_generation(**kwargs)


with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_adaptive_generation
) as generator:

    result = run_synthesis(compression_result)

    check(
        result["compression_used"],
        "Compression integrated into final synthesis"
    )

    check(
        result["synthesis_complete"],
        "Compressed findings synthesized successfully"
    )

    check(
        result["compression_model_calls"] > 0,
        "Compression model calls recorded"
    )

    check(
        result["synthesis_model_calls"] == 1,
        "Final synthesis call recorded"
    )

    check(
        result["total_model_calls"]
        == generator.call_count,
        "Combined generation metrics correct"
    )

    check(
        result["compression_tokens_saved"] > 0,
        "Compression savings preserved"
    )

    check(
        "Compression limitation" in result["answer"],
        "Compression limitation disclosed"
    )


# --------------------------------------------------
# COMPLETE COMPREHENSIVE PIPELINE
# --------------------------------------------------

documents = [

    {
        "document_id": f"doc{i}",
        "filename": f"paper{i}.pdf",
        "text": "Explain PageRank.",
    }

    for i in range(1, 4)
]


with patch(
    "backend.multi_document.analyze_multi_documents_individually",
    return_value=make_individual_result()
) as analyzer:

    with patch(
        "backend.multi_document.generate_document_response",
        side_effect=mock_generation
    ):

        result = analyze_multi_documents_comprehensive(
            question=QUESTION,
            documents=documents,
            model=MODEL
        )

        check(
            analyzer.call_count == 1,
            "Individual analysis pipeline invoked"
        )

        check(
            result["strategy"] == "comprehensive",
            "Comprehensive strategy preserved"
        )

        check(
            result["analysis_mode"] == "multi_document",
            "Analysis mode preserved"
        )

        check(
            result["document_count"] == 3,
            "Document count preserved"
        )

        check(
            result["processed_documents"] == 3,
            "Processed document count preserved"
        )

        check(
            result["completed_documents"] == 3,
            "Completed document count preserved"
        )

        check(
            result["total_model_calls"] == 10,
            "Individual and synthesis calls aggregated"
        )

        check(
            result["total_input_tokens"] == 4400,
            "Combined input tokens correct"
        )

        check(
            result["total_output_tokens"] == 1000,
            "Combined output tokens correct"
        )

        check(
            result["total_duration_seconds"] == 35.0,
            "Combined duration correct"
        )

        check(
            result["response_complete"],
            "Complete pipeline response recorded"
        )

        check(
            not result["semantic_coverage_verified"],
            "Semantic completeness not falsely claimed"
        )

        check(
            not result["full_document_coverage"],
            "Exhaustive content coverage not falsely claimed"
        )


print("\n" + "=" * 60)

print(
    f"ALL FINAL SYNTHESIS TESTS PASSED: {passed}"
)

print("=" * 60)