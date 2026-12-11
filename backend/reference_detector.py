import re


def detect_section_references(question: str) -> list[dict]:
    """Detect explicit page, slide and cell references."""

    if not question or not question.strip():
        return []

    pattern = (
        r"\b(page|pages|slide|slides|cell|cells)"
        r"\s+(\d+)"
        r"(?:\s*(?:-|–|—|to|through)\s*(\d+))?"
        r"\b"
    )

    references = []

    for match in re.finditer(
        pattern,
        question,
        flags=re.IGNORECASE
    ):

        section_type = match.group(1).lower().rstrip("s")

        start_number = int(match.group(2))

        end_number = (
            int(match.group(3))
            if match.group(3)
            else start_number
        )

        reference = {
            "section_type": section_type,
            "start_number": start_number,
            "end_number": end_number
        }

        if reference not in references:
            references.append(reference)

    return references

def detect_file_references(
    question: str,
    documents: list[dict]
) -> list[dict]:
    """Detect references to known uploaded files."""

    if not question or not documents:
        return []

    normalized_question = question.replace("\\", "/")

    candidates = []

    for document in documents:

        filename = document.get("filename") or ""

        relative_path = (
            document.get("relative_path") or ""
        ).replace("\\", "/")

        names = set()

        if filename:
            names.add(filename)

        if relative_path:

            parts = relative_path.split("/")

            # Support full and partial relative paths.
            for index in range(len(parts)):
                names.add("/".join(parts[index:]))

        for name in names:

            candidates.append({
                "reference": name,
                "document_id": document["id"],
                "filename": filename,
                "relative_path": relative_path
            })

    # Prefer longer, more specific references.
    candidates.sort(
        key=lambda item: (
            -len(item["reference"]),
            item["reference"],
            item["document_id"]
        )
    )

    references = []
    occupied_spans = []

    for candidate in candidates:

        name = candidate["reference"]

        pattern = (
            r"(?<![\w./-])"
            + re.escape(name)
            + r"(?![\w/-]|\.[\w])"
        )

        for match in re.finditer(
            pattern,
            normalized_question
        ):

            start, end = match.span()

            overlaps = any(
                start < existing_end
                and end > existing_start
                for existing_start, existing_end
                in occupied_spans
            )

            if overlaps:
                continue

            # Preserve ambiguity when multiple documents
            # match the same reference.
            matching_documents = [
                item
                for item in candidates
                if item["reference"] == name
            ]

            for item in matching_documents:

                if item not in references:
                    references.append(item)

            occupied_spans.append((start, end))

    return references