import re


SECTION_FIELDS = {
    "page": "page_number",
    "slide": "slide_number",
    "cell": "cell_number"
}


def validate_section_references(
    answer: str,
    retrieved_chunks: list[dict]
) -> list[str]:
    """Detect unsupported section headings in generated answers."""

    available_sections = {
        "page": set(),
        "slide": set(),
        "cell": set()
    }

    for chunk in retrieved_chunks:

        for section_type, field in SECTION_FIELDS.items():

            number = chunk.get(field)

            if number is not None:

                available_sections[section_type].add(
                    number
                )

    if not any(available_sections.values()):
        return []

    pattern = (
        r"^\s*(?:#{1,6}\s*)?"
        r"(?:[-*]\s+)?"
        r"(?:\*\*|__)?"
        r"(page|slide|cell)\s+"
        r"(\d+)\b"
    )

    invalid_references = set()

    for line in answer.splitlines():

        match = re.match(
            pattern,
            line,
            flags=re.IGNORECASE
        )

        if not match:
            continue

        section_type = match.group(1).lower()
        number = int(match.group(2))

        if number not in available_sections[section_type]:

            invalid_references.add(
                (section_type, number)
            )

    return [
        f"{section_type.capitalize()} {number}"
        for section_type, number
        in sorted(invalid_references)
    ]