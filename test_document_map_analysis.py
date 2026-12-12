from backend.database import get_documents

from backend.full_document import (
    resolve_full_document,
    load_full_document,
    prepare_document_sections,
    create_document_batches,
    calculate_document_budget,
)

from backend.document_analyzer import (
    MAP_OUTPUT_TOKENS,
    MAP_PROMPT_RESERVE,
    MAP_PREFERRED_BATCH_TOKENS,
    build_map_analysis_messages,
    analyze_document_map,
)


MODEL = "qwen2.5:3b"

passed = 0


def check(name, condition):

    global passed

    assert condition, f"FAILED: {name}"

    passed += 1

    print(f"PASSED: {name}")


# ----------------------------------------
# LOAD REAL PDF
# ----------------------------------------

question = "Summarize this PDF"

selection = resolve_full_document(
    question,
    get_documents(24)
)

assert selection["document"] is not None, (
    selection["message"]
)

document = load_full_document(
    selection["document"]
)

sections = prepare_document_sections(
    document
)

budget = calculate_document_budget(
    question=question,
    output_tokens=MAP_OUTPUT_TOKENS,
    prompt_reserve=MAP_PROMPT_RESERVE,
)

batches = create_document_batches(
    sections,
    min(
        budget["document_tokens"],
        MAP_PREFERRED_BATCH_TOKENS
    )
)


# ----------------------------------------
# PROMPT CONSTRUCTION TESTS
# ----------------------------------------

messages = build_map_analysis_messages(
    question,
    document,
    batches[0],
    len(batches)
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
    document["filename"]
    in messages[1]["content"]
)

check(
    "Batch number preserved",
    f"BATCH: 1 of {len(batches)}"
    in messages[1]["content"]
)

check(
    "Section labels preserved",
    all(
        label in messages[1]["content"]
        for label in batches[0]["section_labels"]
    )
)

check(
    "Complete batch text preserved",
    batches[0]["text"]
    in messages[1]["content"]
)

check(
    "Document portion boundaries included",
    "--- BEGIN DOCUMENT PORTION ---"
    in messages[1]["content"]
    and "--- END DOCUMENT PORTION ---"
    in messages[1]["content"]
)


# ----------------------------------------
# OVERSIZED SECTION PROMPT TEST
# ----------------------------------------

large_section = {
    "section_index": 1,
    "section_label": "Page 13",
    "text": "Example document content.\n" * 500,
}

split_batches = create_document_batches(
    [large_section],
    100
)

split_messages = build_map_analysis_messages(
    question,
    document,
    split_batches[0],
    len(split_batches)
)

check(
    "Oversized section part identity preserved",
    "Page 13 (Part 1 of"
    in split_messages[1]["content"]
)


# ----------------------------------------
# REAL MAP-STAGE ANALYSIS
# ----------------------------------------

result = analyze_document_map(
    question=question,
    document=document,
    model=MODEL,
)

print("\n" + "=" * 60)
print("MAP STAGE RESULTS")
print("=" * 60)

for batch_result in result["batch_results"]:

    print("\n" + "-" * 60)

    print(
        "BATCH:",
        batch_result["batch_index"]
    )

    print(
        "SECTIONS:",
        ", ".join(
            batch_result["section_labels"]
        )
    )

    print("\nINTERMEDIATE ANALYSIS:")

    print(batch_result["answer"])

    print("\nMETRICS:")

    for key, value in batch_result.items():

        if key not in {
            "answer",
            "section_parts"
        }:

            print(f"{key}: {value}")


# ----------------------------------------
# MAP RESULT VALIDATION
# ----------------------------------------

check(
    "Map analysis mode",
    result["analysis_mode"] == "map"
)

check(
    "Expected number of batches created",
    result["total_batches"] == len(batches)
)

check(
    "All batches returned results",
    len(result["batch_results"])
    == result["total_batches"]
)

check(
    "All batches processed",
    result["processed_batches"]
    == result["total_batches"]
)

check(
    "All batch responses nonempty",
    all(
        batch["answer"].strip()
        for batch in result["batch_results"]
    )
)

check(
    "Batch order preserved",
    [
        batch["batch_index"]
        for batch in result["batch_results"]
    ] == list(
        range(1, result["total_batches"] + 1)
    )
)

check(
    "All 21 page labels covered",
    {
        label
        for batch in result["batch_results"]
        for label in batch["section_labels"]
    }
    == {
        f"Page {i}"
        for i in range(1, 22)
    }
)

check(
    "All calls respect context window",
    all(
        batch["input_tokens"] > 0
        and batch["input_tokens"]
        + batch["output_tokens"] <= 4096
        for batch in result["batch_results"]
    )
)

check(
    "Output token limits respected",
    all(
        batch["output_tokens"]
        <= MAP_OUTPUT_TOKENS
        for batch in result["batch_results"]
    )
)

check(
    "Completion status correctly tracked",
    result["all_batches_complete"]
    == all(
        batch["response_complete"]
        for batch in result["batch_results"]
    )
)

check(
    "Aggregate input token count correct",
    result["total_input_tokens"]
    == sum(
        batch["input_tokens"]
        for batch in result["batch_results"]
    )
)

check(
    "Aggregate output token count correct",
    result["total_output_tokens"]
    == sum(
        batch["output_tokens"]
        for batch in result["batch_results"]
    )
)

check(
    "Document identity preserved",
    result["document_id"]
    == document["document_id"]
)

check(
    "Preferred batch token limit respected",
    all(
        batch["document_tokens"]
        <= MAP_PREFERRED_BATCH_TOKENS
        for batch in result["batch_results"]
    )
)

check(
    "Complete extracted text preserved exactly",
    "".join(
        batch["text"]
        for batch in batches
    ) == document["text"]
)

check(
    "Every section part processed in order",
    [
        (
            part["section_index"],
            part["part_index"]
        )
        for batch in result["batch_results"]
        for part in batch["section_parts"]
    ] == [
        (
            part["section_index"],
            part["part_index"]
        )
        for batch in batches
        for part in batch["sections"]
    ]
)

# ----------------------------------------
# FINAL METRICS
# ----------------------------------------

print("\n" + "=" * 60)
print("FINAL MAP STAGE METRICS")
print("=" * 60)

for key, value in result.items():

    if key != "batch_results":

        print(f"{key}: {value}")

print("\n" + "=" * 60)

print(
    f"ALL DOCUMENT MAP ANALYSIS TESTS PASSED: "
    f"{passed}/25"
)

print("=" * 60)

