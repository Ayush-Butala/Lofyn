from backend.database import get_documents

from backend.full_document import (
    estimate_tokens,
    calculate_document_budget,
    select_document_analysis_mode,
    resolve_full_document,
    load_full_document,
)


passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


def check_error(name, function):

    try:
        function()

    except ValueError:
        check(name, True)

    else:
        check(name, False)


# ----------------------------------------
# TOKEN ESTIMATION
# ----------------------------------------

check(
    "Empty text",
    estimate_tokens("") == 0
)

check(
    "Single character",
    estimate_tokens("a") == 1
)

check(
    "English token estimation",
    estimate_tokens("a" * 300) == 100
)

check(
    "Unicode token estimation",
    estimate_tokens("你好世界") == 3
)

check(
    "Emoji token estimation",
    estimate_tokens("😀" * 10) == 10
)


# ----------------------------------------
# TOKEN BUDGET
# ----------------------------------------

budget = calculate_document_budget(
    "Summarize this PDF"
)

print("\nDEFAULT TOKEN BUDGET")
print("=" * 50)

for key, value in budget.items():
    print(f"{key}: {value}")

print()

check(
    "Default context window",
    budget["context_window"] == 4096
)

check(
    "Default output budget",
    budget["output_tokens"] == 1024
)

check(
    "Default document budget",
    budget["document_tokens"] == 2304
)

check(
    "Total allocation equals context window",
    budget["document_tokens"]
    + budget["output_tokens"]
    + budget["prompt_reserve"]
    + budget["safety_margin"]
    == budget["context_window"]
)

larger_budget = calculate_document_budget(
    context_window=8192
)

check(
    "Larger context window",
    larger_budget["document_tokens"] == 6400
)

long_question_budget = calculate_document_budget(
    question="a" * 1500
)

check(
    "Long question reduces document budget",
    long_question_budget["document_tokens"]
    < budget["document_tokens"]
)


# ----------------------------------------
# ANALYSIS MODE SELECTION
# ----------------------------------------

check(
    "Small document uses direct analysis",
    select_document_analysis_mode(
        {"text": "a" * 300},
        budget
    ) == "direct"
)

check(
    "Large document uses batched analysis",
    select_document_analysis_mode(
        {"text": "a" * 30000},
        budget
    ) == "batched"
)

check(
    "Exact budget boundary",
    select_document_analysis_mode(
        {
            "text": "a" * (
                budget["document_tokens"] * 3
            )
        },
        budget
    ) == "direct"
)

check(
    "One character beyond budget",
    select_document_analysis_mode(
        {
            "text": "a" * (
                budget["document_tokens"] * 3 + 1
            )
        },
        budget
    ) == "batched"
)


# ----------------------------------------
# ERROR HANDLING
# ----------------------------------------

check_error(
    "Invalid context window",
    lambda: calculate_document_budget(
        context_window=0
    )
)

check_error(
    "Invalid output budget",
    lambda: calculate_document_budget(
        output_tokens=0
    )
)

check_error(
    "Negative safety margin",
    lambda: calculate_document_budget(
        safety_margin=-1
    )
)

check_error(
    "Negative prompt reserve",
    lambda: calculate_document_budget(
        prompt_reserve=-1
    )
)

check_error(
    "Insufficient context window",
    lambda: calculate_document_budget(
        context_window=1024
    )
)

check_error(
    "Empty document rejected",
    lambda: select_document_analysis_mode(
        {"text": "   "},
        budget
    )
)


# ----------------------------------------
# REAL DOCUMENT TESTS
# ----------------------------------------

real_tests = [
    (
        24,
        "Summarize this PDF",
        "batched"
    ),
    (
        23,
        "Summarize document_processor.py",
        "direct"
    ),
    (
        25,
        "Summarize src/utils.py",
        "direct"
    ),
    (
        25,
        "Summarize README.md",
        "direct"
    ),
]

print("\nREAL DOCUMENT TESTS")
print("=" * 50)

for conversation_id, question, expected in real_tests:

    selection = resolve_full_document(
        question,
        get_documents(conversation_id)
    )

    assert selection["document"] is not None, (
        selection["message"]
    )

    document = load_full_document(
        selection["document"]
    )

    document_budget = calculate_document_budget(
        question
    )

    mode = select_document_analysis_mode(
        document,
        document_budget
    )

    print("\nFILE:", document["filename"])

    print(
        "ESTIMATED TOKENS:",
        estimate_tokens(document["text"])
    )

    print(
        "AVAILABLE TOKENS:",
        document_budget["document_tokens"]
    )

    print("ANALYSIS MODE:", mode)

    check(
        document["filename"] + " analysis mode",
        mode == expected
    )


print("\n" + "=" * 60)
print(
    f"ALL DOCUMENT BUDGET TESTS PASSED: "
    f"{passed}/25"
)
print("=" * 60)