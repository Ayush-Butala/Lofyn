import re


def extract_chunk_metadata(text: str) -> dict:
    """Extract structural metadata from a chunk header."""

    if not text or not text.strip():
        return {}

    header = text.strip().splitlines()[0].strip()

    # PDF page
    match = re.fullmatch(r"\[Page (\d+)\]", header)

    if match:
        return {
            "section_type": "page",
            "page_number": int(match.group(1))
        }

    # PowerPoint slide
    match = re.fullmatch(r"\[Slide (\d+)\]", header)

    if match:
        return {
            "section_type": "slide",
            "slide_number": int(match.group(1))
        }

    # Excel sheet
    match = re.fullmatch(r"\[Sheet: (.+)\]", header)

    if match:
        return {
            "section_type": "sheet",
            "sheet_name": match.group(1).strip()
        }

    # Jupyter notebook cell
    match = re.fullmatch(
        r"\[Cell (\d+) - (.+)\]",
        header
    )

    if match:
        return {
            "section_type": "cell",
            "cell_number": int(match.group(1)),
            "cell_type": match.group(2).strip()
        }

    # Python function or class
    match = re.fullmatch(
        r"\[(Function|Class): (.+?) \| Lines (\d+)-(\d+)\]",
        header
    )

    if match:
        return {
            "section_type": match.group(1).lower(),
            "symbol_name": match.group(2).strip(),
            "start_line": int(match.group(3)),
            "end_line": int(match.group(4))
        }

    # Python module-level code
    match = re.fullmatch(
        r"\[Module code \| Lines (\d+)-(\d+)\]",
        header
    )

    if match:
        return {
            "section_type": "module",
            "start_line": int(match.group(1)),
            "end_line": int(match.group(2))
        }

    # Regular unstructured text
    return {}