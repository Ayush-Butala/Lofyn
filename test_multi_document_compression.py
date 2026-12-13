from unittest.mock import patch

from backend.multi_document import (
    MultiDocumentOperation,
    prepare_multi_document_findings,
    build_multi_document_compression_messages,
    compress_multi_document_finding,
    fit_multi_document_findings_to_context,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, description

    passed += 1

    print("PASSED:", description)


QUESTION = (
    "Find repeated questions across all documents."
)

MODEL = "qwen2.5:3b"

OPERATION = MultiDocumentOperation.COMMON_INFORMATION


def make_individual_result(repetitions):

    return {
        "document_count": 3,

        "document_results": [

            {
                "source_id": f"D{i}",

                "document_id": f"doc{i}",

                "source_name": f"Papers/paper{i}.pdf",

                "status": "completed",

                "findings": (
                    "Page 1: Explain PageRank. "
                    "Page 2: Explain web crawlers. "
                ) * repetitions,
            }

            for i in range(1, 4)
        ],
    }


small_result = make_individual_result(1)

large_result = make_individual_result(60)

large_findings = prepare_multi_document_findings(
    large_result
)

finding = large_findings[0]


def mock_generation(**kwargs):

    return {
        "answer": (
            "Page 1: Explain PageRank.\n"
            "Page 2: Explain web crawlers."
        ),
        "done": True,
        "done_reason": "stop",
        "input_tokens": 1000,
        "output_tokens": 40,
        "total_duration_seconds": 5.0,
    }


# --------------------------------------------------
# COMPRESSION PROMPT
# --------------------------------------------------

messages = build_multi_document_compression_messages(
    question=QUESTION,
    finding=finding,
    operation=OPERATION,
    target_tokens=256
)

prompt = messages[1]["content"]

check(
    len(messages) == 2,
    "System and user messages generated"
)

check(
    QUESTION in prompt,
    "Original request preserved"
)

check(
    "SOURCE: D1" in prompt,
    "Source identity preserved"
)

check(
    "Papers/paper1.pdf" in prompt,
    "Source path preserved"
)

check(
    "TARGET OUTPUT TOKENS: 256" in prompt,
    "Compression target preserved"
)

check(
    "BEGIN FINDINGS D1" in prompt,
    "Source boundary preserved"
)

check(
    finding["text"] in prompt,
    "Original findings supplied"
)


# --------------------------------------------------
# SUCCESSFUL COMPRESSION
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_generation
) as generator:

    result = compress_multi_document_finding(
        question=QUESTION,
        finding=finding,
        operation=OPERATION,
        model=MODEL
    )

    check(
        generator.call_count == 1,
        "Exactly one compression call"
    )

    check(
        result["compression_attempted"],
        "Compression attempt recorded"
    )

    check(
        result["compression_applied"],
        "Successful compression applied"
    )

    check(
        result["tokens_saved"] > 0,
        "Findings token count reduced"
    )

    check(
        result["finding"]["source_id"] == "D1",
        "Source identity unchanged"
    )

    check(
        result["finding"]["document_id"] == "doc1",
        "Document identity unchanged"
    )

    check(
        result["finding"]["source_name"]
        == finding["source_name"],
        "Source path unchanged"
    )

    check(
        result["finding"]["compression_level"] == 1,
        "Compression level incremented"
    )

    check(
        result["finding"]["compression_complete"],
        "Normal compression completion recorded"
    )

    check(
        finding["compression_level"] == 0,
        "Original findings not mutated"
    )

    check(
        result["total_model_calls"] == 1,
        "Compression call metric correct"
    )

    check(
        result["total_input_tokens"] == 1000,
        "Input token metric preserved"
    )

    check(
        result["total_output_tokens"] == 40,
        "Output token metric preserved"
    )


# --------------------------------------------------
# SMALL FINDINGS DO NOT REQUIRE COMPRESSION
# --------------------------------------------------

small_finding = prepare_multi_document_findings(
    small_result
)[0]

with patch(
    "backend.multi_document.generate_document_response"
) as generator:

    result = compress_multi_document_finding(
        question=QUESTION,
        finding=small_finding,
        operation=OPERATION,
        model=MODEL
    )

    check(
        generator.call_count == 0,
        "Small findings make no generation calls"
    )

    check(
        not result["compression_applied"],
        "Small findings retained"
    )

    check(
        result["finding"]["text"]
        == small_finding["text"],
        "Original small findings preserved"
    )


# --------------------------------------------------
# TRUNCATED COMPRESSION
# --------------------------------------------------

def mock_truncated_generation(**kwargs):

    result = mock_generation(**kwargs)

    result["done_reason"] = "length"

    return result


