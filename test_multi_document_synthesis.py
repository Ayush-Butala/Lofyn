from backend.multi_document import (
    MultiDocumentOperation,
    build_multi_document_source_manifest,
    prepare_multi_document_findings,
    build_multi_document_synthesis_messages,
    calculate_multi_document_synthesis_budget,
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


QUESTION = "Find repeated questions across all papers."


individual_result = {

    "document_count": 3,

    "document_results": [

        {
            "source_id": "D1",
            "document_id": "doc1",
            "source_name": "Papers/paper1.pdf",
            "status": "completed",
            "findings": (
                "Page 1: Explain PageRank.\n"
                "Page 2: Explain web crawlers."
            ),
        },

        {
            "source_id": "D2",
            "document_id": "doc2",
            "source_name": "Papers/paper2.pdf",
            "status": "analysis_failed",
            "findings": "",
        },

        {
            "source_id": "D3",
            "document_id": "doc3",
            "source_name": "Papers/paper3.pdf",
            "status": "incomplete",
            "findings": (
                "Page 1: Explain PageRank.\n"
                "Page 2: Define precision."
            ),
        },
    ],
}


# --------------------------------------------------
# SOURCE MANIFEST
# --------------------------------------------------

manifest = build_multi_document_source_manifest(
    individual_result
)

for index in range(1, 4):

    check(
        f"[D{index}]" in manifest,
        f"Source retained in manifest: D{index}"
    )

check(
    "analysis_failed" in manifest,
    "Failed source status preserved"
)

check(
    "incomplete" in manifest,
    "Incomplete source status preserved"
)

check(
    "Papers/paper1.pdf" in manifest,
    "Original source path preserved"
)


# --------------------------------------------------
# FINDINGS PREPARATION
# --------------------------------------------------

findings = prepare_multi_document_findings(
    individual_result
)

check(
    len(findings) == 2,
    "Only usable findings selected"
)

check(
    findings[0]["source_id"] == "D1",
    "Completed source retained"
)

check(
    findings[1]["source_id"] == "D3",
    "Incomplete source retained"
)

check(
    findings[1]["status"] == "incomplete",
    "Incomplete status preserved"
)

check(
    "Page 1: Explain PageRank." in findings[0]["text"],
    "Original question wording preserved"
)

check(
    findings[0]["estimated_tokens"] > 0,
    "Findings token count calculated"
)

check(
    findings[0]["compression_level"] == 0,
    "Initial compression level correct"
)

check(
    findings[0]["compression_complete"],
    "Initial compression status correct"
)


# --------------------------------------------------
# SYNTHESIS PROMPT
# --------------------------------------------------

messages = build_multi_document_synthesis_messages(
    question=QUESTION,
    individual_result=individual_result,
    findings=findings,
    operation=MultiDocumentOperation.COMMON_INFORMATION
)

prompt = messages[1]["content"]

check(
    len(messages) == 2,
    "System and user messages generated"
)

check(
    messages[0]["role"] == "system",
    "System message role correct"
)

check(
    messages[1]["role"] == "user",
    "User message role correct"
)

check(
    QUESTION in prompt,
    "Original request preserved"
)

check(
    "common_information" in prompt,
    "Synthesis operation preserved"
)

check(
    "Count distinct source documents" in prompt,
    "Distinct document frequency instruction included"
)

check(
    "BEGIN FINDINGS D1" in prompt,
    "First findings boundary preserved"
)

check(
    "BEGIN FINDINGS D3" in prompt,
    "Incomplete findings boundary preserved"
)

check(
    "BEGIN FINDINGS D2" not in prompt,
    "Failed source does not supply evidence"
)

check(
    "[D2]" in prompt,
    "Failed source remains visible in manifest"
)

check(
    "SOURCES WITHOUT SUPPLIED FINDINGS: D2" in prompt,
    "Missing findings explicitly identified"
)

check(
    "Page 2: Define precision." in prompt,
    "Unique information preserved"
)

check(
    "Analysis status: incomplete" in prompt,
    "Incomplete findings clearly labeled"
)


# --------------------------------------------------
# ALL SUPPORTED OPERATIONS
# --------------------------------------------------

for operation in MultiDocumentOperation:

    operation_messages = (
        build_multi_document_synthesis_messages(
            question=QUESTION,
            individual_result=individual_result,
            findings=findings,
            operation=operation
        )
    )

    check(
        operation.value
        in operation_messages[1]["content"],
        f"Synthesis supports: {operation.value}"
    )


# --------------------------------------------------
# CONTEXT BUDGET
# --------------------------------------------------

budget = calculate_multi_document_synthesis_budget(
    messages
)

check(
    budget["fits_context"],
    "Small synthesis prompt fits context"
)

check(
    budget["overflow_tokens"] == 0,
    "Valid prompt has no overflow"
)

check(
    budget["remaining_input_tokens"] >= 0,
    "Remaining context calculated"
)

check(
    budget["required_tokens"] == (
        budget["estimated_input_tokens"]
        + budget["output_tokens"]
        + budget["safety_margin"]
    ),
    "Complete token reservation calculated"
)

large_messages = [
    {
        "role": "system",
        "content": "System instructions.",
    },
    {
        "role": "user",
        "content": "a" * 100000,
    },
]

large_budget = (
    calculate_multi_document_synthesis_budget(
        large_messages
    )
)

check(
    not large_budget["fits_context"],
    "Oversized synthesis prompt detected"
)

check(
    large_budget["overflow_tokens"] > 0,
    "Overflow amount calculated"
)


# --------------------------------------------------
# INVALID INPUTS
# --------------------------------------------------

expect_value_error(
    lambda: build_multi_document_synthesis_messages(
        question="",
        individual_result=individual_result,
        findings=findings,
        operation=MultiDocumentOperation.COMMON_INFORMATION
    ),
    "Empty question rejected"
)

expect_value_error(
    lambda: build_multi_document_synthesis_messages(
        question=QUESTION,
        individual_result=individual_result,
        findings=[],
        operation=MultiDocumentOperation.COMMON_INFORMATION
    ),
    "Empty findings rejected"
)

expect_value_error(
    lambda: build_multi_document_synthesis_messages(
        question=QUESTION,
        individual_result=individual_result,
        findings=[
            {
                **findings[0],
                "source_id": "D99",
            }
        ],
        operation=MultiDocumentOperation.COMMON_INFORMATION
    ),
    "Unknown source rejected"
)

expect_value_error(
    lambda: build_multi_document_synthesis_messages(
        question=QUESTION,
        individual_result=individual_result,
        findings=[findings[0], findings[0]],
        operation=MultiDocumentOperation.COMMON_INFORMATION
    ),
    "Duplicate source findings rejected"
)

expect_value_error(
    lambda: build_multi_document_synthesis_messages(
        question=QUESTION,
        individual_result=individual_result,
        findings=[
            {
                **findings[0],
                "document_id": "wrong-document",
            }
        ],
        operation=MultiDocumentOperation.COMMON_INFORMATION
    ),
    "Mismatched document identity rejected"
)

expect_value_error(
    lambda: calculate_multi_document_synthesis_budget(
        []
    ),
    "Empty messages rejected"
)

expect_value_error(
    lambda: calculate_multi_document_synthesis_budget(
        messages,
        context_window=0
    ),
    "Invalid context window rejected"
)

expect_value_error(
    lambda: calculate_multi_document_synthesis_budget(
        messages,
        context_window=512,
        output_tokens=512
    ),
    "Insufficient synthesis budget rejected"
)


print("\n" + "=" * 60)

print(
    f"ALL SYNTHESIS PREPARATION TESTS PASSED: {passed}"
)

print("=" * 60)