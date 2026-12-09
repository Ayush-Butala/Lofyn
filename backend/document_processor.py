import pymupdf
from pathlib import Path


def extract_pdf_text(file_path):
    extracted_pages = []

    with pymupdf.open(file_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            page_text = page.get_text()

            if page_text.strip():
                extracted_pages.append(
                    f"\n[Page {page_number}]\n{page_text}"
                )

    return "\n".join(extracted_pages)


def extract_txt_text(file_path):
    file_path = Path(file_path)

    return file_path.read_text(
        encoding="utf-8",
        errors="replace"
    )


def extract_document_text(file_path, file_type):
    file_type = file_type.lower()

    if file_type == "pdf":
        return extract_pdf_text(file_path)

    if file_type == "txt":
        return extract_txt_text(file_path)

    raise ValueError("Unsupported document type.")
