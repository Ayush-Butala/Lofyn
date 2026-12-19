"""Fast regression tests for comprehensive synthesis (no Ollama calls)."""
from unittest.mock import Mock

import pytest

from backend import multi_document as md


QUESTION = (
    "Summarize the entire contents of both reports, including all "
    "financial figures and operational practices."
)


@pytest.fixture
def individual():
    sources = [
        {
            "source_id": "D1",
            "document_id": "alpha",
            "source_name": "alpha_report.txt",
            "filename": "alpha_report.txt",
            "file_type": "txt",
        },
        {
            "source_id": "D2",
            "document_id": "beta",
            "source_name": "beta_report.txt",
            "filename": "beta_report.txt",
            "file_type": "txt",
        },
    ]
    return {
        "operation": "combined_summary",
        "document_count": 2,
        "sources": sources,
        "all_documents_complete": True,
        "attempted_documents": 2,
        "completed_documents": 2,
        "documents_with_findings": 2,
        "failed_documents": 0,
        "document_results": [
            {
                **sources[0],
                "status": "completed",
                "findings": "Alpha annual revenue is USD 12,500,000 [D1].",
                "response_complete": True,
                "analysis_mode": "map_reduce",
            },
            {
                **sources[1],
                "status": "completed",
                "findings": "Beta annual revenue is USD 18,000,000 [D2].",
                "response_complete": True,
                "analysis_mode": "map_reduce",
            },
        ],
    }


def synthesize(monkeypatch, individual, answer):
    generate = Mock(return_value={
        "answer": answer,
        "done": True,
        "done_reason": "stop",
        "input_tokens": 450,
        "output_tokens": 35,
        "total_duration_seconds": 1.0,
    })
    monkeypatch.setattr(md, "generate_document_response", generate)
    result = md.synthesize_multi_document_findings(
        QUESTION, individual, "test-model"
    )
    generate.assert_called_once()
    assert result["total_model_calls"] == 1
    assert result["generation_complete"] is True
    assert result["semantic_coverage_verified"] is False
    return result


def public(individual, synthesis):
    return md.build_multi_document_public_metadata({
        **individual,
        **synthesis,
        "strategy": "comprehensive",
    })


def test_prompt_accounts_for_every_source(individual):
    messages = md.build_multi_document_synthesis_messages(
        QUESTION, individual,
        md.prepare_multi_document_findings(individual),
        md.MultiDocumentOperation.COMBINED_SUMMARY,
    )
    assert "Account for each supplied source: [D1], [D2]" in messages[-1]["content"]
    assert "12,500,000" in messages[-1]["content"]
    assert "18,000,000" in messages[-1]["content"]


def test_complete_synthesis_is_unchanged(monkeypatch, individual):
    answer = "Alpha: USD 12,500,000 [D1]. Beta: USD 18,000,000 [D2]."
    result = synthesize(monkeypatch, individual, answer)
    assert result["answer"] == answer
    assert result["response_complete"] is True
    assert result["synthesis_complete"] is True
    assert result["fallback_used"] is False
    assert result["supplemented_source_ids"] == []


def test_missing_alpha_notes_are_preserved(monkeypatch, individual):
    answer = "Beta annual revenue is USD 18,000,000 [D2]."
    result = synthesize(monkeypatch, individual, answer)
    assert result["answer"].startswith(answer)
    assert "Supplemental individual findings" in result["answer"]
    assert individual["document_results"][0]["findings"] in result["answer"]
    assert result["supplemented_source_ids"] == ["D1"]
    assert result["response_complete"] is False
    assert result["synthesis_complete"] is False
    assert result["fallback_used"] is True
    assert any("D1" in w for w in result["warnings"])
    metadata = public(individual, result)
    assert metadata["citations"]["uncited_source_ids"] == ["D1"]
    assert metadata["citations"]["cited_source_ids"] == ["D2"]
    assert metadata["citations"]["citation_scope"] == "final_synthesis"
    assert metadata["coverage"]["completed_documents"] == 2
    assert metadata["response_complete"] is False
    assert metadata["generation_complete"] is True
    assert metadata["supplemented_source_ids"] == ["D1"]
    assert "_synthesis_citation_answer" not in metadata


def test_no_citations_preserves_both_original_notes(monkeypatch, individual):
    result = synthesize(monkeypatch, individual, "Both reports discuss revenue.")
    assert result["supplemented_source_ids"] == ["D1", "D2"]
    assert "12,500,000" in result["answer"]
    assert "18,000,000" in result["answer"]
    metadata = public(individual, result)
    assert metadata["citations"]["has_evidence_citations"] is False
    assert metadata["citations"]["uncited_source_ids"] == ["D1", "D2"]


def test_code_citation_cannot_hide_missing_source(monkeypatch, individual):
    result = synthesize(monkeypatch, individual,
                        "Example code: `[D1]`. Beta revenue [D2].")
    assert result["supplemented_source_ids"] == ["D1"]


def test_partial_citation_warning(individual):
    metadata = md.validate_multi_document_citations(
        "Beta revenue [D2].", individual["sources"]
    )
    assert metadata["uncited_source_ids"] == ["D1"]
    assert any("D1" in w for w in metadata["warnings"])
    assert metadata["citation_semantics_verified"] is False


def test_failed_source_not_included_as_supplement(monkeypatch, individual):
    individual["document_results"][0].update(
        status="analysis_failed", findings="", response_complete=False
    )
    individual["all_documents_complete"] = False
    individual["completed_documents"] = 1
    individual["documents_with_findings"] = 1
    individual["failed_documents"] = 1
    result = synthesize(monkeypatch, individual, "Beta revenue [D2].")
    assert result["supplemented_source_ids"] == []
    assert result["response_complete"] is False
    assert "Complete individual findings were unavailable" in result["answer"]
    assert "12,500,000" not in result["answer"]


def test_valid_grouped_citations_avoid_fallback(monkeypatch, individual):
    result = synthesize(monkeypatch, individual,
                        "Both reports discuss annual revenue [D1, D2].")
    assert result["supplemented_source_ids"] == []
    # A source ID check cannot establish factual completeness.
    assert result["semantic_coverage_verified"] is False
