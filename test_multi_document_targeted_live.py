import json
import time

from backend.multi_document import (
    analyze_multi_documents_targeted,
)


MODEL = "qwen2.5:3b"

CONVERSATION_ID = 25

FOLDER_ID = "e005112e-9c84-4be3-b145-6c1cea7c2ea0"


documents = [
    {
        "document_id": "1750a76e-e532-4932-9d7d-e24c4ef57c91",
        "filename": "main.py",
        "relative_path": "Test_Project/main.py",
        "file_type": "py",
    },
    {
        "document_id": "a87023a2-5264-4486-ae88-40ec2f00797a",
        "filename": "utils.py",
        "relative_path": "Test_Project/src/utils.py",
        "file_type": "py",
    },
    {
    "document_id": "848684c2-ed9a-4981-8c87-94cd809a2110",
    "filename": "README.md",
    "relative_path": "Test_Project/README.md",
    "file_type": "md",
    },
]


QUESTION = (
    "Compare the specific functionality described "
    "in these three files. Explain the add function, "
    "where it is defined, where it is called, "
    "what result it produces, and how this relates "
    "to the project description. Cite each source."
)


print("\n" + "=" * 60)
print("LIVE TARGETED MULTI-DOCUMENT ANALYSIS")
print("=" * 60)

print("\nMODEL:", MODEL)
print("CONVERSATION:", CONVERSATION_ID)
print("QUESTION:", QUESTION)


# 1. Execute real retrieval and generation.

start_time = time.perf_counter()

result = analyze_multi_documents_targeted(
    question=QUESTION,
    documents=documents,
    model=MODEL,
    conversation_id=CONVERSATION_ID,
    folder_id=FOLDER_ID,
)

elapsed_time = time.perf_counter() - start_time


# 2. Display the generated answer.

print("\n" + "=" * 60)
print("GENERATED ANSWER")
print("=" * 60)

print(result["answer"])


# 3. Display per-document evidence.

print("\n" + "=" * 60)
print("DOCUMENT EVIDENCE")
print("=" * 60)

print(
    json.dumps(
        result["document_evidence"],
        indent=4,
        ensure_ascii=False
    )
)


# 4. Display execution metrics.

metrics = {
    "analysis_mode": result["analysis_mode"],
    "strategy": result["strategy"],
    "operation": result["operation"],
    "document_count": result["document_count"],
    "attempted_documents": result["attempted_documents"],
    "documents_with_evidence": result["documents_with_evidence"],
    "documents_without_evidence": result["documents_without_evidence"],
    "failed_documents": result["failed_documents"],
    "evidence_coverage_percentage": result["evidence_coverage_percentage"],
    "used_evidence_tokens": result["used_evidence_tokens"],
    "available_evidence_tokens": result["available_evidence_tokens"],
    "generation_complete": result["generation_complete"],
    "response_complete": result["response_complete"],
    "semantic_coverage_verified": result["semantic_coverage_verified"],
    "full_document_coverage": result["full_document_coverage"],
    "done_reason": result["done_reason"],
    "total_model_calls": result["total_model_calls"],
    "total_input_tokens": result["total_input_tokens"],
    "total_output_tokens": result["total_output_tokens"],
    "generation_duration_seconds": result["total_duration_seconds"],
    "wall_time_seconds": round(elapsed_time, 3),
    "warnings": result["warnings"],
}

print("\n" + "=" * 60)
print("EXECUTION METRICS")
print("=" * 60)

print(
    json.dumps(
        metrics,
        indent=4,
        ensure_ascii=False
    )
)


# 5. Validate functional execution.

assert result["analysis_mode"] == "multi_document"

assert result["strategy"] == "targeted_retrieval"

assert result["operation"] == "comparison"

assert result["document_count"] == 3

assert result["attempted_documents"] == 3

assert result["used_evidence_tokens"] <= (
    result["available_evidence_tokens"]
)

assert result["semantic_coverage_verified"] is False

assert result["full_document_coverage"] is False

assert result["answer"].strip()

if result["documents_with_evidence"] > 0:

    assert result["total_model_calls"] == 1

else:

    assert result["total_model_calls"] == 0


print("\n" + "=" * 60)
print("LIVE FUNCTIONAL CHECKS PASSED")

if (
    result["all_documents_have_evidence"]
    and result["generation_complete"]
):

    print("All documents contributed evidence.")
    print("Model generation completed normally.")

else:

    print("WARNING: Partial or incomplete analysis.")
    print("Inspect document evidence and warnings.")

print("Answer accuracy requires manual verification.")
print("=" * 60)