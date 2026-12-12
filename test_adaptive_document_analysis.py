from unittest.mock import patch

from backend.full_document import (
    create_document_batches,
)

from backend.document_analyzer import (
    split_batch_for_retry,
    analyze_document_batch_adaptive,
)


passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


# ----------------------------------------
# SYNTHETIC DOCUMENT
# ----------------------------------------

document = {
    "document_id": "test-document",
    "filename": "test.pdf",
    "relative_path": None,
    "file_type": "pdf",
}

sections = [
    {
        "section_index": i,
        "section_label": f"Page {i}",
        "text": f"[Page {i}]\nExample content {i}.\n",
    }
    for i in range(1, 4)
]

batch = create_document_batches(
    sections,
    1200
)[0]


def fake_result(reason="stop", answer="Test analysis"):

    return {
        "answer": answer,
        "model": "test-model",
        "estimated_input_tokens": 100,
        "input_tokens": 80,
        "output_tokens": 50,
        "done": True,
        "done_reason": reason,
        "total_duration_seconds": 1.0,
        "response_complete": reason == "stop",
        "section_labels": batch["section_labels"],
        "batch_index": batch["batch_index"],
        "section_parts": [],
        "document_tokens": batch["estimated_tokens"],
        "character_count": batch["character_count"],
    }


def run_adaptive(retry_enabled=True, selected_batch=None):

    return analyze_document_batch_adaptive(
        question="Summarize this PDF",
        document=document,
        batch=(
            batch if selected_batch is None
            else selected_batch
        ),
        total_batches=1,
        model="test-model",
        retry_enabled=retry_enabled,
    )


# ----------------------------------------
# SPLITTING TESTS
# ----------------------------------------

retry_batches = split_batch_for_retry(batch)

check(
    "Batch split into two portions",
    len(retry_batches) == 2
)

check(
    "Complete content preserved",
    "".join(
        item["text"]
        for item in retry_batches
    ) == batch["text"]
)

check(
    "Section order preserved",
    [
        section["section_index"]
        for item in retry_batches
        for section in item["sections"]
    ] == [1, 2, 3]
)

check(
    "Original batch identity preserved",
    all(
        item["batch_index"] == batch["batch_index"]
        for item in retry_batches
    )
)

check(
    "Retry indices preserved",
    [
        item["retry_index"]
        for item in retry_batches
    ] == [1, 2]
)

single_batch = create_document_batches(
    sections[:1],
    1200
)[0]

check(
    "Single section batch not split",
    split_batch_for_retry(single_batch) == []
)


# ----------------------------------------
# SUCCESS WITHOUT RETRY
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    return_value=fake_result(),
) as mocked:

    result = run_adaptive()

    check(
        "Successful batch remains complete",
        result["response_complete"]
    )

    check(
        "Successful batch does not retry",
        not result["retry_attempted"]
    )

    check(
        "Only one model call",
        mocked.call_count == 1
        and result["model_calls"] == 1
    )


# ----------------------------------------
# SUCCESSFUL ADAPTIVE RETRY
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    side_effect=[
        fake_result("length", "Original partial"),
        fake_result("stop", "First portion"),
        fake_result("stop", "Second portion"),
    ],
) as mocked:

    result = run_adaptive()

    check(
        "Truncated response triggers retry",
        result["retry_attempted"]
    )

    check(
        "Retry successfully recovers batch",
        result["retry_successful"]
    )

    check(
        "Recovered batch marked complete",
        result["response_complete"]
    )

    check(
        "Both retry answers combined",
        "First portion" in result["answer"]
        and "Second portion" in result["answer"]
    )

    check(
        "Original partial answer discarded",
        "Original partial" not in result["answer"]
    )

    check(
        "Maximum three model calls",
        mocked.call_count == 3
        and result["model_calls"] == 3
    )

    check(
        "Retry input tokens tracked",
        result["total_attempt_input_tokens"] == 240
    )

    check(
        "Retry output tokens tracked",
        result["total_attempt_output_tokens"] == 150
    )

    check(
        "Retry duration tracked",
        result["total_attempt_duration_seconds"] == 3.0
    )

    check(
        "All attempt metrics retained",
        len(result["attempt_metrics"]) == 3
    )


# ----------------------------------------
# UNSUCCESSFUL RETRY
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    side_effect=[
        fake_result("length", "Original partial"),
        fake_result("stop", "First portion"),
        fake_result("length", "Second partial"),
    ],
) as mocked:

    result = run_adaptive()

    check(
        "Unsuccessful retry detected",
        not result["retry_successful"]
    )

    check(
        "Incomplete status preserved",
        not result["response_complete"]
    )

    check(
        "Original partial answer retained",
        result["answer"] == "Original partial"
    )

    check(
        "No unlimited recursive retries",
        mocked.call_count == 3
    )


# ----------------------------------------
# RETRY ERROR HANDLING
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    side_effect=[
        fake_result("length", "Original partial"),
        RuntimeError("Simulated model failure"),
        fake_result("stop", "Second portion"),
    ],
) as mocked:

    result = run_adaptive()

    check(
        "Retry error recorded",
        len(result["retry_errors"]) == 1
    )

    check(
        "Retry error does not mark batch complete",
        not result["response_complete"]
    )

    check(
        "Failed retry call counted",
        result["model_calls"] == 3
    )


# ----------------------------------------
# RETRY DISABLED
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    return_value=fake_result("length"),
) as mocked:

    result = run_adaptive(retry_enabled=False)

    check(
        "Retry can be disabled",
        not result["retry_attempted"]
        and mocked.call_count == 1
    )


# ----------------------------------------
# UNSPLITTABLE BATCH
# ----------------------------------------

with patch(
    "backend.document_analyzer.analyze_document_batch",
    return_value=fake_result("length"),
) as mocked:

    result = run_adaptive(
        selected_batch=single_batch
    )

    check(
        "Unsplittable batch does not retry",
        not result["retry_attempted"]
        and mocked.call_count == 1
    )

    check(
        "Unsplittable incomplete batch reported",
        not result["response_complete"]
    )


# ----------------------------------------
# FINAL RESULTS
# ----------------------------------------

print("\n" + "=" * 60)

print(
    f"ALL ADAPTIVE ANALYSIS TESTS PASSED: "
    f"{passed}/29"
)

print("=" * 60)