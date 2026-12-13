import json
import time

from backend.multi_document import (
    plan_multi_document_analysis,
    analyze_multi_documents_direct,
)


MODEL = "qwen2.5:3b"


documents = [

    {
        "document_id": "doc-1",
        "filename": "main.py",
        "relative_path": "Test_Project/main.py",
        "file_type": "py",
        "text": (
            "from src.utils import add\n"
            "print(add(5, 3))"
        ),
    },

    {
        "document_id": "doc-2",
        "filename": "utils.py",
        "relative_path": "Test_Project/src/utils.py",
        "file_type": "py",
        "text": (
            "def add(a, b):\n"
            "    return a + b"
        ),
    },

    {
        "document_id": "doc-3",
        "filename": "README.md",
        "relative_path": "Test_Project/README.md",
        "file_type": "md",
        "text": (
            "# Test Project\n"
            "A simple Python calculator."
        ),
    },
]


question = (
    "Explain how these three files work together. "
    "Describe the purpose of each file, how the "
    "function is imported and executed, and what "
    "the program prints. Cite the source identifiers."
)


print("\n" + "=" * 60)

print("REAL MULTI-DOCUMENT ANALYSIS TEST")

print("=" * 60)

print("\nMODEL:", MODEL)

print("\nQUESTION:", question)


# 1. Generate the analysis plan.

plan = plan_multi_document_analysis(
    question=question,
    documents=documents
)

print("\nANALYSIS PLAN:")

print(
    json.dumps(
        plan,
        indent=4,
        ensure_ascii=False
    )
)

assert plan["strategy"] == "direct_combined"

assert not plan["requires_clarification"]


# 2. Execute real model generation.

start_time = time.perf_counter()

result = analyze_multi_documents_direct(
    question=question,
    documents=documents,
    model=MODEL
)

elapsed_time = (
    time.perf_counter() - start_time
)


# 3. Display the generated answer.

print("\n" + "=" * 60)

print("GENERATED ANSWER")

print("=" * 60)

print(result["answer"])


# 4. Display source attribution.

print("\n" + "=" * 60)

print("SOURCE MAPPING")

print("=" * 60)

for source in result["sources"]:

    print(
        source["source_id"],
        "->",
        source["source_name"]
    )


# 5. Display execution metrics.

metrics = {

    "analysis_mode": result["analysis_mode"],

    "strategy": result["strategy"],

    "operation": result["operation"],

    "document_count": result["document_count"],

    "processed_documents": result[
        "processed_documents"
    ],

    "response_complete": result[
        "response_complete"
    ],

    "semantic_coverage_verified": result[
        "semantic_coverage_verified"
    ],

    "done_reason": result["done_reason"],

    "total_model_calls": result[
        "total_model_calls"
    ],

    "total_input_tokens": result[
        "total_input_tokens"
    ],

    "total_output_tokens": result[
        "total_output_tokens"
    ],

    "total_duration_seconds": result[
        "total_duration_seconds"
    ],

    "wall_time_seconds": round(
        elapsed_time,
        3
    ),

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


# 6. Validate functional execution.

assert result["analysis_mode"] == "multi_document"

assert result["strategy"] == "direct_combined"

assert result["operation"] == "relationship_analysis"

assert result["document_count"] == 3

assert result["processed_documents"] == 3

assert result["total_model_calls"] == 1

assert len(result["sources"]) == 3

assert result["answer"].strip()

assert result["semantic_coverage_verified"] is False


print("\n" + "=" * 60)

print("LIVE FUNCTIONAL TEST PASSED")

if result["response_complete"]:

    print("Model response completed normally.")

else:

    print("WARNING: Model response may be incomplete.")

print("Answer accuracy requires manual verification.")

print("=" * 60)