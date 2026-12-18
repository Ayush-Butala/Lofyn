from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf as fitz

from backend.full_document import (
    resolve_full_document,
    load_full_document,
)


def make_document(
    document_id,
    path,
    file_type,
    relative_path=None,
):
    return {
        "id": document_id,
        "filename": path.name,
        "file_type": file_type,
        "status": "ready",
        "stored_path": str(path),
        "relative_path": relative_path,
    }


def verify_document(documents, question):

    selection = resolve_full_document(
        question,
        documents
    )

    assert selection["document"] is not None, (
        selection["message"]
    )

    result = load_full_document(
        selection["document"]
    )

    assert result["character_count"] > 0
    assert result["estimated_tokens"] > 0

    print("PASSED:", result["filename"])

    return result


def test_full_document_loading():

    with TemporaryDirectory() as directory:

        root = Path(directory)

        # Create a temporary PDF.
        pdf_path = root / "notes.pdf"

        with fitz.open() as pdf:

            for number in range(1, 22):

                page = pdf.new_page()

                page.insert_text(
                    (72, 72),
                    f"Document content for page {number}."
                )

            pdf.save(str(pdf_path))

        # Create a temporary Python module.
        python_path = root / "document_processor.py"

        python_path.write_text(
            "def process(text):\n"
            "    return text.strip()\n",
            encoding="utf-8"
        )

        # Create a temporary project structure.
        project = root / "Test_Project"
        src = project / "src"

        src.mkdir(parents=True)

        utils_path = src / "utils.py"

        utils_path.write_text(
            "def add(a, b):\n"
            "    return a + b\n",
            encoding="utf-8"
        )

        readme_path = project / "README.md"

        readme_path.write_text(
            "# Test Project\n"
            "A simple Python calculator.",
            encoding="utf-8"
        )

        documents = [
            make_document(
                "pdf-1", pdf_path, "pdf"
            ),
            make_document(
                "python-1", python_path, "py"
            ),
            make_document(
                "utils-1",
                utils_path,
                "py",
                "Test_Project/src/utils.py"
            ),
            make_document(
                "readme-1",
                readme_path,
                "md",
                "Test_Project/README.md"
            ),
        ]

        # Test 1: Complete PDF.
        pdf_result = verify_document(
            documents,
            "Summarize notes.pdf"
        )

        assert "[Page 1]" in pdf_result["text"]
        assert "[Page 21]" in pdf_result["text"]

        print("PASSED: Complete PDF page coverage")

        # Test 2: Complete Python file.
        python_result = verify_document(
            documents,
            "Summarize document_processor.py"
        )

        assert "def process" in python_result["text"]

        # Test 3: Python file inside a folder.
        utils_result = verify_document(
            documents,
            "Summarize src/utils.py"
        )

        assert "return a + b" in utils_result["text"]

        # Test 4: Markdown document.
        readme_result = verify_document(
            documents,
            "Summarize README.md"
        )

        assert "Python calculator" in readme_result["text"]

        # Test 5: Missing original file.
        try:

            load_full_document({
                "id": "missing-test",
                "filename": "missing.pdf",
                "file_type": "pdf",
                "status": "ready",
                "stored_path": str(
                    root / "missing.pdf"
                ),
            })

        except FileNotFoundError:

            print("PASSED: Missing file detected")

        else:

            raise AssertionError(
                "Missing file was not detected."
            )

        # Test 6: Document not ready.
        try:

            load_full_document({
                "id": "failed-test",
                "filename": "failed.pdf",
                "file_type": "pdf",
                "status": "failed",
            })

        except ValueError:

            print("PASSED: Invalid document status detected")

        else:

            raise AssertionError(
                "Invalid document status was not detected."
            )

        # Test 7: Ambiguous document selection.
        duplicate = {
            **documents[2],
            "id": "utils-2",
        }

        selection = resolve_full_document(
            "Summarize src/utils.py",
            documents + [duplicate]
        )

        assert selection["document"] is None
        assert selection["message"]

        print("PASSED: Ambiguous document selection")

    print("\nALL 7 FULL-DOCUMENT LOADING TESTS PASSED")


if __name__ == "__main__":
    test_full_document_loading()