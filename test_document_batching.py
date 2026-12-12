from backend.database import get_documents

from backend.full_document import (
    estimate_tokens,
    resolve_full_document,
    load_full_document,
    prepare_document_sections,
    calculate_document_budget,
    split_text_by_token_budget,
    split_oversized_section,
    create_document_batches,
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
# TEXT SPLITTING TESTS
# ----------------------------------------

check(
    "Empty text",
    split_text_by_token_budget("", 100) == []
)

check(
    "Small text remains unchanged",
    split_text_by_token_budget(
        "Hello world",
        100
    ) == ["Hello world"]
)

text = "This is a test paragraph.\n\n" * 500

parts = split_text_by_token_budget(
    text,
    100
)

check(
    "Large text split into multiple parts",
    len(parts) > 1
)

check(
    "All parts respect token budget",
    all(
        estimate_tokens(part) <= 100
        for part in parts
    )
)

check(
    "Complete text preserved",
    "".join(parts) == text
)

unbroken_text = "a" * 10000

parts = split_text_by_token_budget(
    unbroken_text,
    100
)

check(
    "Unbroken text preserved",
    "".join(parts) == unbroken_text
)

check(
    "Unbroken text respects budget",
    all(
        estimate_tokens(part) <= 100
        for part in parts
    )
)

unicode_text = "你好世界😀\n" * 500

parts = split_text_by_token_budget(
    unicode_text,
    100
)

check(
    "Unicode text preserved",
    "".join(parts) == unicode_text
)

check(
    "Unicode parts respect budget",
    all(
        estimate_tokens(part) <= 100
        for part in parts
    )
)

check_error(
    "Invalid split budget",
    lambda: split_text_by_token_budget(
        "Hello",
        0
    )
)


# ----------------------------------------
# OVERSIZED SECTION TESTS
# ----------------------------------------

section = {
    "section_index": 1,
    "section_label": "Page 13",
    "text": "Document content.\n" * 500,
}

parts = split_oversized_section(
    section,
    100
)

check(
    "Oversized section split",
    len(parts) > 1
)

check(
    "Section labels preserved",
    all(
        part["section_label"] == "Page 13"
        for part in parts
    )
)

check(
    "Original section index preserved",
    all(
        part["section_index"] == 1
        for part in parts
    )
)

check(
    "Part indices sequential",
    [part["part_index"] for part in parts]
    == list(range(1, len(parts) + 1))
)

check(
    "Total part count preserved",
    all(
        part["total_parts"] == len(parts)
        for part in parts
    )
)

check(
    "Oversized section content preserved",
    "".join(
        part["text"] for part in parts
    ) == section["text"]
)


# ----------------------------------------
# SYNTHETIC BATCHING TESTS
# ----------------------------------------

check(
    "Empty section list",
    create_document_batches([], 100) == []
)

check_error(
    "Invalid batch budget",
    lambda: create_document_batches([], 0)
)

sections = [
    {
        "section_index": index,
        "section_label": f"Page {index}",
        "text": f"[Page {index}]\n" + "a" * 200 + "\n",
    }
    for index in range(1, 11)
]

batches = create_document_batches(
    sections,
    200
)

check(
    "Multiple batches created",
    len(batches) > 1
)

check(
    "Every batch respects budget",
    all(
        batch["estimated_tokens"] <= 200
        for batch in batches
    )
)

check(
    "Batch indices sequential",
    [batch["batch_index"] for batch in batches]
    == list(range(1, len(batches) + 1))
)

check(
    "Batch content preserved",
    "".join(
        batch["text"] for batch in batches
    )
    == "".join(
        section["text"] for section in sections
    )
)

check(
    "Section order preserved",
    [
        section["section_index"]
        for batch in batches
        for section in batch["sections"]
    ] == list(range(1, 11))
)

check(
    "Small sections not unnecessarily split",
    all(
        section["total_parts"] == 1
        for batch in batches
        for section in batch["sections"]
    )
)


# ----------------------------------------
# REAL PDF BATCHING TEST
# ----------------------------------------

question = "Summarize this PDF"

selection = resolve_full_document(
    question,
    get_documents(24)
)

assert selection["document"] is not None

document = load_full_document(
    selection["document"]
)

sections = prepare_document_sections(
    document
)

budget = calculate_document_budget(
    question
)

batches = create_document_batches(
    sections,
    budget["document_tokens"]
)

print("\nREAL PDF BATCHING")
print("=" * 60)

print("FILE:", document["filename"])
print("TOTAL SECTIONS:", len(sections))
print("TOTAL BATCHES:", len(batches))
print("TOKEN LIMIT:", budget["document_tokens"])

for batch in batches:

    print("\nBATCH:", batch["batch_index"])

    print(
        "SECTIONS:",
        ", ".join(batch["section_labels"])
    )

    print(
        "CHARACTERS:",
        batch["character_count"]
    )

    print(
        "ESTIMATED TOKENS:",
        batch["estimated_tokens"]
    )

    print(
        "SECTION PARTS:",
        batch["part_count"]
    )

print()

check(
    "PDF requires multiple batches",
    len(batches) > 1
)

check(
    "PDF batches respect token budget",
    all(
        batch["estimated_tokens"]
        <= budget["document_tokens"]
        for batch in batches
    )
)

check(
    "All 21 PDF pages covered",
    {
        section["section_label"]
        for batch in batches
        for section in batch["sections"]
    }
    == {
        f"Page {i}"
        for i in range(1, 22)
    }
)

check(
    "Complete PDF content preserved",
    "".join(
        batch["text"] for batch in batches
    ).strip()
    == document["text"].strip()
)

check(
    "PDF pages remain in original order",
    [
        section["section_label"]
        for batch in batches
        for section in batch["sections"]
    ]
    == [
        f"Page {i}"
        for i in range(1, 22)
    ]
)

check(
    "No PDF pages unnecessarily split",
    all(
        section["total_parts"] == 1
        for batch in batches
        for section in batch["sections"]
    )
)


# ----------------------------------------
# SMALL REAL DOCUMENT TEST
# ----------------------------------------

selection = resolve_full_document(
    "Summarize src/utils.py",
    get_documents(25)
)

document = load_full_document(
    selection["document"]
)

sections = prepare_document_sections(
    document
)

batches = create_document_batches(
    sections,
    2304
)

check(
    "Small Python file fits in one batch",
    len(batches) == 1
)

check(
    "Small Python file preserved exactly",
    batches[0]["text"] == document["text"]
)


print("\n" + "=" * 60)
print(
    f"ALL DOCUMENT BATCHING TESTS PASSED: "
    f"{passed}/32"
)
print("=" * 60)