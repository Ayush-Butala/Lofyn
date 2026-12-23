from backend.operations import check_cancelled
import pymupdf
from pathlib import Path
import json
from docx import Document
from pptx import Presentation
from openpyxl import load_workbook

# SUPPORTED FILE TYPES

TEXT_FILE_TYPES = {
    # Documents
    "txt", "md", "rst",

    # Programming languages
    "py", "cpp", "c", "h", "hpp",
    "java", "go", "rs", "cs",

    # Web development
    "html", "css", "js", "ts", "jsx", "tsx",

    # Database
    "sql",

    # Configuration
    "json", "yaml", "yml", "toml", "xml", "ini",

    # Data
    "csv", "tsv",

    # Scripts
    "sh", "bat", "ps1"
}

SUPPORTED_FILE_TYPES = TEXT_FILE_TYPES | {
    "pdf", "docx", "pptx", "xlsx", "ipynb"
}

# PDF EXTRACTION

def extract_pdf_text(file_path):
    extracted_pages = []

    with pymupdf.open(file_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            check_cancelled()
            page_text = page.get_text()

            if page_text.strip():
                extracted_pages.append(
                    f"\n[Page {page_number}]\n{page_text}"
                )

    return "\n".join(extracted_pages)


# --------------------------------------------------
# PLAIN TEXT EXTRACTION
# --------------------------------------------------

def extract_txt_text(file_path):
    file_path = Path(file_path)

    return file_path.read_text(
        encoding="utf-8",
        errors="replace"
    )

# -------------------------------------------

def extract_docx_text(file_path):
    document = Document(file_path)
    extracted_text = []

    for paragraph in document.paragraphs:
        check_cancelled()
        if paragraph.text.strip():
            extracted_text.append(paragraph.text)

    for table_number, table in enumerate(document.tables, start=1):
        check_cancelled()
        extracted_text.append(f"\n[Table {table_number}]")

        for row in table.rows:
            check_cancelled()
            values = [cell.text for cell in row.cells]
            extracted_text.append(" | ".join(values))

    return "\n".join(extracted_text)

# ---------------------------------------------
def extract_pptx_text(file_path):
    presentation = Presentation(file_path)
    extracted_text = []

    for slide_number, slide in enumerate(
        presentation.slides, start=1
    ):
        check_cancelled()
        extracted_text.append(f"\n[Slide {slide_number}]")

        for shape in slide.shapes:
            check_cancelled()
            if shape.has_text_frame:
                if shape.text.strip():
                    extracted_text.append(shape.text)

            if shape.has_table:
                for row in shape.table.rows:
                    check_cancelled()
                    values = [cell.text for cell in row.cells]
                    extracted_text.append(" | ".join(values))

    return "\n".join(extracted_text)
# ------------------------------------------------
def extract_xlsx_text(file_path):
    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    extracted_text = []

    try:
        for sheet in workbook.worksheets:
            check_cancelled()
            extracted_text.append(f"\n[Sheet: {sheet.title}]")

            for row_number, row in enumerate(
                sheet.iter_rows(values_only=True),
                start=1
            ):
                check_cancelled()
                if all(value is None for value in row):
                    continue

                values = [
                    str(value) if value is not None else ""
                    for value in row
                ]

                extracted_text.append(
                    f"Row {row_number}: " + " | ".join(values)
                )

    finally:
        workbook.close()

    return "\n".join(extracted_text)

# ------------------------------------------------------------
def extract_ipynb_text(file_path):
    with open(file_path, "r", encoding="utf-8") as file:
        notebook = json.load(file)

    extracted_text = []

    for cell_number, cell in enumerate(
        notebook.get("cells", []),
        start=1
    ):
        check_cancelled()
        cell_type = cell.get("cell_type", "unknown")
        source = cell.get("source", "")

        if isinstance(source, list):
            source = "".join(source)

        if source.strip():
            extracted_text.append(
                f"\n[Cell {cell_number} - {cell_type}]\n{source}"
            )

    return "\n".join(extracted_text)

# ----------------------------------------------

# UNIVERSAL DOCUMENT EXTRACTION

def extract_document_text(file_path, file_type):
    file_type = file_type.lower().lstrip(".")

    if file_type == "pdf":
        return extract_pdf_text(file_path)

    if file_type == "docx":
        return extract_docx_text(file_path)

    if file_type == "pptx":
        return extract_pptx_text(file_path)

    if file_type == "xlsx":
        return extract_xlsx_text(file_path)

    if file_type == "ipynb":
        return extract_ipynb_text(file_path)

    if file_type in TEXT_FILE_TYPES:
        return extract_txt_text(file_path)

    raise ValueError(
        f"Unsupported document type: {file_type}"
    )