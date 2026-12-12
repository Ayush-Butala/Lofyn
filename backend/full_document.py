import re
from pathlib import Path

from backend.reference_detector import (
    detect_file_references,
)

from backend.document_processor import extract_document_text

DOCUMENT_TYPE_PATTERNS = {
    "pdf": {"pdf"},
    "presentation": {"pptx"},
    "slides": {"pptx"},
    "powerpoint": {"pptx"},
    "spreadsheet": {"xlsx", "csv", "tsv"},
    "excel": {"xlsx"},
    "csv": {"csv"},
    "notebook": {"ipynb"},
    "word document": {"docx"},
    "docx": {"docx"},
    "python file": {"py"},
    "markdown file": {"md"},
    "text file": {"txt"},
}

SECTION_HEADER_PATTERNS = {
    "pdf": r"^\[Page (\d+)\][ \t]*$",
    "pptx": r"^\[Slide (\d+)\][ \t]*$",
    "ipynb": r"^\[Cell (\d+) - ([^\]\n]+)\][ \t]*$",
    "xlsx": r"^\[Sheet: ([^\]\n]+)\][ \t]*$",
}

DEFAULT_CONTEXT_WINDOW = 4096
DEFAULT_OUTPUT_TOKENS = 1024
DEFAULT_PROMPT_RESERVE = 512
DEFAULT_SAFETY_MARGIN = 256

def detect_requested_file_types(
    question: str
) -> set[str]:
    """Identify explicitly requested document types."""

    normalized = question.lower()
    requested_types = set()

    for phrase, extensions in DOCUMENT_TYPE_PATTERNS.items():

        pattern = (
            r"\b"
            + re.escape(phrase)
            + r"\b"
        )

        if re.search(pattern, normalized):
            requested_types.update(extensions)

    return requested_types


def get_document_file_type(
    document: dict
) -> str:
    """Return the normalized document extension."""

    file_type = document.get("file_type")

    if file_type:
        return str(file_type).lower().lstrip(".")

    return (
        Path(document["filename"])
        .suffix.lower()
        .lstrip(".")
    )


def format_document_choices(
    documents: list[dict]
) -> str:
    """Format available documents for clarification."""

    return "\n".join(
        "- " + (
            document.get("relative_path")
            or document["filename"]
        )
        for document in documents
    )


def resolve_full_document(
    question: str,
    documents: list[dict],
    folder_id: str | None = None,
) -> dict:
    """Select one document for complete analysis."""

    ready_documents = [
        document
        for document in documents
        if document.get("status") == "ready"
        and (
            folder_id is None
            or document.get("folder_id") == folder_id
        )
    ]

    result = {
        "document": None,
        "message": None,
    }

    # 1. No available documents
    if not ready_documents:

        result["message"] = (
            "No indexed documents are available. "
            "Please upload a document first."
        )

        return result

    # 2. Detect explicit filename references
    references = detect_file_references(
        question,
        ready_documents
    )

    referenced_ids = {
        reference["document_id"]
        for reference in references
    }

    candidates = ready_documents

    if referenced_ids:

        candidates = [
            document
            for document in ready_documents
            if document["id"] in referenced_ids
        ]

    else:

        # 3. Filter by explicitly requested file type
        requested_types = detect_requested_file_types(
            question
        )

        if requested_types:

            candidates = [
                document
                for document in ready_documents
                if get_document_file_type(document)
                in requested_types
            ]

    # 4. No matching document
    if not candidates:

        result["message"] = (
            "No indexed document matches "
            "the requested file type.\n\n"
            "Available documents:\n"
            + format_document_choices(
                ready_documents
            )
        )

        return result

    # 5. Multiple matching documents
    if len(candidates) > 1:

        result["message"] = (
            "Please specify which document "
            "you would like me to analyze.\n\n"
            "Matching documents:\n"
            + format_document_choices(candidates)
        )

        return result

    # 6. Exactly one matching document
    result["document"] = candidates[0]

    return result

