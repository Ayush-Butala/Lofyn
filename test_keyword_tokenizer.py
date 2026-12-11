from backend.keyword_retrieval import tokenize_text


test_cases = [
    (
        "Machine Learning",
        ["machine", "learning"]
    ),
    (
        "extract_pdf_text",
        ["extract_pdf_text", "extract", "pdf", "text"]
    ),
    (
        "getUserName",
        ["getusername", "get", "user", "name"]
    ),
    (
        "DocumentProcessor",
        ["documentprocessor", "document", "processor"]
    ),
    (
        "src/utils.py",
        ["src", "utils", "py"]
    ),
    (
        "Page 15",
        ["page", "15"]
    ),
    (
        "HTTPResponse",
        ["httpresponse", "http", "response"]
    ),
    (
        "",
        []
    ),
    (
        "Python Python",
        ["python", "python"]
    )
]


for text, expected in test_cases:

    result = tokenize_text(text)

    print(f"INPUT: {text}")
    print(f"TOKENS: {result}")

    assert result == expected, (
        f"Expected {expected}, got {result}"
    )

    print("PASSED")
    print("-" * 50)


print("All tokenizer tests passed successfully.")