with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_truncated_generation
):

    result = compress_multi_document_finding(
        question=QUESTION,
        finding=finding,
        operation=OPERATION,
        model=MODEL
    )

    check(
        not result["compression_applied"],
        "Truncated compression rejected"
    )

    check(
        result["finding"]["text"] == finding["text"],
        "Original findings retained after truncation"
    )

    check(
        bool(result["warnings"]),
        "Truncation warning recorded"
    )


# --------------------------------------------------
# FAILED COMPRESSION
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=RuntimeError("Simulated failure")
):

    result = compress_multi_document_finding(
        question=QUESTION,
        finding=finding,
        operation=OPERATION,
        model=MODEL
    )

    check(
        result["compression_attempted"],
        "Failed attempt recorded"
    )

    check(
        not result["compression_applied"],
        "Failed compression not applied"
    )

    check(
        result["finding"]["text"] == finding["text"],
        "Original findings retained after failure"
    )

    check(
        bool(result["warnings"]),
        "Compression failure warning recorded"
    )


# --------------------------------------------------
# DIRECT SYNTHESIS WITHOUT COMPRESSION
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response"
) as generator:

    result = fit_multi_document_findings_to_context(
        question=QUESTION,
        individual_result=small_result,
        operation=OPERATION,
        model=MODEL
    )

    check(
        result["fits_context"],
        "Small synthesis fits context"
    )

    check(
        generator.call_count == 0,
        "No unnecessary compression calls"
    )

    check(
        not result["compression_used"],
        "Compression not used for small synthesis"
    )

    check(
        result["tokens_saved"] == 0,
        "No artificial token savings"
    )


# --------------------------------------------------
# ADAPTIVE COMPRESSION
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_generation
) as generator:

    result = fit_multi_document_findings_to_context(
        question=QUESTION,
        individual_result=large_result,
        operation=OPERATION,
        model=MODEL
    )

    check(
        result["fits_context"],
        "Adaptive compression fits synthesis context"
    )

    check(
        result["compression_used"],
        "Adaptive compression used"
    )

    check(
        result["tokens_saved"] > 0,
        "Combined findings reduced"
    )

    check(
        result["reduction_percentage"] > 0,
        "Reduction percentage calculated"
    )

    check(
        len(result["findings"]) == 3,
        "All source findings retained"
    )

    check(
        {
            item["source_id"]
            for item in result["findings"]
        } == {"D1", "D2", "D3"},
        "All source identities preserved"
    )

    check(
        generator.call_count
        == result["total_model_calls"],
        "Compression call metrics aggregated"
    )

    check(
        result["total_input_tokens"]
        == generator.call_count * 1000,
        "Input token metrics aggregated"
    )

    check(
        result["total_output_tokens"]
        == generator.call_count * 40,
        "Output token metrics aggregated"
    )

    check(
        result["total_duration_seconds"]
        == generator.call_count * 5.0,
        "Duration metrics aggregated"
    )

    check(
        result["budget"]["overflow_tokens"] == 0,
        "Final prompt has no overflow"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic completeness not falsely claimed"
    )


# --------------------------------------------------
# ALL COMPRESSION ATTEMPTS FAIL
# --------------------------------------------------

with patch(
    "backend.multi_document.generate_document_response",
    side_effect=RuntimeError("Simulated failure")
) as generator:

    result = fit_multi_document_findings_to_context(
        question=QUESTION,
        individual_result=large_result,
        operation=OPERATION,
        model=MODEL
    )

    check(
        not result["fits_context"],
        "Unresolved context overflow reported"
    )

    check(
        generator.call_count <= 3,
        "Failed sources not retried indefinitely"
    )

    check(
        len(result["findings"]) == 3,
        "Original sources retained after failures"
    )

    check(
        result["tokens_saved"] == 0,
        "No false compression savings"
    )

    check(
        bool(result["warnings"]),
        "Unresolved compression warnings returned"
    )


# --------------------------------------------------
# COMPRESSION DOES NOT REDUCE SIZE
# --------------------------------------------------

def mock_ineffective_generation(**kwargs):

    result = mock_generation(**kwargs)

    result["answer"] = finding["text"]

    return result


with patch(
    "backend.multi_document.generate_document_response",
    side_effect=mock_ineffective_generation
):

    result = compress_multi_document_finding(
        question=QUESTION,
        finding=finding,
        operation=OPERATION,
        model=MODEL
    )

    check(
        not result["compression_applied"],
        "Non-shrinking compression rejected"
    )

    check(
        result["tokens_saved"] == 0,
        "Non-shrinking result saves no tokens"
    )


print("\n" + "=" * 60)

print(
    f"ALL COMPRESSION TESTS PASSED: {passed}"
)

print("=" * 60)