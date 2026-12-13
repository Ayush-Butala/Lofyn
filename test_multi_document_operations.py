from backend.multi_document import (
    MultiDocumentOperation,
    detect_multi_document_operation,
    get_multi_document_operation_instruction,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, f"FAILED: {description}"

    passed += 1

    print(f"PASSED: {description}")


test_cases = [

    # 1. Comparison

    (
        "Compare main.py and utils.py",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "What are the differences between these PDFs?",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "Identify similarities between these reports",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "Contrast these research papers",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "Which document is better?",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "Scrapy vs Beautiful Soup",
        MultiDocumentOperation.COMPARISON,
    ),

    # 2. Common information

    (
        "Find repeated questions across these PDFs",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Identify common topics in these documents",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Find recurring important exam questions",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Extract shared findings from these papers",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Which questions appear in all documents?",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Identify overlapping information",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "What do these documents have in common?",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),

    # 3. Combined summarization

    (
        "Summarize all PDFs",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),
    (
        "Combine these documents into one summary",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),
    (
        "Prepare consolidated study notes",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),
    (
        "Generate notes from these documents",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),
    (
        "Give me an overview of all documents",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),
    (
        "Merge these reports",
        MultiDocumentOperation.COMBINED_SUMMARY,
    ),

    # 4. Relationship analysis

    (
        "Explain how main.py and utils.py work together",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
    (
        "Explain the architecture of this project",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
    (
        "Identify dependencies between these files",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
    (
        "Explain how these modules communicate",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
    (
        "Explain the data flow across these files",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
    (
        "Explain how api.py calls database.py",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),

    # 5. Information extraction

    (
        "Extract all formulas from these PDFs",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
    ),
    (
        "List all definitions in these documents",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
    ),
    (
        "Identify important algorithms in these files",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
    ),
    (
        "Find the revenue figures in these reports",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
    ),
    (
        "Collect numerical values from these files",
        MultiDocumentOperation.INFORMATION_EXTRACTION,
    ),

    # 6. General analysis

    (
        "Analyze these documents",
        MultiDocumentOperation.GENERAL_ANALYSIS,
    ),
    (
        "Review all uploaded files",
        MultiDocumentOperation.GENERAL_ANALYSIS,
    ),
    (
        "Read these papers",
        MultiDocumentOperation.GENERAL_ANALYSIS,
    ),

    # 7. Normalization and priority

    (
        "COMPARE ALL PDFS",
        MultiDocumentOperation.COMPARISON,
    ),
    (
        "Find   repeated   questions",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Compare common topics across these papers",
        MultiDocumentOperation.COMMON_INFORMATION,
    ),
    (
        "Identify dependencies between these modules",
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS,
    ),
]


# Test operation classification.

for question, expected_operation in test_cases:

    actual_operation = detect_multi_document_operation(
        question
    )

    check(
        actual_operation == expected_operation,
        f"{question} -> {expected_operation.value}"
    )


# Test operation instructions.

for operation in MultiDocumentOperation:

    instruction = (
        get_multi_document_operation_instruction(
            operation
        )
    )

    check(
        isinstance(instruction, str)
        and bool(instruction.strip()),
        f"Instructions available for {operation.value}"
    )


# Ensure instructions are operation-specific.

all_instructions = {

    get_multi_document_operation_instruction(operation)

    for operation in MultiDocumentOperation
}

check(
    len(all_instructions)
    == len(MultiDocumentOperation),
    "All operations have distinct instructions"
)


# Test invalid questions.

for invalid_question in ["", "   ", None]:

    try:

        detect_multi_document_operation(
            invalid_question
        )

    except ValueError:

        check(
            True,
            f"Invalid question rejected: {invalid_question!r}"
        )

    else:

        check(
            False,
            f"Invalid question accepted: {invalid_question!r}"
        )


# Test unsupported operation.

try:

    get_multi_document_operation_instruction(
        "unsupported_operation"
    )

except ValueError:

    check(
        True,
        "Unsupported operation rejected"
    )

else:

    check(
        False,
        "Unsupported operation accepted"
    )


expected_tests = (
    len(test_cases)
    + len(MultiDocumentOperation)
    + 1
    + 3
    + 1
)

assert passed == expected_tests


print("\n" + "=" * 60)

print(
    "ALL MULTI-DOCUMENT OPERATION TESTS PASSED:",
    f"{passed}/{expected_tests}"
)

print("=" * 60)