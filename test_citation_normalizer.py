import pytest

from backend.citation_normalizer import (
    normalize_citations,
    extract_citation_ids,
    iter_response_segments,
)


@pytest.mark.parametrize(
    "original, expected",
    [
        ("[Source D1]", "[D1]"),
        ("[source d2]", "[D2]"),
        ("[ D1 ]", "[D1]"),
        ("[D1; D2]", "[D1, D2]"),
        ("[D1, Source D2]", "[D1, D2]"),
        ("[D1, D1, D2]", "[D1, D2]"),
        ("[D2, D1, D2]", "[D2, D1]"),
        ("[Source D99]", "[D99]"),
        ("[D99]", "[D99]"),
        ("[D1]", "[D1]"),
        ("[D1, D2]", "[D1, D2]"),
        (
            "Revenue [Source D1].",
            "Revenue [D1]."
        ),
        (
            "[Source D1] and [source d2]",
            "[D1] and [D2]"
        ),
        ("[Page 9]", "[Page 9]"),
        ("[Slide 2]", "[Slide 2]"),
        ("[Cell 4]", "[Cell 4]"),
        ("[D1 and D2]", "[D1 and D2]"),
        ("[D]", "[D]"),
        ("Ordinary text.", "Ordinary text."),
        ("", ""),
    ]
)
def test_citation_normalization(original, expected):

    assert normalize_citations(original) == expected


@pytest.mark.parametrize(
    "original, expected",
    [
        (
            "`[Source D1]`",
            "`[Source D1]`"
        ),
        (
            "``[Source D1]`` [Source D2]",
            "``[Source D1]`` [D2]"
        ),
        (
            "[Source D1] `[Source D2]`",
            "[D1] `[Source D2]`"
        ),
        (
            '```python\nx = "[Source D1]"\n```',
            '```python\nx = "[Source D1]"\n```'
        ),
        (
            '[Source D1]\n```\n[Source D2]\n```\n[Source D3]',
            '[D1]\n```\n[Source D2]\n```\n[D3]'
        ),
        (
            '~~~python\n[Source D1]\n~~~',
            '~~~python\n[Source D1]\n~~~'
        ),
        (
            '[Source D1]\n```\n[Source D2]',
            '[D1]\n```\n[Source D2]'
        ),
        (
            '```\n[Source D1]\n````\n[Source D2]',
            '```\n[Source D1]\n````\n[D2]'
        ),
        (
            "Text ` and [Source D1]",
            "Text ` and [D1]"
        ),
        (
            "Code: `[D99]`. Evidence [source d1].",
            "Code: `[D99]`. Evidence [D1]."
        ),
        (
            '```python\r\n[Source D1]\r\n```\r\n[Source D2]',
            '```python\r\n[Source D1]\r\n```\r\n[D2]'
        ),
        (
            '   ```python\n[Source D1]\n   ```\n[Source D2]',
            '   ```python\n[Source D1]\n   ```\n[D2]'
        ),
    ]
)
def test_code_protection(original, expected):

    assert normalize_citations(original) == expected


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("[D1], [D2]", {"D1", "D2"}),
        ("[Source D1]", {"D1"}),
        ("[source d1; D2; D1]", {"D1", "D2"}),
        ("[Source D99]", {"D99"}),
        ("`[D1]`", set()),
        ("```\n[D1]\n```", set()),
        ("[D1] `[D99]`", {"D1"}),
        ("[D1]\n```\n[D2]", {"D1"}),
        ("~~~\n[D1]\n~~~\n[D2]", {"D2"}),
        ("Ordinary text.", set()),
        ("", set()),
        ("[Page 9] [Slide 2]", set()),
        ("[D1, D2, D1]", {"D1", "D2"}),
        ("[D1] [Source D99]", {"D1", "D99"}),
    ]
)
def test_citation_extraction(answer, expected):

    assert extract_citation_ids(answer) == expected


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "[Source D1]",
        "[source d1; D2; D1]",
        "[D1, D2]",
        "[Source D99]",
        "`[Source D1]` [Source D2]",
        "```\n[Source D1]\n```\n[Source D2]",
        "Ordinary text.",
    ]
)
def test_normalization_idempotency(answer):

    normalized = normalize_citations(answer)

    assert normalize_citations(normalized) == normalized


@pytest.mark.parametrize(
    "answer",
    [
        "",
        "Ordinary text.",
        "[Source D1]",
        "Text `[D1]` more text.",
        "```\n[D1]\n```\n[D2]",
        "~~~\n[D1]\n~~~",
        "[D1]\n```\n[D2]",
        "Unmatched ` backtick.",
    ]
)
def test_segment_preservation(answer):

    reconstructed = "".join(
        text
        for text, protected in iter_response_segments(answer)
    )

    assert reconstructed == answer


@pytest.mark.parametrize(
    "answer",
    [
        "[Source D1]",
        "[source d1; D2]",
        "[Source D99]",
        "`[D1]` [Source D2]",
        "```\n[D1]\n```\n[Source D2]",
        "",
    ]
)
def test_extraction_consistency(answer):

    assert extract_citation_ids(answer) == (
        extract_citation_ids(
            normalize_citations(answer)
        )
    )