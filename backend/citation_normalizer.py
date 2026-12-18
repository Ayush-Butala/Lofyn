import re
from typing import Iterator

# Recognize supported citation variations.
CITATION_PATTERN = re.compile(
    r"\[\s*"
    r"((?:source\s+)?D[0-9]+"
    r"(?:\s*[,;]\s*(?:source\s+)?D[0-9]+)*)"
    r"\s*\]",
    flags=re.IGNORECASE
)


SOURCE_ID_PATTERN = re.compile(
    r"D[0-9]+",
    flags=re.IGNORECASE
)

FENCE_OPEN_PATTERN = re.compile(
    r"(?m)^ {0,3}(`{3,}|~{3,})[^\n]*"
    r"(?:\n|$)"
)


BACKTICK_PATTERN = re.compile(
    r"`+"
)

def iter_response_segments(
    answer: str
) -> Iterator[tuple[str, bool]]:
    """Yield response segments and their protection status."""

    position = 0

    while position < len(answer):

        fence = FENCE_OPEN_PATTERN.search(
            answer,
            position
        )

        inline = BACKTICK_PATTERN.search(
            answer,
            position
        )

        # Process fenced code blocks first when
        # they appear before inline code.
        if fence and (
            inline is None
            or fence.start() <= inline.start()
        ):

            if fence.start() > position:

                yield (
                    answer[position:fence.start()],
                    False
                )

            marker = fence.group(1)

            closing_pattern = re.compile(
                r"(?m)^ {0,3}"
                + re.escape(marker[0])
                + r"{"
                + str(len(marker))
                + r",}[ \t\r]*(?:\n|$)"
            )

            closing = closing_pattern.search(
                answer,
                fence.end()
            )

            end = (
                closing.end()
                if closing
                else len(answer)
            )

            yield (
                answer[fence.start():end],
                True
            )

            position = end

        elif inline:

            if inline.start() > position:

                yield (
                    answer[position:inline.start()],
                    False
                )

            marker = inline.group(0)

            closing_pattern = re.compile(
                r"(?<!`)"
                + re.escape(marker)
                + r"(?!`)"
            )

            closing = closing_pattern.search(
                answer,
                inline.end()
            )

            if closing and (
                fence is None
                or closing.start() < fence.start()
            ):

                yield (
                    answer[inline.start():closing.end()],
                    True
                )

                position = closing.end()

            else:

                yield (marker, False)

                position = inline.end()

        else:

            yield (
                answer[position:],
                False
            )

            break

def normalize_citation_group(
    match: re.Match
) -> str:
    """Normalize one recognized citation group."""

    identifiers = SOURCE_ID_PATTERN.findall(
        match.group(1)
    )

    # Standardize capitalization and remove duplicates.
    normalized_ids = list(dict.fromkeys(
        identifier.upper()
        for identifier in identifiers
    ))

    return "[" + ", ".join(normalized_ids) + "]"


def normalize_citations(answer: str) -> str:
    """Normalize citations outside protected code."""

    if not answer:
        return answer

    segments = []

    for text, protected in iter_response_segments(
        answer
    ):

        if protected:

            segments.append(text)

        else:

            segments.append(
                CITATION_PATTERN.sub(
                    normalize_citation_group,
                    text
                )
            )

    return "".join(segments)

def extract_citation_ids(answer: str) -> set[str]:
    """Extract citation identifiers outside protected code."""

    cited_ids = set()

    if not answer:
        return cited_ids

    for text, protected in iter_response_segments(
        answer
    ):

        if protected:
            continue

        for match in CITATION_PATTERN.finditer(text):

            identifiers = SOURCE_ID_PATTERN.findall(
                match.group(1)
            )

            cited_ids.update(
                identifier.upper()
                for identifier in identifiers
            )

    return cited_ids