def load_full_document(document: dict) -> dict:
    """Extract the complete text of an indexed document."""

    if document.get("status") != "ready":
        raise ValueError(
            "Document is not ready for analysis."
        )

    stored_path = document.get("stored_path")

    if not stored_path:
        raise ValueError(
            "Document storage path is missing."
        )

    file_path = Path(stored_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            "The original stored document could not be found."
        )

    file_type = get_document_file_type(document)

    if not file_type:
        raise ValueError(
            "Document file type could not be determined."
        )

    text = extract_document_text(
        file_path,
        file_type
    )

    if not isinstance(text, str) or not text.strip():
        raise ValueError(
            "No extractable text was found in the document."
        )

    return {
        "document_id": document["id"],
        "filename": document["filename"],
        "relative_path": document.get("relative_path"),
        "file_type": file_type,
        "text": text,
        "character_count": len(text),
        "estimated_tokens": estimate_tokens(text),
    }

def prepare_document_sections(
    document: dict
) -> list[dict]:
    """Split extracted text into meaningful sections."""

    text = document["text"]
    file_type = document["file_type"]

    if not text.strip():
        return []

    pattern = SECTION_HEADER_PATTERNS.get(
        file_type
    )

    # Documents without structural markers
    if pattern is None:

        return [{
            "section_index": 1,
            "section_label": "Complete document",
            "text": text,
            "character_count": len(text),
            "estimated_tokens": estimate_tokens(text),
        }]

    matches = list(
        re.finditer(
            pattern,
            text,
            flags=re.MULTILINE
        )
    )

    # Fallback when no markers are found
    if not matches:

        return [{
            "section_index": 1,
            "section_label": "Complete document",
            "text": text,
            "character_count": len(text),
            "estimated_tokens": estimate_tokens(text),
        }]

    sections = []

    # Preserve any meaningful text before
    # the first structural marker
    prefix = text[:matches[0].start()]

    if prefix.strip():

        sections.append({
            "section_index": 1,
            "section_label": "Document introduction",
            "text": prefix,
            "character_count": len(prefix),
            "estimated_tokens": estimate_tokens(prefix),
        })

    # Extract each structural section
    for index, match in enumerate(matches):

        start = match.start()

        # Preserve leading whitespace when there is
        # no separate introduction section.
        if index == 0 and not prefix.strip():
            start = 0

        if index + 1 < len(matches):
            end = matches[index + 1].start()
        else:
            end = len(text)

        section_text = text[start:end]

        section_label = (
            match.group(0)
            .strip()
            .strip("[]")
        )

        sections.append({
            "section_index": len(sections) + 1,
            "section_label": section_label,
            "text": section_text,
            "character_count": len(section_text),
            "estimated_tokens": estimate_tokens(section_text),
        })

    return sections

def estimate_tokens(text: str) -> int:
    """Estimate token usage conservatively."""

    if not text:
        return 0

    character_estimate = (
        len(text) + 2
    ) // 3

    byte_estimate = (
        len(text.encode("utf-8")) + 3
    ) // 4

    return max(
        character_estimate,
        byte_estimate
    )

def calculate_document_budget(
    question: str = "",
    context_window: int = DEFAULT_CONTEXT_WINDOW,
    output_tokens: int = DEFAULT_OUTPUT_TOKENS,
    prompt_reserve: int = DEFAULT_PROMPT_RESERVE,
    safety_margin: int = DEFAULT_SAFETY_MARGIN,
) -> dict:
    """Calculate available tokens for document analysis."""

    if context_window <= 0:
        raise ValueError(
            "Context window must be positive."
        )

    if output_tokens <= 0:
        raise ValueError(
            "Output token budget must be positive."
        )

    if prompt_reserve < 0 or safety_margin < 0:
        raise ValueError(
            "Reserved token values cannot be negative."
        )

    question_tokens = estimate_tokens(
        question
    )

    # Reserve at least 384 tokens for instructions.
    # Increase the prompt budget for longer questions.
    effective_prompt_reserve = max(
        prompt_reserve,
        384 + question_tokens
    )

    available_tokens = (
        context_window
        - output_tokens
        - effective_prompt_reserve
        - safety_margin
    )

    if available_tokens < 256:
        raise ValueError(
            "Insufficient context window for "
            "document analysis."
        )

    return {
        "context_window": context_window,
        "output_tokens": output_tokens,
        "question_tokens": question_tokens,
        "prompt_reserve": effective_prompt_reserve,
        "safety_margin": safety_margin,
        "document_tokens": available_tokens,
    }

