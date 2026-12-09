from backend.chunker import split_text_into_chunks

test_cases = {
    "Empty text": "",
    "Short text": "Hello, this is AyushAI.",
    "Exact limit": "A" * 1000,
    "Long unbroken text": "A" * 5000,
    "Long sentences": "This is a test sentence. " * 500,
    "Multiple paragraphs": "This is a paragraph.\n\n" * 500,
    "Source code": "def hello():\n    print('Hello')\n\n" * 100
}

for name, text in test_cases.items():

    chunks = split_text_into_chunks(text)

    assert all(chunk.strip() for chunk in chunks)

    assert all(len(chunk) <= 1000 for chunk in chunks)

    print(f"\nTest: {name}")
    print(f"Characters: {len(text)}")
    print(f"Chunks: {len(chunks)}")
    print(
        f"Largest chunk: "
        f"{max(map(len, chunks), default=0)}"
    )
    print("PASSED")

print("\nAll chunking tests passed.")

from backend.chunker import chunk_document

sample_pdf = (
    "[Page 1]\n"
    + "This is content from page one. " * 100
    + "\n[Page 2]\n"
    + "This is content from page two. " * 100
)

chunks = chunk_document(sample_pdf, "pdf")

for index, chunk in enumerate(chunks, start=1):
    print(f"\nCHUNK {index}")
    print(f"Length: {len(chunk)}")
    print(f"Header: {chunk.splitlines()[0]}")
    print(f"Preview: {chunk[:100]}")

    assert len(chunk) <= 1000

    assert chunk.startswith(
        ("[Page 1]", "[Page 2]")
    )

    assert not (
        "[Page 1]" in chunk
        and "[Page 2]" in chunk
    )

print("\nStructured chunking tests passed.")

sample_python = """
import os
import pandas as pd

MODEL_NAME = "AyushAI"

def load_data():
    data = pd.read_csv("data.csv")
    return data

def train_model(data):
    print("Training model")
    return data

class Assistant:
    def __init__(self):
        self.name = MODEL_NAME

    def respond(self, message):
        return message

async def process_request():
    return "Success"

if __name__ == "__main__":
    print(MODEL_NAME)
"""

python_chunks = chunk_document(
    sample_python,
    "py"
)

for index, chunk in enumerate(
    python_chunks,
    start=1
):
    print(f"\nPYTHON CHUNK {index}")
    print(f"Length: {len(chunk)}")
    print(chunk)

    assert chunk.strip()
    assert len(chunk) <= 1000

for expected_header in (
    "[Function: load_data",
    "[Function: train_model",
    "[Class: Assistant",
    "[Async function: process_request"
):
    assert any(
        chunk.startswith(expected_header)
        for chunk in python_chunks
    )

assert any(
    "import pandas as pd" in chunk
    for chunk in python_chunks
)

assert any(
    'if __name__ == "__main__":' in chunk
    for chunk in python_chunks
)

print("\nPython chunking tests passed.")

sample_cpp = "\n".join(
    f"int variable_{i} = {i};"
    for i in range(100)
)

cpp_chunks = chunk_document(sample_cpp, "cpp")

original_lines = set(sample_cpp.splitlines())
retrieved_lines = set()

for index, chunk in enumerate(cpp_chunks, start=1):

    print(f"\nCPP CHUNK {index}")
    print(f"Length: {len(chunk)}")
    print(f"Preview: {chunk[:100]}")

    assert 0 < len(chunk) <= 1000

    for line in chunk.splitlines():
        assert line in original_lines
        retrieved_lines.add(line)

assert retrieved_lines == original_lines

print("\nC++ line-aware chunking passed.")


sample_xlsx = (
    "[Sheet: Sales]\n"
    + "\n".join(
        f"Row {i}: Product {i} | 100 | 500"
        for i in range(1, 101)
    )
)

xlsx_chunks = chunk_document(sample_xlsx, "xlsx")

original_rows = set(sample_xlsx.splitlines()[1:])
retrieved_rows = set()

for index, chunk in enumerate(xlsx_chunks, start=1):

    print(f"\nXLSX CHUNK {index}")
    print(f"Length: {len(chunk)}")
    print(f"Preview: {chunk[:100]}")

    assert 0 < len(chunk) <= 1000
    assert chunk.startswith("[Sheet: Sales]\n")

    for row in chunk.splitlines()[1:]:
        assert row in original_rows
        retrieved_rows.add(row)

assert retrieved_rows == original_rows

print("\nExcel row-aware chunking passed.")
print("\nAll new chunking tests passed.")