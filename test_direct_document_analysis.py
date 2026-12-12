from backend.database import get_documents

from backend.full_document import (
    resolve_full_document,
    load_full_document,
)

from backend.document_analyzer import (
    build_direct_analysis_messages,
    analyze_document_direct,
)


MODEL = "qwen2.5:3b"

passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


def get_test_document(
    conversation_id,
    question
):

    selection = resolve_full_document(
        question,
        get_documents(conversation_id)
    )

    assert selection["document"] is not None, (
        selection["message"]
    )

    return load_full_document(
        selection["document"]
    )


# ----------------------------------------
# PROMPT CONSTRUCTION TESTS
# ----------------------------------------

document = get_test_document(
    25,
    "Summarize src/utils.py"
)

messages = build_direct_analysis_messages(
    "Explain this file",
    document
)

check(
    "Two messages constructed",
    len(messages) == 2
)

check(
    "System role preserved",
    messages[0]["role"] == "system"
)

check(
    "User role preserved",
    messages[1]["role"] == "user"
)

check(
    "Complete document included",
    document["text"] in messages[1]["content"]
)

check(
    "Relative source path preserved",
    "src/utils.py" in messages[1]["content"]
)

check(
    "User question included",
    "Explain this file" in messages[1]["content"]
)

check(
    "Document boundaries included",
    "--- BEGIN DOCUMENT ---"
    in messages[1]["content"]
    and "--- END DOCUMENT ---"
    in messages[1]["content"]
)


# ----------------------------------------
# REAL OLLAMA ANALYSIS TESTS
# ----------------------------------------

test_cases = [
    (
        25,
        "Summarize src/utils.py"
    ),
    (
        25,
        "Summarize README.md"
    ),
    (
        23,
        "Summarize document_processor.py"
    ),
]

for conversation_id, question in test_cases:

    document = get_test_document(
        conversation_id,
        question
    )

    print("\n" + "=" * 60)
    print("QUESTION:", question)
    print("FILE:", document["filename"])
    print("=" * 60)

    result = analyze_document_direct(
        question=question,
        document=document,
        model=MODEL,
    )

    print("\nANSWER:")
    print(result["answer"])

    print("\nMETRICS:")

    for key, value in result.items():

        if key != "answer":
            print(f"{key}: {value}")

    check(
        document["filename"] + " nonempty response",
        bool(result["answer"].strip())
    )

    check(
        document["filename"] + " direct mode",
        result["analysis_mode"] == "direct"
    )

    check(
        document["filename"] + " single batch",
        result["total_batches"] == 1
    )

    check(
        document["filename"] + " context budget",
        result["input_tokens"] > 0
        and result["input_tokens"]
        + result["output_tokens"] <= 4096
    )


# ----------------------------------------
# OVERSIZED DOCUMENT REJECTION
# ----------------------------------------

pdf = get_test_document(
    24,
    "Summarize this PDF"
)

try:

    analyze_document_direct(
        question="Summarize this PDF",
        document=pdf,
        model=MODEL,
    )

except ValueError as error:

    print("\nEXPECTED ERROR:", error)

    check(
        "Oversized PDF rejected by direct mode",
        "Batched analysis is required"
        in str(error)
    )

else:

    check(
        "Oversized PDF rejected by direct mode",
        False
    )


print("\n" + "=" * 60)

print(
    f"ALL DIRECT DOCUMENT ANALYSIS TESTS PASSED: "
    f"{passed}/20"
)

print("=" * 60)