def select_document_analysis_mode(
    document: dict,
    budget: dict,
) -> str:
    """Choose direct or batched document analysis."""

    text = document["text"]

    if not text.strip():
        raise ValueError(
            "Cannot analyze an empty document."
        )

    document_tokens = estimate_tokens(
        text
    )

    if document_tokens <= budget["document_tokens"]:
        return "direct"

    return "batched"

def split_text_by_token_budget(
    text: str,
    max_tokens: int,
) -> list[str]:
    """Split oversized text without losing content."""

    if max_tokens <= 0:
        raise ValueError(
            "Token budget must be positive."
        )

    if not text:
        return []

    if estimate_tokens(text) <= max_tokens:
        return [text]

    parts = []
    start = 0

    while start < len(text):

        remaining = text[start:]

        if estimate_tokens(remaining) <= max_tokens:
            parts.append(remaining)
            break

        # Find the largest prefix that fits.
        low = 1
        high = min(
            len(remaining),
            max_tokens * 3
        )

        best = 0

        while low <= high:

            middle = (low + high) // 2

            candidate = remaining[:middle]

            if estimate_tokens(candidate) <= max_tokens:

                best = middle
                low = middle + 1

            else:

                high = middle - 1

        if best == 0:
            raise ValueError(
                "Unable to split text within "
                "the supplied token budget."
            )

        candidate = remaining[:best]

        # Prefer natural boundaries near the end.
        minimum_boundary = int(best * 0.6)

        split_position = best

        for separator in ("\n\n", "\n", " "):

            boundary = candidate.rfind(separator)

            if boundary >= minimum_boundary:

                split_position = (
                    boundary + len(separator)
                )

                break

        part = remaining[:split_position]

        parts.append(part)

        start += split_position

    return parts

def split_oversized_section(
    section: dict,
    max_tokens: int,
) -> list[dict]:
    """Split a large section while preserving its identity."""

    text_parts = split_text_by_token_budget(
        section["text"],
        max_tokens
    )

    total_parts = len(text_parts)

    results = []

    for index, text_part in enumerate(
        text_parts,
        start=1
    ):

        results.append({
            **section,

            "text": text_part,

            "character_count": len(text_part),

            "estimated_tokens": estimate_tokens(
                text_part
            ),

            "part_index": index,

            "total_parts": total_parts,
        })

    return results

def create_document_batches(
    sections: list[dict],
    max_tokens: int,
) -> list[dict]:
    """Group document sections into token-limited batches."""

    if max_tokens <= 0:
        raise ValueError(
            "Batch token budget must be positive."
        )

    if not sections:
        return []

    prepared_sections = []

    # Split sections that cannot fit individually.
    for section in sections:

        parts = split_oversized_section(
            section,
            max_tokens
        )

        prepared_sections.extend(parts)

    batches = []

    current_sections = []
    current_tokens = 0

    def save_current_batch():

        if not current_sections:
            return

        batch_text = "".join(
            section["text"]
            for section in current_sections
        )

        section_labels = list(
            dict.fromkeys(
                section["section_label"]
                for section in current_sections
            )
        )

        batches.append({
            "batch_index": len(batches) + 1,

            "sections": list(current_sections),

            "section_labels": section_labels,

            "section_count": len(section_labels),

            "part_count": len(current_sections),

            "text": batch_text,

            "character_count": len(batch_text),

            "estimated_tokens": estimate_tokens(
                batch_text
            ),
        })

    # Group consecutive sections.
    for section in prepared_sections:

        section_tokens = estimate_tokens(
            section["text"]
        )

        if (
            current_sections
            and current_tokens + section_tokens
            > max_tokens
        ):

            save_current_batch()

            current_sections = []
            current_tokens = 0

        current_sections.append(section)

        current_tokens += section_tokens

    # Save the final batch.
    save_current_batch()

    return batches