"""Lightweight response quality diagnostics."""

import re
from difflib import SequenceMatcher

from backend.citation_normalizer import (
    iter_response_segments,
)


def normalize_comparison_text(text: str) -> str:
    """Normalize text for exact repetition detection."""

    text = text.casefold()

    text = re.sub(r"[*_`#]", "", text)

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def detect_repeated_paragraphs(
    answer: str,
    min_words: int = 8,
) -> dict:
    """Detect repeated prose paragraphs without editing the answer."""

    seen = set()
    repeated = []
    paragraph_count = 0

    for segment, protected in iter_response_segments(answer):

        if protected:
            continue

        paragraphs = re.split(r"\n\s*\n", segment)

        for paragraph in paragraphs:

            paragraph = paragraph.strip()

            normalized = normalize_comparison_text(
                paragraph
            )

            if len(normalized.split()) < min_words:
                continue

            paragraph_count += 1

            if normalized in seen:

                repeated.append(paragraph)

            else:

                seen.add(normalized)

    repeated_count = len(repeated)

    return {
        "paragraph_count": paragraph_count,
        "repeated_paragraph_count": repeated_count,
        "has_repeated_paragraphs": repeated_count > 0,
        "repetition_ratio": (
            round(repeated_count / paragraph_count, 4)
            if paragraph_count
            else 0.0
        ),
        "repeated_paragraphs": repeated,
    }

def normalize_sentence(text: str) -> str:
    """Normalize prose sentences for repetition detection."""

    text = normalize_comparison_text(text)

    text = re.sub(
        r"^(?:in summary|in conclusion|overall|to summarize)"
        r"\s*[:,]?\s+",
        "",
        text,
    )

    return text.strip(" .!?")

def detect_repeated_sentences(
    answer: str,
    min_words: int = 8,
    similarity_threshold: float = 0.92,
    max_sentences: int = 200,
) -> dict:
    """Detect exact and near-identical prose sentences."""

    if min_words < 1 or max_sentences < 1:
        raise ValueError("Sentence limits must be positive.")

    if not 0 < similarity_threshold <= 1:
        raise ValueError("Invalid similarity threshold.")

    seen = []
    repeated = []

    sentence_count = 0
    exact_count = 0
    near_count = 0
    scan_truncated = False

    for segment, protected in iter_response_segments(answer):

        if protected:
            continue

        sentences = re.split(
            r"(?<=[.!?])\s+|\n+",
            segment,
        )

        for sentence in sentences:

            normalized = normalize_sentence(sentence)

            if len(normalized.split()) < min_words:
                continue

            if sentence_count >= max_sentences:
                scan_truncated = True
                break

            sentence_count += 1

            if normalized in seen:

                exact_count += 1

                repeated.append({
                    "sentence": sentence.strip(),
                    "type": "exact",
                    "similarity": 1.0,
                })

                continue

            best_similarity = max(
                (
                    SequenceMatcher(
                        None,
                        normalized,
                        previous,
                        autojunk=False,
                    ).ratio()
                    for previous in seen
                ),
                default=0.0,
            )

            if best_similarity >= similarity_threshold:

                near_count += 1

                repeated.append({
                    "sentence": sentence.strip(),
                    "type": "near",
                    "similarity": round(
                        best_similarity, 4
                    ),
                })

            seen.append(normalized)

        if scan_truncated:
            break

    repeated_count = exact_count + near_count

    return {
        "sentence_count": sentence_count,
        "exact_repetition_count": exact_count,
        "near_repetition_count": near_count,
        "repeated_sentence_count": repeated_count,
        "has_repeated_sentences": repeated_count > 0,
        "repetition_ratio": (
            round(repeated_count / sentence_count, 4)
            if sentence_count
            else 0.0
        ),
        "scan_truncated": scan_truncated,
        "repeated_sentences": repeated,
    }

def analyze_response_quality(answer: str) -> dict:
    """Generate lightweight diagnostics without modifying the response."""

    paragraph_result = detect_repeated_paragraphs(
        answer
    )

    sentence_result = detect_repeated_sentences(
        answer
    )

    return {
        "quality_check_performed": True,

        "character_count": len(answer),

        "word_count": len(answer.split()),

        "paragraph_count": (
            paragraph_result["paragraph_count"]
        ),

        "sentence_count": (
            sentence_result["sentence_count"]
        ),

        "repeated_paragraph_count": (
            paragraph_result["repeated_paragraph_count"]
        ),

        "repeated_sentence_count": (
            sentence_result["repeated_sentence_count"]
        ),

        "exact_sentence_repetition_count": (
            sentence_result["exact_repetition_count"]
        ),

        "near_sentence_repetition_count": (
            sentence_result["near_repetition_count"]
        ),

        "paragraph_repetition_ratio": (
            paragraph_result["repetition_ratio"]
        ),

        "sentence_repetition_ratio": (
            sentence_result["repetition_ratio"]
        ),

        "potential_repetition_detected": (
            paragraph_result["has_repeated_paragraphs"]
            or sentence_result["has_repeated_sentences"]
        ),

        "scan_truncated": (
            sentence_result["scan_truncated"]
        ),

        "semantic_quality_verified": False,

        "response_modified": False,
    }