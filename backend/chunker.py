from backend.operations import check_cancelled
import re
import ast

def split_text_into_chunks(
    text,
    chunk_size=1000,
    chunk_overlap=200
):
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError(
            "Chunk overlap must be non-negative "
            "and smaller than chunk size."
        )

    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:

        check_cancelled()
        end = min(start + chunk_size, text_length)

        if end < text_length:

            # Prefer boundaries in the latter half
            # of the proposed chunk.
            search_start = start + chunk_size // 2

            for separator in (
                "\n\n", "\n", ". ", "? ", "! ", " "
            ):
                check_cancelled()
                boundary = text.rfind(
                    separator,
                    search_start,
                    end
                )

                if boundary != -1:
                    end = boundary + len(separator)
                    break

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        # Preserve overlap while guaranteeing progress.
        start = max(start + 1, end - chunk_overlap)

    return chunks

def split_structured_text(
    text,
    section_pattern,
    chunk_size=1000,
    chunk_overlap=200,
    line_aware=False
):
    splitter = (
    split_text_by_lines
    if line_aware
    else split_text_into_chunks
    )

    sections = re.split(
        section_pattern,
        text,
        flags=re.MULTILINE
    )

    chunks = []

    # Handle any text before the first section.
    if sections[0].strip():
        chunks.extend(
            splitter(
                sections[0],
                chunk_size,
                chunk_overlap
            )
        )

    for index in range(1, len(sections), 2):
        check_cancelled()
        header = sections[index].strip()
        content = sections[index + 1].strip()

        if not content:
            continue

        available_size = chunk_size - len(header) - 1

        if available_size <= 0:
            raise ValueError("Section header is too long.")

        section_chunks = splitter(
            content,
            chunk_size=available_size,
            chunk_overlap=min(
                chunk_overlap,
                available_size - 1
            )
        )

        for chunk in section_chunks:
            check_cancelled()
            chunks.append(f"{header}\n{chunk}")

    return chunks

def chunk_python_code(
    text,
    chunk_size=1000,
    chunk_overlap=200
):
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return split_text_into_chunks(
            text,
            chunk_size,
            chunk_overlap
        )

    lines = text.splitlines()
    chunks = []
    current_line = 0

    def add_section(header, content):
        if not content.strip():
            return

        available_size = chunk_size - len(header) - 1

        if available_size <= 0:
            chunks.extend(
                split_text_into_chunks(
                    content,
                    chunk_size,
                    chunk_overlap
                )
            )
            return

        section_chunks = split_text_into_chunks(
            content,
            chunk_size=available_size,
            chunk_overlap=min(
                chunk_overlap,
                available_size - 1
            )
        )

        for chunk in section_chunks:
            check_cancelled()
            chunks.append(f"{header}\n{chunk}")

    for node in tree.body:

        check_cancelled()
        if not isinstance(
            node,
            (ast.FunctionDef,
             ast.AsyncFunctionDef,
             ast.ClassDef)
        ):
            continue

        start_line = node.lineno - 1

        # Include decorators when present.
        if node.decorator_list:
            start_line = min(
                start_line,
                min(
                    decorator.lineno - 1
                    for decorator in node.decorator_list
                )
            )

        end_line = node.end_lineno

        # Preserve imports, constants and other
        # module-level code between definitions.
        if start_line > current_line:
            content = "\n".join(
                lines[current_line:start_line]
            )

            add_section(
                f"[Module code | Lines "
                f"{current_line + 1}-{start_line}]",
                content
            )

        if isinstance(node, ast.ClassDef):
            section_type = "Class"
        elif isinstance(node, ast.AsyncFunctionDef):
            section_type = "Async function"
        else:
            section_type = "Function"

        header = (
            f"[{section_type}: {node.name} | "
            f"Lines {start_line + 1}-{end_line}]"
        )

        content = "\n".join(
            lines[start_line:end_line]
        )

        add_section(header, content)

        current_line = end_line

    # Preserve remaining module-level code.
    if current_line < len(lines):
        content = "\n".join(lines[current_line:])

        add_section(
            f"[Module code | Lines "
            f"{current_line + 1}-{len(lines)}]",
            content
        )

    return chunks

def split_text_by_lines(
    text,
    chunk_size=1000,
    chunk_overlap=200
):
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Invalid chunk overlap.")

    if not text.strip():
        return []

    lines = text.splitlines()

    chunks = []
    current_lines = []
    current_length = 0

    for line in lines:

        check_cancelled()
        line_length = len(line) + 1

        # Handle unusually long individual lines.
        if len(line) > chunk_size:

            if current_lines:
                chunk = "\n".join(current_lines)

                if chunk.strip():
                    chunks.append(chunk)

                current_lines = []
                current_length = 0

            chunks.extend(
                split_text_into_chunks(
                    line,
                    chunk_size,
                    chunk_overlap
                )
            )

            continue

        # Start a new chunk when the limit is reached.
        if (
            current_lines
            and current_length + line_length > chunk_size
        ):
            chunk = "\n".join(current_lines)

            if chunk.strip():
                chunks.append(chunk)

            overlap_lines = []
            overlap_length = 0

            # Preserve complete lines in the overlap.
            for previous_line in reversed(current_lines):

                check_cancelled()
                previous_length = len(previous_line) + 1

                if (
                    overlap_length + previous_length
                    > chunk_overlap
                ):
                    break

                if (
                    overlap_length
                    + previous_length
                    + line_length
                    > chunk_size
                ):
                    break

                overlap_lines.insert(0, previous_line)
                overlap_length += previous_length

            current_lines = overlap_lines
            current_length = overlap_length

        current_lines.append(line)
        current_length += line_length

    if current_lines:
        chunk = "\n".join(current_lines)

        if chunk.strip():
            chunks.append(chunk)

    return chunks

def chunk_document(
    text,
    file_type,
    chunk_size=1000,
    chunk_overlap=200
):
    file_type = file_type.lower().lstrip(".")

    if file_type == "py":
        return chunk_python_code(
            text,
            chunk_size,
            chunk_overlap
        )

    section_patterns = {
        "pdf": r"^(\[Page \d+\])$",
        "pptx": r"^(\[Slide \d+\])$",
        "ipynb": r"^(\[Cell \d+ - [^\]\n]+\])$",
        "xlsx": r"^(\[Sheet: [^\]\n]+\])$"
    }

    if file_type in section_patterns:
        return split_structured_text(
            text,
            section_patterns[file_type],
            chunk_size,
            chunk_overlap,
            line_aware=(file_type == "xlsx")
        )

    code_file_types = {
        "cpp", "c", "h", "hpp",
        "java", "go", "rs", "cs",
        "html", "css", "js", "ts",
        "jsx", "tsx", "sql",
        "sh", "bat", "ps1",
        "json", "yaml", "yml",
        "toml", "xml", "ini"
    }

    if file_type in code_file_types:
        return split_text_by_lines(
            text,
            chunk_size,
            chunk_overlap
        )

    if file_type in {"csv", "tsv"}:
        return split_text_by_lines(
            text,
            chunk_size,
            chunk_overlap=0
        )

    return split_text_into_chunks(
        text,
        chunk_size,
        chunk_overlap
    )