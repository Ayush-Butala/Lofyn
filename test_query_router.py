from backend.query_router import (
    QueryType,
    normalize_query,
    is_structure_query,
    is_general_query,
    is_exact_query,
    is_full_document_query,
    is_multi_document_query,
    is_follow_up_query,
    has_ambiguous_file_reference,
    route_query,
)

def test_normalization():

    cases = [
        ("HELLO", "hello"),
        ("  Hello World  ", "hello world"),
        ("Show   project   structure", "show project structure"),
        ("Project structure?!", "project structure"),
        ("", ""),
    ]

    for message, expected in cases:

        result = normalize_query(message)

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected!r}\n"
            f"Received: {result!r}"
        )

        print(f"PASS: {message!r} -> {result!r}")

    print(f"\nNormalization: {len(cases)}/{len(cases)} passed")


def test_structure_detection():

    cases = [
        ("Show project structure", True),
        ("Show me the project structure", True),
        ("Show me the complete directory structure of this project", True),
        ("Display the full folder tree", True),
        ("Print the project structure", True),
        ("Give me the directory tree", True),
        ("List all files", True),
        ("List all files in my project", True),
        ("Show me all files in this folder", True),
        ("What is the project structure?", True),
        ("PROJECT STRUCTURE!", True),
        ("  Show   folder   structure  ", True),

        ("Explain the project structure", False),
        ("What is a data structure?", False),
        ("Explain how the files work together", False),
        ("Show project structure and explain main.py", False),
        ("What is the capital of Japan?", False),
        ("Explain page 9", False),
        ("Summarize the entire PDF", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_structure_query(message)

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(f"\nStructure detection: {len(cases)}/{len(cases)} passed")

def test_general_detection():

    cases = [
        # Positive cases
        ("Hello", True),
        ("HI!", True),
        ("Hey there", True),
        ("Good morning", True),
        ("Good evening", True),
        ("How are you?", True),
        ("How are you doing?", True),
        ("What's up?", True),
        ("Thank you", True),
        ("Thanks a lot", True),
        ("Goodbye", True),
        ("See you later", True),
        ("Who are you?", True),
        ("What is your name?", True),
        ("What can you do?", True),
        ("Tell me about yourself", True),
        ("2 + 2", True),
        ("Calculate 25 * 4", True),
        ("What is 100 / 5?", True),
        ("Solve 10 + 20 - 5", True),

        # Negative or uncertain cases
        ("Explain page 9", False),
        ("Explain main.py", False),
        ("Show project structure", False),
        ("Summarize the entire PDF", False),
        ("Compare these two documents", False),
        ("What is PageRank?", False),
        ("What is the capital of Japan?", False),
        ("Tell me more", False),
        ("Hello, explain this document", False),
        ("Thanks, now explain page 10", False),
        ("Calculate total revenue from this spreadsheet", False),
        ("What is 2 + 2 in this document?", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_general_query(message)

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nGeneral detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_exact_detection():

    documents = [
        {
            "id": "doc-1",
            "filename": "main.py",
            "relative_path": "Test_Project/main.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-2",
            "filename": "utils.py",
            "relative_path": "Test_Project/src/utils.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-3",
            "filename": "IR UNIT 6.pdf",
            "relative_path": None,
            "file_type": "pdf",
            "status": "ready",
        },
    ]

    cases = [
        # Section references
        ("Explain page 9", True),
        ("Explain pages 9-12", True),
        ("Summarize pages 20 to 25", True),
        ("Explain slide 5", True),
        ("Explain slides 2-4", True),
        ("Explain cell 3", True),
        ("Explain cells 1 through 5", True),
        ("Explain page 999", True),

        # File references
        ("Explain main.py", True),
        ("Explain utils.py", True),
        ("Explain src/utils.py", True),
        ("Explain Test_Project/main.py", True),
        ("Explain IR UNIT 6.pdf", True),
        ("Compare main.py and utils.py", True),
        ("Explain page 9 of IR UNIT 6.pdf", True),

        # Negative cases
        ("Explain PageRank", False),
        ("Hello", False),
        ("Show project structure", False),
        ("What is the capital of Japan?", False),
        ("Explain unknown.py", False),
        ("Explain this document", False),
        ("Tell me more", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_exact_query(
            message,
            documents
        )

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nExact detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_full_document_detection():

    documents = [
        {
            "id": "doc-1",
            "filename": "IR UNIT 6.pdf",
            "relative_path": None,
            "file_type": "pdf",
            "status": "ready",
        },
        {
            "id": "doc-2",
            "filename": "main.py",
            "relative_path": "Test_Project/main.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-3",
            "filename": "README.md",
            "relative_path": "Test_Project/README.md",
            "file_type": "md",
            "status": "ready",
        },
    ]

    cases = [
        # Summary requests
        ("Summarize this PDF", True),
        ("Summarise this document", True),
        ("Summarize the entire PDF", True),
        ("Give me a summary of this report", True),
        ("Give me an overview of this paper", True),
        ("Summarize IR UNIT 6.pdf", True),
        ("Summarize README.md", True),

        # Complete document analysis
        ("Explain the entire document", True),
        ("Explain the whole PDF", True),
        ("Analyze the complete report", True),
        ("Review the entire presentation", True),
        ("Read the full document", True),
        ("Explain the entire main.py", True),

        # Study notes
        ("Make notes from this PDF", True),
        ("Create study notes from this document", True),
        ("Prepare notes from this presentation", True),
        ("Generate notes from IR UNIT 6.pdf", True),

        # Comprehensive extraction
        ("Extract all important topics from this PDF", True),
        ("List all key concepts from this document", True),
        ("Identify all main points from this report", True),
        ("Cover all topics in this PDF", True),

        # Exact section requests
        ("Summarize page 9", False),
        ("Summarize pages 9-12 of IR UNIT 6.pdf", False),
        ("Explain slide 5 of this presentation", False),
        ("Summarize cells 1-5 of this notebook", False),

        # Targeted and general questions
        ("Explain main.py", False),
        ("Explain PageRank", False),
        ("What is the capital of Japan?", False),
        ("Show project structure", False),
        ("Hello", False),
        ("Explain this document", False),
        ("What is a PDF?", False),
        ("Summarize", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_full_document_query(
            message,
            documents
        )

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nFull-document detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_multi_document_detection():

    documents = [
        {
            "id": "doc-1",
            "filename": "main.py",
            "relative_path": "Test_Project/main.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-2",
            "filename": "utils.py",
            "relative_path": "Test_Project/src/utils.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-3",
            "filename": "IR UNIT 6.pdf",
            "relative_path": None,
            "file_type": "pdf",
            "status": "ready",
        },
        {
            "id": "doc-4",
            "filename": "IR UNIT 5.pdf",
            "relative_path": None,
            "file_type": "pdf",
            "status": "ready",
        },
    ]

    cases = [
        # Explicit filenames
        ("Compare main.py and utils.py", True),
        ("Compare main.py and src/utils.py", True),
        ("Compare IR UNIT 6.pdf and IR UNIT 5.pdf", True),
        ("Find similarities between main.py and utils.py", True),
        ("Explain how main.py and utils.py work together", True),
        ("Summarize main.py and utils.py", True),
        ("Combine IR UNIT 6.pdf and IR UNIT 5.pdf", True),

        # Collective references
        ("Compare these two PDFs", True),
        ("Compare both documents", True),
        ("Compare all uploaded files", True),
        ("Find differences between these reports", True),
        ("Find common topics across all documents", True),
        ("Identify common questions across all PDFs", True),
        ("Summarize all uploaded files", True),
        ("Combine notes from all PDFs", True),
        ("Analyze multiple spreadsheets", True),
        ("Review these three documents", True),
        ("Extract common concepts from both papers", True),
        ("Compare uploaded PDFs", True),

        # Negative cases
        ("Explain main.py", False),
        ("Summarize this PDF", False),
        ("Explain page 9", False),
        ("Compare Python and Java", False),
        ("Compare precision and recall", False),
        ("What is the capital of Japan?", False),
        ("Show project structure", False),
        ("List all files", False),
        ("Explain the entire document", False),
        ("Compare page 9 and page 10", False),
        ("Explain main.py and Test_Project/main.py", False),
        ("Hello", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_multi_document_query(
            message,
            documents
        )

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nMulti-document detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_follow_up_detection():

    cases = [
        # Positive cases
        ("Continue", True),
        ("Go on", True),
        ("Keep going", True),
        ("Tell me more", True),
        ("Tell me more about it", True),
        ("Explain it", True),
        ("Explain it in more detail", True),
        ("Explain that again", True),
        ("Give me an example", True),
        ("Show me some examples", True),
        ("Give more examples", True),
        ("Make it shorter", True),
        ("Make it simpler", True),
        ("Make it more detailed", True),
        ("Summarize it", True),
        ("Rewrite that", True),
        ("Compare them", True),
        ("Compare both", True),
        ("What are their similarities?", True),
        ("What are their differences?", True),
        ("Explain again", True),
        ("Why?", True),
        ("How does that work?", True),

        # Negative cases
        ("Explain PageRank", False),
        ("Explain main.py", False),
        ("Explain page 9", False),
        ("Summarize this PDF", False),
        ("Compare these two PDFs", False),
        ("Give me an example of recursion", False),
        ("What is the capital of Japan?", False),
        ("Show project structure", False),
        ("Hello", False),
        ("", False),
    ]

    for message, expected in cases:

        result = is_follow_up_query(message)

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nFollow-up detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_ambiguous_file_detection():

    documents = [
        {
            "id": "doc-1",
            "filename": "utils.py",
            "relative_path": "Test_Project/backend/utils.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-2",
            "filename": "utils.py",
            "relative_path": "Test_Project/frontend/utils.py",
            "file_type": "py",
            "status": "ready",
        },
        {
            "id": "doc-3",
            "filename": "main.py",
            "relative_path": "Test_Project/main.py",
            "file_type": "py",
            "status": "ready",
        },
    ]

    cases = [
        ("Explain utils.py", True),
        ("Summarize utils.py", True),
        ("Compare main.py and utils.py", True),

        ("Explain backend/utils.py", False),
        ("Explain frontend/utils.py", False),
        ("Explain Test_Project/backend/utils.py", False),
        ("Explain main.py", False),
        (
            "Compare backend/utils.py and frontend/utils.py",
            False
        ),
        ("Explain unknown.py", False),
        ("Explain PageRank", False),
        ("Hello", False),
        ("", False),
    ]

    for message, expected in cases:

        result = has_ambiguous_file_reference(
            message,
            documents
        )

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Expected: {expected}\n"
            f"Received: {result}"
        )

        print(f"PASS: {message!r} -> {result}")

    print(
        f"\nAmbiguous file detection: "
        f"{len(cases)}/{len(cases)} passed"
    )

def test_query_routing():

    # Mock document records
    pdf = {
        "id": "doc-1",
        "filename": "IR UNIT 6.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "status": "ready",
    }

    main_file = {
        "id": "doc-2",
        "filename": "main.py",
        "relative_path": "Test_Project/main.py",
        "file_type": "py",
        "status": "ready",
    }

    backend_utils = {
        "id": "doc-3",
        "filename": "utils.py",
        "relative_path": "Test_Project/backend/utils.py",
        "file_type": "py",
        "status": "ready",
    }

    frontend_utils = {
        "id": "doc-4",
        "filename": "utils.py",
        "relative_path": "Test_Project/frontend/utils.py",
        "file_type": "py",
        "status": "ready",
    }

    failed_document = {
        "id": "doc-5",
        "filename": "failed.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "status": "failed",
    }

    indexing_document = {
        "id": "doc-6",
        "filename": "pending.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "status": "indexing",
    }

    no_documents = []
    single_document = [pdf]

    multiple_documents = [
        pdf,
        main_file,
        backend_utils,
    ]

    ambiguous_documents = [
        main_file,
        backend_utils,
        frontend_utils,
    ]

    unavailable_documents = [
        failed_document,
        indexing_document,
    ]

    # Short aliases for readable test cases
    G = QueryType.GENERAL_CHAT
    P = QueryType.PROJECT_STRUCTURE
    E = QueryType.EXACT_RETRIEVAL
    H = QueryType.HYBRID_RETRIEVAL
    F = QueryType.FULL_DOCUMENT
    M = QueryType.MULTI_DOCUMENT
    C = QueryType.CLARIFICATION

    # Format:
    # (message, documents, optional arguments, expected route)

    cases = [

        # 1. General conversation
        ("Hello", no_documents, {}, G),
        ("Hello", multiple_documents, {}, G),
        ("How are you?", multiple_documents, {}, G),
        ("Thank you", single_document, {}, G),
        ("Calculate 25 * 4", multiple_documents, {}, G),
        ("Who are you?", multiple_documents, {}, G),
        ("Explain Python", no_documents, {}, G),
        ("What is the capital of Japan?", no_documents, {}, G),

        # 2. Project structure
        ("Show project structure", multiple_documents,
         {"has_folder": True}, P),

        ("List all files", multiple_documents,
         {"has_folder": True}, P),

        ("Show project structure", no_documents, {}, C),

        ("Show project structure", single_document, {}, C),

        ("Show me the directory tree", multiple_documents,
         {"has_folder": True}, P),

        # 3. Exact retrieval
        ("Explain page 9", single_document, {}, E),
        ("Explain pages 9-12", single_document, {}, E),
        ("Explain main.py", multiple_documents, {}, E),
        ("Explain backend/utils.py", multiple_documents, {}, E),
        ("Explain page 999", single_document, {}, E),
        ("Explain page 9", no_documents, {}, C),

        # 4. Full-document processing
        ("Summarize this PDF", single_document, {}, F),
        ("Summarize IR UNIT 6.pdf", multiple_documents, {}, F),
        ("Explain the entire main.py", multiple_documents, {}, F),
        ("Make notes from this PDF", single_document, {}, F),
        ("Extract all important topics from this PDF",
         single_document, {}, F),

        ("Summarize this PDF", no_documents, {}, C),
        ("Summarize this document", multiple_documents, {}, C),

        # 5. Multi-document processing
        ("Compare main.py and utils.py",
         multiple_documents, {}, M),

        ("Compare all uploaded files",
         multiple_documents, {}, M),

        ("Find common topics across all documents",
         multiple_documents, {}, M),

        ("Summarize all uploaded files",
         multiple_documents, {}, M),

        ("Compare these two PDFs", single_document, {}, C),
        ("Compare all documents", no_documents, {}, C),

        # 6. Ambiguous filenames
        ("Explain utils.py", ambiguous_documents, {}, C),
        ("Summarize utils.py", ambiguous_documents, {}, C),

        ("Compare main.py and utils.py",
         ambiguous_documents, {}, C),

        ("Explain backend/utils.py",
         ambiguous_documents, {}, E),

        ("Compare backend/utils.py and frontend/utils.py",
         ambiguous_documents, {}, M),

        # 7. Routing priorities
        ("Summarize pages 9-12 of IR UNIT 6.pdf",
         multiple_documents, {}, E),

        ("Summarize main.py and utils.py",
         multiple_documents, {}, M),

        ("Summarize main.py",
         multiple_documents, {}, F),

        ("Hello, explain page 9",
         single_document, {}, E),

        ("Explain main.py and Test_Project/main.py",
         multiple_documents, {}, E),

        # 8. Contextual follow-ups
        ("Continue", no_documents, {}, C),

        ("Tell me more", single_document, {}, C),

        ("Give me an example", multiple_documents,
         {"has_history": True, "previous_route": G}, G),

        ("Explain it in more detail", single_document,
         {"has_history": True, "previous_route": E}, H),

        ("Continue", multiple_documents,
         {"has_history": True, "previous_route": H}, H),

        ("Make it shorter", single_document,
         {"has_history": True, "previous_route": F}, H),

        ("Compare them", multiple_documents,
         {"has_history": True, "previous_route": M}, H),

        ("Continue", no_documents,
         {"has_history": True, "previous_route": E}, C),

        ("Tell me more", multiple_documents,
         {"has_history": True}, C),

        ("Tell me more", no_documents,
         {"has_history": True}, G),

        ("Continue", multiple_documents,
         {"has_history": True, "previous_route": C}, C),

        ("Explain it", multiple_documents,
         {"has_history": True, "previous_route": P}, C),

        # 9. Default hybrid retrieval
        ("Explain PageRank", single_document, {}, H),

        ("Explain how the files work together",
         multiple_documents, {}, M),

        ("What is the capital of Japan?",
         multiple_documents, {}, H),

        # 10. Document availability
        ("Summarize this PDF",
         unavailable_documents, {}, C),

        ("Explain PageRank",
         unavailable_documents, {}, G),

        ("Summarize this PDF",
         [pdf, failed_document, indexing_document], {}, F),

        ("Compare all documents",
         [pdf, failed_document], {}, C),

        ("Hello", unavailable_documents, {}, G),

        # 11. Invalid input
        ("", no_documents, {}, C),
        ("   ", multiple_documents, {}, C),
        ("?!", multiple_documents, {}, C),
    ]

    for message, documents, options, expected in cases:

        result = route_query(
            message,
            documents,
            **options
        )

        assert result == expected, (
            f"Input: {message!r}\n"
            f"Options: {options}\n"
            f"Expected: {expected.value}\n"
            f"Received: {result.value}"
        )

        print(
            f"PASS: {message!r} -> {result.value}"
        )

    print(
        f"\nQuery routing: "
        f"{len(cases)}/{len(cases)} passed"
    )

if __name__ == "__main__":

    print("========== NORMALIZATION ==========\n")
    test_normalization()

    print("\n========== STRUCTURE DETECTION ==========\n")
    test_structure_detection()

    print("\n========== GENERAL DETECTION ==========\n")
    test_general_detection()

    print("\n========== EXACT DETECTION ==========\n")
    test_exact_detection()

    print("\n========== FULL-DOCUMENT DETECTION ==========\n")
    test_full_document_detection()

    print("\n========== MULTI-DOCUMENT DETECTION ==========\n")
    test_multi_document_detection()

    print("\n========== FOLLOW-UP DETECTION ==========\n")
    test_follow_up_detection()

    print("\n========== AMBIGUOUS FILE DETECTION ==========\n")
    test_ambiguous_file_detection()

    print("\n========== QUERY ROUTING ==========\n")
    test_query_routing()

    print("\nALL QUERY ROUTER TESTS PASSED")