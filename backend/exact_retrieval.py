from backend.reference_detector import (
    detect_section_references,
    detect_file_references
)

from backend.rag import (
    retrieve_file_chunks,
    retrieve_section_range
)


SECTION_FILE_TYPES = {
    "page": "pdf",
    "slide": "pptx",
    "cell": "ipynb"
}

SECTION_NUMBER_FIELDS = {
    "page": "page_number",
    "slide": "slide_number",
    "cell": "cell_number"
}

def format_number_ranges(numbers: list[int]) -> str:
    """Convert consecutive numbers into compact ranges."""

    numbers = sorted(set(numbers))

    if not numbers:
        return "None"

    ranges = []

    start = previous = numbers[0]

    for number in numbers[1:]:

        if number == previous + 1:
            previous = number
            continue

        if start == previous:
            ranges.append(str(start))
        else:
            ranges.append(f"{start}-{previous}")

        start = previous = number

    if start == previous:
        ranges.append(str(start))
    else:
        ranges.append(f"{start}-{previous}")

    return ", ".join(ranges)

def resolve_exact_retrieval(
    question: str,
    conversation_id: int,
    documents: list[dict],
    folder_id: str | None = None
) -> dict:
    """Resolve explicit document and section references."""

    # Restrict retrieval to successfully indexed documents.
    documents = [
        document
        for document in documents
        if document.get("status") == "ready"
        and (
            folder_id is None
            or document.get("folder_id") == folder_id
        )
    ]

    section_references = detect_section_references(
        question
    )

    file_references = detect_file_references(
        question,
        documents
    )

    result = {
        "handled": False,
        "chunks": [],
        "message": None,
        "warnings": []
    }

    if not section_references and not file_references:
        return result

    result["handled"] = True

    # Group matches by the actual reference used.
    reference_groups = {}

    for reference in file_references:

        name = reference["reference"]

        reference_groups.setdefault(name, set()).add(
            reference["document_id"]
        )

    # Do not silently select ambiguous filenames.
    for name, document_ids in reference_groups.items():

        if len(document_ids) > 1:

            paths = [
                document.get("relative_path")
                or document["filename"]
                for document in documents
                if document["id"] in document_ids
            ]

            result["message"] = (
                f"Multiple uploaded files match '{name}'. "
                "Please specify which file you mean:\n\n"
                + "\n".join(
                    f"- {path}" for path in paths
                )
            )

            return result

    selected_ids = {
        reference["document_id"]
        for reference in file_references
    }

    selected_documents = [
        document
        for document in documents
        if not selected_ids
        or document["id"] in selected_ids
    ]

    retrieved_chunks = []

    # Handle explicit pages, slides and notebook cells.
    if section_references:

        for reference in section_references:

            section_type = reference["section_type"]

            start = reference["start_number"]
            end = reference["end_number"]

            if start <= 0 or end < start:

                result["message"] = (
                    "Please provide a valid section number "
                    "or an ascending section range."
                )

                return result

            expected_type = SECTION_FILE_TYPES[
                section_type
            ]

            matching_documents = [
                document
                for document in selected_documents
                if document["filename"]
                .lower()
                .endswith("." + expected_type)
            ]

            if not matching_documents:

                result["message"] = (
                    f"No matching indexed {expected_type.upper()} "
                    "document is available for this request."
                )

                return result

            if len(matching_documents) > 1:

                paths = [
                    document.get("relative_path")
                    or document["filename"]
                    for document in matching_documents
                ]

                result["message"] = (
                    f"Multiple documents contain {section_type}s. "
                    "Please specify which document you mean:\n\n"
                    + "\n".join(
                        f"- {path}" for path in paths
                    )
                )

                return result

            document = matching_documents[0]

            chunks = retrieve_section_range(
                section_type=section_type,
                start_number=start,
                end_number=end,
                conversation_id=conversation_id,
                folder_id=folder_id,
                allowed_document_ids=[document["id"]]
            )

            number_field = SECTION_NUMBER_FIELDS[
                section_type
            ]

            available_numbers = {
                chunk[number_field]
                for chunk in chunks
            }

                        # Check whether the requested range is complete.
            expected_count = end - start + 1

            if len(available_numbers) < expected_count:

                available_text = format_number_ranges(
                    list(available_numbers)
                )

                if expected_count <= 10000:

                    missing_numbers = [
                        number
                        for number in range(start, end + 1)
                        if number not in available_numbers
                    ]

                    missing_text = format_number_ranges(
                        missing_numbers
                    )

                else:

                    missing_text = (
                        "All requested sections except "
                        "the available sections listed above"
                    )

                result["warnings"].append(
                    f"Requested {section_type}s {start}-{end} "
                    f"from {document['filename']}.\n"
                    f"Available {section_type}s: "
                    f"{available_text}.\n"
                    f"Unavailable {section_type}s: "
                    f"{missing_text}.\n"
                    f"Only {len(available_numbers)} of "
                    f"{expected_count} requested sections "
                    "have indexed text."
                )

            retrieved_chunks.extend(chunks)

    # Handle explicit filenames without section references.
    else:

        for document in selected_documents:

            source = (
                document.get("relative_path")
                or document["filename"]
            )

            chunks = retrieve_file_chunks(
                filename=source,
                conversation_id=conversation_id,
                folder_id=folder_id,
                allowed_document_ids=[document["id"]]
            )

            retrieved_chunks.extend(chunks)

    # Remove duplicate chunks from overlapping references.
    unique_chunks = {
        chunk["chunk_id"]: chunk
        for chunk in retrieved_chunks
    }

    result["chunks"] = sorted(
        unique_chunks.values(),
        key=lambda chunk: (
            chunk["document_id"],
            chunk["chunk_index"]
        )
    )

    if not result["chunks"]:

        result["message"] = (
            "No indexed text was found for the "
            "requested document or section."
        )

    return result