import pytest

from backend.response_quality import (
    normalize_comparison_text,
    normalize_sentence,
    detect_repeated_paragraphs,
    detect_repeated_sentences,
    analyze_response_quality,
)


SENTENCE = (
    "Beta Technologies has a higher annual revenue "
    "than Alpha Technologies in the supplied reports."
)

UNRELATED = (
    "The company develops cloud infrastructure "
    "for customers across several international markets."
)


# ----------------------------------------
# Normalization
# ----------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("HELLO WORLD", "hello world"),
        ("  hello   world  ", "hello world"),
        ("**Hello world**", "hello world"),
        ("# Hello world", "hello world"),
        ("", ""),
    ],
)
def test_normalize_comparison_text(text, expected):

    assert normalize_comparison_text(text) == expected


@pytest.mark.parametrize(
    "prefix",
    [
        "",
        "In summary, ",
        "In conclusion, ",
        "Overall, ",
        "To summarize, ",
    ],
)
def test_normalize_sentence(prefix):

    assert normalize_sentence(
        prefix + SENTENCE
    ) == SENTENCE.lower().rstrip(".")


# ----------------------------------------
# Paragraph repetition
# ----------------------------------------

@pytest.mark.parametrize(
    "answer, expected",
    [
        ("", 0),
        (SENTENCE, 0),
        (SENTENCE + "\n\n" + SENTENCE, 1),
        (SENTENCE + "\n\n" + SENTENCE.upper(), 1),
        (
            SENTENCE + "\n\n"
            + SENTENCE.replace(" ", "  "),
            1,
        ),
        (
            SENTENCE + "\n\n**" + SENTENCE + "**",
            1,
        ),
        ("Summary\n\nSummary", 0),
        (
            "```python\n" + SENTENCE + "\n```\n\n"
            "```python\n" + SENTENCE + "\n```",
            0,
        ),
        ("\n\n".join([SENTENCE] * 3), 2),
        (SENTENCE + "\n\n" + UNRELATED, 0),
    ],
)
def test_paragraph_repetition(answer, expected):

    result = detect_repeated_paragraphs(answer)

    assert result["repeated_paragraph_count"] == expected

    assert result["has_repeated_paragraphs"] == (
        expected > 0
    )


# ----------------------------------------
# Sentence repetition
# ----------------------------------------

@pytest.mark.parametrize(
    "answer, expected",
    [
        ("", 0),
        (SENTENCE, 0),
        (SENTENCE + " " + SENTENCE, 1),
        (SENTENCE + "\n\n" + SENTENCE, 1),
        (
            SENTENCE + "\n\nIn summary, " + SENTENCE,
            1,
        ),
        (
            SENTENCE + "\n\nIn conclusion, " + SENTENCE,
            1,
        ),
        (SENTENCE + " " + SENTENCE.upper(), 1),
        (
            SENTENCE + " "
            + SENTENCE.replace("supplied", "provided"),
            1,
        ),
        (SENTENCE + " " + UNRELATED, 0),
        ("Hello world. Hello world.", 0),
        (
            "```python\n" + SENTENCE + "\n```\n\n"
            "```python\n" + SENTENCE + "\n```",
            0,
        ),
        (" ".join([SENTENCE] * 3), 2),
    ],
)
def test_sentence_repetition(answer, expected):

    result = detect_repeated_sentences(answer)

    assert result["repeated_sentence_count"] == expected

    assert result["has_repeated_sentences"] == (
        expected > 0
    )


def test_sentence_scan_limit():

    result = detect_repeated_sentences(
        " ".join([SENTENCE] * 10),
        max_sentences=3,
    )

    assert result["sentence_count"] == 3
    assert result["scan_truncated"] is True
    assert result["repeated_sentence_count"] == 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_words": 0},
        {"max_sentences": 0},
        {"similarity_threshold": 0},
        {"similarity_threshold": 1.1},
    ],
)
def test_invalid_sentence_settings(kwargs):

    with pytest.raises(ValueError):

        detect_repeated_sentences(
            SENTENCE,
            **kwargs,
        )


# ----------------------------------------
# Unified diagnostics
# ----------------------------------------

def test_empty_response():

    result = analyze_response_quality("")

    assert result["quality_check_performed"] is True
    assert result["character_count"] == 0
    assert result["word_count"] == 0
    assert result["potential_repetition_detected"] is False


def test_clean_response():

    result = analyze_response_quality(SENTENCE)

    assert result["character_count"] == len(SENTENCE)
    assert result["word_count"] == len(SENTENCE.split())
    assert result["potential_repetition_detected"] is False


def test_repeated_response():

    result = analyze_response_quality(
        SENTENCE + "\n\n" + SENTENCE
    )

    assert result["repeated_paragraph_count"] == 1
    assert result["repeated_sentence_count"] == 1
    assert result["potential_repetition_detected"] is True


def test_repetition_ratios():

    result = analyze_response_quality(
        SENTENCE + "\n\n" + SENTENCE
    )

    assert result["paragraph_repetition_ratio"] == 0.5
    assert result["sentence_repetition_ratio"] == 0.5


def test_near_repetition():

    result = analyze_response_quality(
        SENTENCE + " "
        + SENTENCE.replace("supplied", "provided")
    )

    assert result["near_sentence_repetition_count"] == 1
    assert result["potential_repetition_detected"] is True


def test_no_false_verification():

    result = analyze_response_quality(SENTENCE)

    assert result["semantic_quality_verified"] is False
    assert result["response_modified"] is False


def test_compact_metadata():

    result = analyze_response_quality(SENTENCE)

    assert "repeated_sentences" not in result
    assert "repeated_paragraphs" not in result


def test_unified_scan_limit():

    result = analyze_response_quality(
        " ".join([SENTENCE] * 205)
    )

    assert result["scan_truncated"] is True
    assert result["sentence_count"] == 200