from unittest.mock import patch

from backend.full_document import estimate_tokens

from backend.document_analyzer import (
    build_reduce_analysis_messages,
    create_reduce_groups,
    analyze_document_reduce,
)


passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


document = {
    "document_id": "test-document",
    "filename": "test.pdf",
    "relative_path": None,
    "file_type": "pdf",
}

question = "Summarize this PDF"


def fake_result(
    answer="Combined document analysis.",
    reason="stop",
):

    return {
        "answer": answer,
        "model": "test-model",
        "input_tokens": 100,
        "output_tokens": 50,
        "done": True,
        "done_reason": reason,
        "total_duration_seconds": 1.0,
    }


def make_map_result(
    notes,
    complete=True,
):

    batches = []

    for index, note in enumerate(
        notes,
        start=1
    ):

        batches.append({
            "batch_index": index,
            "section_labels": [
                f"Page {index}"
            ],
            "answer": note,
            "response_complete": complete,
        })

    return {
        "total_batches": len(batches),
        "processed_batches": len(batches),
        "completed_batches": (
            len(batches) if complete else 0
        ),
        "all_batches_complete": complete,
        "batch_results": batches,
    }


# ----------------------------------------
# PROMPT TESTS
# ----------------------------------------

messages = build_reduce_analysis_messages(
    question,
    document,
    ["First analysis", "Second analysis"],
    final_stage=True,
)

check(
    "Two messages constructed",
    len(messages) == 2
)

check(
    "Correct message roles",
    messages[0]["role"] == "system"
    and messages[1]["role"] == "user"
)

check(
    "Original question preserved",
    question in messages[1]["content"]
)

check(
    "Document filename preserved",
    "test.pdf" in messages[1]["content"]
)

check(
    "All intermediate notes included",
    "First analysis" in messages[1]["content"]
    and "Second analysis" in messages[1]["content"]
)

check(
    "Final synthesis instruction included",
    "Produce the final answer"
    in messages[1]["content"]
)

intermediate_messages = (
    build_reduce_analysis_messages(
        question,
        document,
        ["Example notes"],
        final_stage=False,
    )
)

check(
    "Intermediate compression instruction included",
    "Compress these notes"
    in intermediate_messages[1]["content"]
)


# ----------------------------------------
# GROUPING TESTS
# ----------------------------------------

check(
    "Empty notes return no groups",
    create_reduce_groups([], 100) == []
)

check(
    "Small notes fit one group",
    len(
        create_reduce_groups(
            ["First", "Second"],
            100
        )
    ) == 1
)

large_notes = [
    "Example information. " * 100,
    "Additional information. " * 100,
]

groups = create_reduce_groups(
    large_notes,
    200
)

check(
    "Large notes split into multiple groups",
    len(groups) > 1
)

check(
    "All groups respect token budget",
    all(
        estimate_tokens(
            "\n\n".join(group)
        ) <= 200
        for group in groups
    )
)

check(
    "All note content preserved",
    "".join(
        note
        for group in groups
        for note in group
    ) == "".join(large_notes)
)

try:

    create_reduce_groups(["Example"], 0)

    raise AssertionError(
        "Invalid budget was accepted."
    )

except ValueError:

    check(
        "Invalid group budget rejected",
        True
    )


# ----------------------------------------
# DIRECT FINAL SYNTHESIS
# ----------------------------------------

small_map = make_map_result([
    "Parallel query processing uses multiple processors.",
    "PageRank measures webpage importance.",
])

