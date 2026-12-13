from backend.multi_document import (
    MultiDocumentOperation,
    MultiDocumentStrategy,
    estimate_multi_document_tokens,
    requires_comprehensive_analysis,
    plan_multi_document_analysis,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, f"FAILED: {description}"

    passed += 1

    print(f"PASSED: {description}")


def make_documents(count, characters):

    return [
        {
            "document_id": f"doc-{index}",
            "filename": f"document_{index}.txt",
            "relative_path": None,
            "file_type": "txt",
            "text": "a" * characters,
        }
        for index in range(1, count + 1)
    ]


small_documents = make_documents(3, 150)

large_documents = make_documents(3, 6000)

huge_documents = make_documents(5, 30000)


# ---------------------------------------------------------
# 1. TOKEN ESTIMATION
# ---------------------------------------------------------

check(
    estimate_multi_document_tokens(small_documents) > 0,
    "Combined token estimation"
)

check(
    estimate_multi_document_tokens(large_documents)
    > estimate_multi_document_tokens(small_documents),
    "Larger documents require more tokens"
)

check(
    estimate_multi_document_tokens(small_documents)
    > 150,
    "Source attribution overhead included"
)

check(
    estimate_multi_document_tokens([]) == 0,
    "Empty collection token estimation"
)


# ---------------------------------------------------------
# 2. COMPREHENSIVE SCOPE DETECTION
# ---------------------------------------------------------

scope_cases = [

    (
        "Summarize all PDFs",
        MultiDocumentOperation.COMBINED_SUMMARY,
        True,
    ),

    (
        "Find repeated questions",
        MultiDocumentOperation.COMMON_INFORMATION,
        True,
    ),

    (
        "Extract all formulas",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
        True,
    ),

    (
        "Find the revenue figures",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
        False,
    ),

    (
        "Compare the accuracy of these reports",
        MultiDocumentOperation.COMPARISON,
        False,
    ),

    (
        "Compare these documents",
        MultiDocumentOperation.COMPARISON,
        True,
    ),

    (
        "Explain the entire project",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
        True,
    ),

    (
        "Analyze these documents",
        MultiDocumentOperation.GENERAL_ANALYSIS,
        True,
    ),

    (
        "Find the deadline in all PDFs",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
        False,
    ),

    (
        "Extract every definition",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
        True,
    ),
]


for question, operation, expected in scope_cases:

    actual = requires_comprehensive_analysis(
        question,
        operation
    )

    check(
        actual == expected,
        f"Scope detection: {question}"
    )


# ---------------------------------------------------------
# 3. DIRECT COMBINED ANALYSIS
# ---------------------------------------------------------

result = plan_multi_document_analysis(
    "Compare these documents",
    small_documents
)

check(
    result["strategy"]
    == MultiDocumentStrategy.DIRECT_COMBINED.value,
    "Small documents use direct combined analysis"
)

check(
    result["estimated_minimum_model_calls"] == 1,
    "Direct combined analysis requires one model call"
)

check(
    result["document_count"] == 3,
    "Document count recorded"
)

check(
    result["operation"] == "comparison",
    "Operation recorded in plan"
)

check(
    not result["requires_clarification"],
    "Valid direct analysis requires no clarification"
)

check(
    result["estimated_document_tokens"]
    <= result["available_document_tokens"],
    "Direct strategy respects token budget"
)

result = plan_multi_document_analysis(
    "Find repeated questions",
    small_documents
)

check(
    result["strategy"] == "direct_combined",
    "Small comprehensive requests still use direct analysis"
)


# ---------------------------------------------------------
# 4. TARGETED RETRIEVAL
# ---------------------------------------------------------

result = plan_multi_document_analysis(
    "Find the revenue figures in these reports",
    large_documents
)

check(
    result["strategy"] == "targeted_retrieval",
    "Large focused request uses targeted retrieval"
)

check(
    not result["comprehensive_required"],
    "Targeted request does not require exhaustive analysis"
)

check(
    result["estimated_minimum_model_calls"] == 1,
    "Targeted minimum model-call estimate"
)

result = plan_multi_document_analysis(
    "Compare the accuracy of these reports",
    large_documents
)

check(
    result["strategy"] == "targeted_retrieval",
    "Focused comparison uses targeted retrieval"
)


# ---------------------------------------------------------
# 5. COMPREHENSIVE ANALYSIS
# ---------------------------------------------------------

result = plan_multi_document_analysis(
    "Summarize all documents",
    large_documents
)

check(
    result["strategy"] == "comprehensive",
    "Large summary uses comprehensive analysis"
)

check(
    result["comprehensive_required"],
    "Comprehensive requirement recorded"
)

check(
    result["estimated_minimum_model_calls"] == 4,
    "Individual analysis and synthesis call estimate"
)

check(
    result["estimated_document_tokens"]
    > result["available_document_tokens"],
    "Comprehensive documents exceed direct budget"
)

result = plan_multi_document_analysis(
    "Find repeated questions across these documents",
    large_documents
)

check(
    result["strategy"] == "comprehensive",
    "Repeated questions require comprehensive analysis"
)

result = plan_multi_document_analysis(
    "Extract all formulas",
    large_documents
)

check(
    result["strategy"] == "comprehensive",
    "Exhaustive extraction uses comprehensive analysis"
)


# ---------------------------------------------------------
# 6. RESOURCE LIMITS
# ---------------------------------------------------------

result = plan_multi_document_analysis(
    "Summarize all documents",
    make_documents(21, 100)
)

check(
    result["requires_clarification"],
    "Excessive document count requires clarification"
)

check(
    result["strategy"] is None,
    "No strategy selected after count limit"
)

check(
    result["reason"] == "document_count_limit",
    "Document count limit reason recorded"
)

result = plan_multi_document_analysis(
    "Summarize all documents",
    huge_documents
)

check(
    result["requires_clarification"],
    "Excessive comprehensive token count rejected"
)

check(
    result["reason"] == "comprehensive_token_limit",
    "Comprehensive token limit reason recorded"
)

result = plan_multi_document_analysis(
    "Find the revenue figures",
    huge_documents
)

check(
    result["strategy"] == "targeted_retrieval",
    "Large collection can still use targeted retrieval"
)

result = plan_multi_document_analysis(
    "Summarize these documents",
    large_documents,
    max_comprehensive_tokens=1000
)

check(
    result["requires_clarification"],
    "Custom comprehensive limit respected"
)


# ---------------------------------------------------------
# 7. CUSTOM CONTEXT BUDGETS
# ---------------------------------------------------------

result = plan_multi_document_analysis(
    "Compare these documents",
    large_documents,
    context_window=16384
)

check(
    result["strategy"] == "direct_combined",
    "Larger context enables direct analysis"
)

check(
    result["context_window"] == 16384,
    "Custom context window recorded"
)

result = plan_multi_document_analysis(
    "Compare these documents",
    small_documents,
    output_tokens=512
)

check(
    result["output_tokens"] == 512,
    "Custom output budget recorded"
)


# ---------------------------------------------------------
# 8. INVALID INPUTS
# ---------------------------------------------------------

invalid_cases = [

    (
        "",
        small_documents,
        {},
        "Empty question"
    ),

    (
        "Compare documents",
        [],
        {},
        "Empty document collection"
    ),

    (
        "Compare documents",
        small_documents[:1],
        {},
        "Single document collection"
    ),

    (
        "Compare documents",
        small_documents,
        {"context_window": 0},
        "Invalid context window"
    ),

    (
        "Compare documents",
        small_documents,
        {"output_tokens": 0},
        "Invalid output budget"
    ),

    (
        "Compare documents",
        small_documents,
        {"max_documents": 1},
        "Invalid document limit"
    ),

    (
        "Compare documents",
        small_documents,
        {"max_comprehensive_tokens": 0},
        "Invalid comprehensive token limit"
    ),

    (
        "Compare documents",
        [{"text": ""}, {"text": "Valid text"}],
        {},
        "Empty document text"
    ),
]


for question, documents, kwargs, description in invalid_cases:

    try:

        plan_multi_document_analysis(
            question,
            documents,
            **kwargs
        )

    except ValueError:

        check(
            True,
            f"{description} rejected"
        )

    else:

        check(
            False,
            f"{description} accepted"
        )


print("\n" + "=" * 60)

print(
    "ALL MULTI-DOCUMENT PLANNING TESTS PASSED:",
    passed
)

print("=" * 60)