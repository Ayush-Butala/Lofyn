from unittest.mock import patch

from backend.multi_document import (
    MultiDocumentOperation,
    build_multi_document_sources,
    build_multi_document_direct_messages,
    analyze_multi_documents_direct,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, f"FAILED: {description}"

    passed += 1

    print(f"PASSED: {description}")


documents = [

    {
        "document_id": "doc-1",
        "filename": "main.py",
        "relative_path": "Project/main.py",
        "file_type": "py",
        "text": (
            "from src.utils import add\n"
            "print(add(5, 3))"
        ),
    },

    {
        "document_id": "doc-2",
        "filename": "utils.py",
        "relative_path": "Project/src/utils.py",
        "file_type": "py",
        "text": (
            "def add(a, b):\n"
            "    return a + b"
        ),
    },

    {
        "document_id": "doc-3",
        "filename": "README.md",
        "relative_path": "Project/README.md",
        "file_type": "md",
        "text": (
            "# Test Project\n"
            "A simple Python calculator."
        ),
    },
]


question = (
    "Explain how main.py and utils.py work together."
)


# ---------------------------------------------------------
# 1. SOURCE IDENTIFICATION
# ---------------------------------------------------------

sources = build_multi_document_sources(
    documents
)

check(
    len(sources) == 3,
    "All sources identified"
)

check(
    [source["source_id"] for source in sources]
    == ["D1", "D2", "D3"],
    "Stable sequential source identifiers"
)

check(
    sources[0]["document_id"] == "doc-1",
    "Original document identity preserved"
)

check(
    sources[1]["source_name"]
    == "Project/src/utils.py",
    "Relative source path preserved"
)

check(
    sources[2]["file_type"] == "md",
    "Source file type preserved"
)


# ---------------------------------------------------------
# 2. PROMPT CONSTRUCTION
# ---------------------------------------------------------

messages = build_multi_document_direct_messages(
    question=question,
    documents=documents,
    operation=(
        MultiDocumentOperation.RELATIONSHIP_ANALYSIS
    )
)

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

prompt = messages[1]["content"]

check(
    question in prompt,
    "Original user request preserved"
)

check(
    "relationship_analysis" in prompt,
    "Operation included in prompt"
)

check(
    "NUMBER OF SOURCE DOCUMENTS: 3" in prompt,
    "Document count included in prompt"
)

for document in documents:

    check(
        document["text"] in prompt,
        f"Complete content preserved: "
        f"{document['filename']}"
    )

for source in sources:

    source_id = source["source_id"]

    check(
        f"BEGIN SOURCE {source_id}" in prompt
        and f"END SOURCE {source_id}" in prompt,
        f"Source boundaries preserved: {source_id}"
    )

check(
    "dependencies" in prompt,
    "Operation-specific instructions included"
)


# ---------------------------------------------------------
# 3. MOCK MODEL RESPONSE
# ---------------------------------------------------------

mock_response = {
    "answer": (
        "main.py [D1] imports add from utils.py [D2]. "
        "The program prints 8."
    ),
    "model": "qwen2.5:3b",
    "estimated_input_tokens": 600,
    "input_tokens": 450,
    "output_tokens": 30,
    "done": True,
    "done_reason": "stop",
    "total_duration_seconds": 2.5,
}


with patch(
    "backend.multi_document.generate_document_response",
    return_value=mock_response
) as mock_generate:

    result = analyze_multi_documents_direct(
        question=question,
        documents=documents,
        model="qwen2.5:3b"
    )

    check(
        mock_generate.call_count == 1,
        "Exactly one model call performed"
    )

    check(
        result["answer"] == mock_response["answer"],
        "Generated answer preserved"
    )

    check(
        result["analysis_mode"] == "multi_document",
        "Multi-document analysis mode recorded"
    )

    check(
        result["strategy"] == "direct_combined",
        "Direct combined strategy recorded"
    )

    check(
        result["operation"] == "relationship_analysis",
        "Detected operation recorded"
    )

    check(
        result["document_count"] == 3,
        "Document count recorded"
    )

    check(
        result["processed_documents"] == 3,
        "Processed document count recorded"
    )

    check(
        result["response_complete"],
        "Normal response completion recorded"
    )

    check(
        not result["semantic_coverage_verified"],
        "Semantic coverage not falsely verified"
    )

    check(
        result["total_model_calls"] == 1,
        "Model-call metric correct"
    )

    check(
        result["total_input_tokens"] == 450,
        "Input token metric preserved"
    )

    check(
        result["total_output_tokens"] == 30,
        "Output token metric preserved"
    )

    check(
        result["total_duration_seconds"] == 2.5,
        "Duration metric preserved"
    )

    check(
        result["warnings"] == [],
        "Complete response has no warnings"
    )

    check(
        len(result["sources"]) == 3,
        "Source mapping returned"
    )


# ---------------------------------------------------------
# 4. INCOMPLETE MODEL RESPONSE
# ---------------------------------------------------------

incomplete_response = {
    **mock_response,
    "done_reason": "length",
}


with patch(
    "backend.multi_document.generate_document_response",
    return_value=incomplete_response
):

    result = analyze_multi_documents_direct(
        question=question,
        documents=documents,
        model="qwen2.5:3b"
    )

    check(
        not result["response_complete"],
        "Truncated response marked incomplete"
    )

    check(
        len(result["warnings"]) == 1,
        "Incomplete response warning generated"
    )

    check(
        not result["semantic_coverage_verified"],
        "Incomplete response not semantically verified"
    )


# ---------------------------------------------------------
# 5. RESOURCE LIMIT VALIDATION
# ---------------------------------------------------------

large_documents = [

    {
        **document,
        "text": "a" * 15000,
    }

    for document in documents
]


with patch(
    "backend.multi_document.generate_document_response"
) as mock_generate:

    try:

        analyze_multi_documents_direct(
            question="Summarize all documents",
            documents=large_documents,
            model="qwen2.5:3b"
        )

    except ValueError:

        check(
            True,
            "Oversized direct analysis rejected"
        )

    else:

        check(
            False,
            "Oversized direct analysis accepted"
        )

    check(
        mock_generate.call_count == 0,
        "Oversized request makes no model calls"
    )


# ---------------------------------------------------------
# 6. INVALID INPUTS
# ---------------------------------------------------------

invalid_cases = [

    (
        "",
        documents,
        "qwen2.5:3b",
        "Empty question"
    ),

    (
        question,
        documents[:1],
        "qwen2.5:3b",
        "Single document"
    ),

    (
        question,
        documents,
        "",
        "Empty model"
    ),

    (
        question,
        [documents[0], documents[0]],
        "qwen2.5:3b",
        "Duplicate document IDs"
    ),

    (
        question,
        [
            documents[0],
            {**documents[1], "text": ""}
        ],
        "qwen2.5:3b",
        "Empty document text"
    ),
]


for query, collection, model, description in invalid_cases:

    with patch(
        "backend.multi_document.generate_document_response"
    ) as mock_generate:

        try:

            analyze_multi_documents_direct(
                question=query,
                documents=collection,
                model=model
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

        check(
            mock_generate.call_count == 0,
            f"{description} makes no model calls"
        )


print("\n" + "=" * 60)

print(
    "ALL MULTI-DOCUMENT DIRECT TESTS PASSED:",
    passed
)

print("=" * 60)