with patch(
    "backend.document_analyzer.generate_document_response",
    return_value=fake_result(),
) as mocked:

    result = analyze_document_reduce(
        question,
        document,
        small_map,
        "test-model",
    )

    check(
        "Correct analysis mode",
        result["analysis_mode"] == "map_reduce"
    )

    check(
        "Small notes skip intermediate reduction",
        result["reduction_levels"] == 0
    )

    check(
        "Only one synthesis call required",
        mocked.call_count == 1
        and result["reduce_model_calls"] == 1
    )

    check(
        "Final answer returned",
        result["answer"] == "Combined document analysis."
    )

    check(
        "Complete pipeline marked complete",
        result["response_complete"]
    )

    check(
        "Document identity preserved",
        result["document_id"] == document["document_id"]
    )

    supplied_messages = (
        mocked.call_args.kwargs["messages"]
    )

    check(
        "Source metadata included",
        "SOURCE SECTIONS: Page 1"
        in supplied_messages[1]["content"]
    )


# ----------------------------------------
# HIERARCHICAL REDUCTION
# ----------------------------------------

large_map = make_map_result([
    "Detailed information about topic one. " * 150,
    "Detailed information about topic two. " * 150,
    "Detailed information about topic three. " * 150,
])

with patch(
    "backend.document_analyzer.generate_document_response",
    return_value=fake_result(
        "Compressed substantive notes."
    ),
) as mocked:

    result = analyze_document_reduce(
        question,
        document,
        large_map,
        "test-model",
    )

    check(
        "Large notes trigger reduction",
        result["reduction_levels"] >= 1
    )

    check(
        "Multiple synthesis calls made",
        mocked.call_count > 1
    )

    check(
        "Model call count tracked",
        result["reduce_model_calls"]
        == mocked.call_count
    )

    check(
        "Aggregate input tokens tracked",
        result["reduce_input_tokens"]
        == mocked.call_count * 100
    )

    check(
        "Aggregate output tokens tracked",
        result["reduce_output_tokens"]
        == mocked.call_count * 50
    )

    check(
        "Aggregate duration tracked",
        result["reduce_duration_seconds"]
        == mocked.call_count * 1.0
    )

    check(
        "Every synthesis prompt fits context",
        all(
            sum(
                estimate_tokens(message["content"]) + 8
                for message in call.kwargs["messages"]
            )
            + call.kwargs["output_tokens"]
            + 256 <= 4096
            for call in mocked.call_args_list
        )
    )


# ----------------------------------------
# INCOMPLETE MAP STAGE
# ----------------------------------------

incomplete_map = make_map_result(
    ["Partial analysis"],
    complete=False
)

with patch(
    "backend.document_analyzer.generate_document_response",
    return_value=fake_result(),
):

    result = analyze_document_reduce(
        question,
        document,
        incomplete_map,
        "test-model",
    )

    check(
        "Incomplete map status preserved",
        not result["all_batches_complete"]
    )

    check(
        "Final generation can still complete",
        result["final_response_complete"]
    )

    check(
        "Incomplete pipeline not marked complete",
        not result["response_complete"]
    )


# ----------------------------------------
# TRUNCATED FINAL RESPONSE
# ----------------------------------------

with patch(
    "backend.document_analyzer.generate_document_response",
    return_value=fake_result(
        reason="length"
    ),
):

    result = analyze_document_reduce(
        question,
        document,
        small_map,
        "test-model",
    )

    check(
        "Final truncation detected",
        not result["final_response_complete"]
    )

    check(
        "Truncated pipeline marked incomplete",
        not result["response_complete"]
    )


# ----------------------------------------
# ERROR HANDLING
# ----------------------------------------

try:

    analyze_document_reduce(
        question,
        document,
        make_map_result([]),
        "test-model",
    )

    raise AssertionError(
        "Empty analyses were accepted."
    )

except ValueError:

    check(
        "Empty map results rejected",
        True
    )


try:

    analyze_document_reduce(
        question,
        document,
        large_map,
        "test-model",
        max_levels=0,
    )

    raise AssertionError(
        "Reduction level limit ignored."
    )

except RuntimeError:

    check(
        "Maximum reduction levels enforced",
        True
    )


# ----------------------------------------
# FINAL RESULTS
# ----------------------------------------

print("\n" + "=" * 60)

print(
    f"ALL DOCUMENT REDUCE ANALYSIS TESTS PASSED: "
    f"{passed}/34"
)

print("=" * 60)