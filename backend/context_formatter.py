from backend.chunk_metadata import extract_chunk_metadata


def get_section_label(chunk: dict) -> str:
    """Build a readable label from structural metadata."""

    if chunk.get("page_number") is not None:
        return f"Page {chunk['page_number']}"

    if chunk.get("slide_number") is not None:
        return f"Slide {chunk['slide_number']}"

    if chunk.get("cell_number") is not None:
        return f"Cell {chunk['cell_number']}"

    if chunk.get("sheet_name") is not None:
        return f"Sheet: {chunk['sheet_name']}"

    section_type = chunk.get("section_type")

    start_line = chunk.get("start_line")
    end_line = chunk.get("end_line")

    line_range = ""

    if start_line is not None and end_line is not None:
        line_range = f" (Lines {start_line}-{end_line})"

    if section_type in {"function", "class"}:

        symbol_name = chunk.get("symbol_name")

        if symbol_name:
            return (
                f"{section_type.capitalize()} "
                f"{symbol_name}{line_range}"
            )

    if section_type == "module":
        return f"Module code{line_range}"

    return "File content"


def strip_structural_header(chunk: dict) -> str:
    """Remove a recognized and matching structural header."""

    content = chunk["text"]

    lines = content.splitlines(keepends=True)

    if not lines:
        return content

    header_metadata = extract_chunk_metadata(lines[0])

    if not header_metadata:
        return content

    for key, value in header_metadata.items():

        if key in chunk and chunk[key] != value:
            return content

    if get_section_label(header_metadata) != get_section_label(chunk):
        return content

    # Preserve indentation in source code.
    return "".join(lines[1:])


def format_document_context(chunks: list[dict]) -> str:
    """Group retrieved chunks by document and section."""

    if not chunks:
        return ""

    grouped_sections = {}

    for chunk in chunks:

        source = (
            chunk.get("relative_path")
            or chunk["filename"]
        )

        section = get_section_label(chunk)

        key = (
            chunk["document_id"],
            source,
            section
        )

        grouped_sections.setdefault(
            key, []
        ).append(chunk)

    formatted_sections = []

    for (_, source, section), section_chunks in grouped_sections.items():

        section_chunks.sort(
            key=lambda chunk: (
                chunk.get("chunk_index")
                if chunk.get("chunk_index") is not None
                else 0
            )
        )

        content_parts = []

        for chunk in section_chunks:

            content = strip_structural_header(chunk)

            content_parts.append(content)

        content = "\n\n".join(content_parts)

        formatted_sections.append(
            f"--- BEGIN SOURCE ---\n"
            f"File: {source}\n"
            f"Section: {section}\n\n"
            f"{content}\n"
            f"--- END SOURCE ---"
        )

    return "\n\n".join(formatted_sections)


def format_source_availability(chunks: list[dict]) -> str:
    """Describe which source sections are actually available."""

    if not chunks:
        return "No retrieved sources are available."

    sources = {}

    for chunk in chunks:

        source = (
            chunk.get("relative_path")
            or chunk["filename"]
        )

        key = (chunk["document_id"], source)

        sections = sources.setdefault(key, {})

        label = get_section_label(chunk)

        if label == "File content":
            continue

        if chunk.get("page_number") is not None:
            sort_key = (0, chunk["page_number"], label)

        elif chunk.get("slide_number") is not None:
            sort_key = (1, chunk["slide_number"], label)

        elif chunk.get("cell_number") is not None:
            sort_key = (2, chunk["cell_number"], label)

        elif chunk.get("sheet_name") is not None:
            sort_key = (3, 0, label)

        else:
            sort_key = (
                4,
                chunk.get("start_line") or 0,
                label
            )

        sections[label] = sort_key

    lines = []

    for (_, source), sections in sources.items():

        if sections:

            ordered_labels = sorted(
                sections,
                key=sections.get
            )

            section_text = ", ".join(ordered_labels)

            lines.append(f"{source}: {section_text}")

        else:

            lines.append(
                f"{source}: File excerpts available"
            )

    return "\n".join(lines)