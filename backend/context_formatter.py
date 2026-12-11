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

        if chunk.get("page_number") is not None:
            section = f"Page {chunk['page_number']}"

        elif chunk.get("slide_number") is not None:
            section = f"Slide {chunk['slide_number']}"

        elif chunk.get("cell_number") is not None:
            section = f"Cell {chunk['cell_number']}"

        elif chunk.get("sheet_name") is not None:
            section = f"Sheet: {chunk['sheet_name']}"

        else:
            section = "File content"

        key = (
            chunk["document_id"],
            source,
            section
        )

        grouped_sections.setdefault(key, []).append(chunk)

    formatted_sections = []

    for (_, source, section), section_chunks in grouped_sections.items():

        section_chunks.sort(
            key=lambda chunk: chunk["chunk_index"]
        )

        content_parts = []

        for chunk in section_chunks:

            content = chunk["text"]

            header = f"[{section}]"

            if content.startswith(header):
                content = content[len(header):].lstrip()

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

        sections = sources.setdefault(key, set())

        if chunk.get("page_number") is not None:
            sections.add(("Page", chunk["page_number"]))

        elif chunk.get("slide_number") is not None:
            sections.add(("Slide", chunk["slide_number"]))

        elif chunk.get("cell_number") is not None:
            sections.add(("Cell", chunk["cell_number"]))

    lines = []

    for (_, source), sections in sources.items():

        if sections:

            section_text = ", ".join(
                f"{kind} {number}"
                for kind, number in sorted(sections)
            )

            lines.append(f"{source}: {section_text}")

        else:
            lines.append(f"{source}: File excerpts available")

    return "\n".join(lines)