from backend.multi_document import (
    detect_multi_document_types,
    detect_requested_document_count,
    detect_collective_document_scope,
    detect_folder_scope,
    detect_unmatched_file_references,
    resolve_multi_documents,
)


passed = 0


def check(condition, description):

    global passed

    assert condition, f"FAILED: {description}"

    passed += 1

    print(f"PASSED: {description}")


documents = [
    {
        "id": "doc-1",
        "filename": "main.py",
        "relative_path": "Project/main.py",
        "file_type": "py",
        "folder_id": "folder-1",
        "status": "ready",
    },
    {
        "id": "doc-2",
        "filename": "utils.py",
        "relative_path": "Project/src/utils.py",
        "file_type": "py",
        "folder_id": "folder-1",
        "status": "ready",
    },
    {
        "id": "doc-3",
        "filename": "README.md",
        "relative_path": "Project/README.md",
        "file_type": "md",
        "folder_id": "folder-1",
        "status": "ready",
    },
    {
        "id": "doc-4",
        "filename": "notes.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "folder_id": None,
        "status": "ready",
    },
    {
        "id": "doc-5",
        "filename": "exam.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "folder_id": None,
        "status": "ready",
    },
    {
        "id": "doc-6",
        "filename": "failed.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "folder_id": None,
        "status": "failed",
    },
    {
        "id": "doc-7",
        "filename": "uploading.pdf",
        "relative_path": None,
        "file_type": "pdf",
        "folder_id": None,
        "status": "uploading",
    },
]


def selected_ids(result):

    return {
        document["id"]
        for document in result["documents"]
    }


# ---------------------------------------------------------
# 1. DOCUMENT TYPE DETECTION
# ---------------------------------------------------------

check(
    detect_multi_document_types("Compare PDFs")
    == {"pdf"},
    "Plural PDF detection"
)

check(
    detect_multi_document_types("Analyze the PDF")
    == {"pdf"},
    "Singular PDF detection"
)

check(
    detect_multi_document_types("Compare Python files")
    == {"py"},
    "Plural Python file detection"
)

check(
    detect_multi_document_types(
        "Compare PDFs and presentations"
    ) == {"pdf", "pptx"},
    "Multiple document type detection"
)

check(
    detect_multi_document_types("Compare spreadsheets")
    == {"xlsx", "csv", "tsv"},
    "Spreadsheet type detection"
)

check(
    detect_multi_document_types("Compare these documents")
    == set(),
    "Generic documents do not impose a file type"
)


# ---------------------------------------------------------
# 2. DOCUMENT COUNT DETECTION
# ---------------------------------------------------------

check(
    detect_requested_document_count("Compare both files")
    == 2,
    "Both means two documents"
)

check(
    detect_requested_document_count("Compare three PDFs")
    == 3,
    "Written document count detected"
)

check(
    detect_requested_document_count("Compare 4 documents")
    == 4,
    "Numeric document count detected"
)

check(
    detect_requested_document_count(
        "Compare two uploaded PDF files"
    ) == 2,
    "Count with descriptive words detected"
)

check(
    detect_requested_document_count("Summarize all PDFs")
    is None,
    "Unspecified count remains unrestricted"
)


# ---------------------------------------------------------
# 3. COLLECTIVE AND FOLDER SCOPE
# ---------------------------------------------------------

check(
    detect_collective_document_scope("Summarize all PDFs"),
    "Collective PDF scope detected"
)

check(
    detect_collective_document_scope(
        "Compare these uploaded documents"
    ),
    "Collective uploaded document scope detected"
)

check(
    not detect_collective_document_scope(
        "Explain main.py"
    ),
    "Single file is not collective scope"
)

check(
    detect_folder_scope("Analyze this folder"),
    "Folder scope detected"
)

check(
    detect_folder_scope("Explain the entire project"),
    "Project scope detected"
)

check(
    not detect_folder_scope("Compare two PDFs"),
    "Document comparison is not folder scope"
)


# ---------------------------------------------------------
# 4. EXPLICIT FILE SELECTION
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Compare main.py and utils.py",
    documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Two explicitly named files selected"
)

check(
    result["selection_mode"] == "explicit_files",
    "Explicit selection mode recorded"
)

check(
    result["selected_count"] == 2,
    "Selected document count recorded"
)

check(
    result["message"] is None,
    "Successful selection needs no clarification"
)

result = resolve_multi_documents(
    "Compare main.py, utils.py and README.md",
    documents
)

check(
    selected_ids(result)
    == {"doc-1", "doc-2", "doc-3"},
    "Three explicitly named files selected"
)

result = resolve_multi_documents(
    "Compare Project/main.py and Project/src/utils.py",
    documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Full relative paths resolved"
)

result = resolve_multi_documents(
    "Compare main.py and src/utils.py",
    documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Partial relative paths resolved"
)

result = resolve_multi_documents(
    r"Compare Project\main.py and Project\src\utils.py",
    documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Windows relative paths resolved"
)


# ---------------------------------------------------------
# 5. FILE TYPE SELECTION
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Summarize all PDFs",
    documents
)

check(
    selected_ids(result) == {"doc-4", "doc-5"},
    "All ready PDFs selected"
)

check(
    result["selection_mode"] == "file_type",
    "File type selection mode recorded"
)

check(
    result["requested_types"] == ["pdf"],
    "Requested file types recorded"
)

check(
    "doc-6" not in selected_ids(result),
    "Failed document excluded"
)

check(
    "doc-7" not in selected_ids(result),
    "Uploading document excluded"
)

result = resolve_multi_documents(
    "Analyze all Python files",
    documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Python files selected by type"
)

result = resolve_multi_documents(
    "Compare all presentations",
    documents
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Unavailable document type handled"
)


# ---------------------------------------------------------
# 6. COLLECTIVE SELECTION
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Summarize all documents",
    documents
)

check(
    selected_ids(result) == {
        "doc-1", "doc-2", "doc-3", "doc-4", "doc-5"
    },
    "All ready documents selected"
)

check(
    result["selection_mode"] == "collective",
    "Collective selection mode recorded"
)

result = resolve_multi_documents(
    "Compare these uploaded files",
    documents
)

check(
    result["selected_count"] == 5,
    "Uploaded file collection resolved"
)


# ---------------------------------------------------------
# 7. FOLDER SCOPE
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Analyze this folder",
    documents,
    folder_id="folder-1"
)

check(
    selected_ids(result)
    == {"doc-1", "doc-2", "doc-3"},
    "Selected folder documents resolved"
)

check(
    result["selection_mode"] == "folder",
    "Folder selection mode recorded"
)

result = resolve_multi_documents(
    "Analyze this project",
    documents
)

check(
    selected_ids(result)
    == {"doc-1", "doc-2", "doc-3"},
    "Unique available folder resolved"
)

result = resolve_multi_documents(
    "Summarize all files",
    documents,
    folder_id="folder-1"
)

check(
    result["selected_count"] == 3,
    "Collective selection respects folder scope"
)

result = resolve_multi_documents(
    "Compare main.py and notes.pdf",
    documents,
    folder_id="folder-1"
)

check(
    result["documents"] == []
    and "notes.pdf" in result["message"],
    "Out-of-scope explicit file rejected"
)


# ---------------------------------------------------------
# 8. REQUESTED DOCUMENT COUNTS
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Compare both PDFs",
    documents
)

check(
    result["selected_count"] == 2,
    "Both matching PDFs selected"
)

check(
    result["requested_count"] == 2,
    "Requested count preserved"
)

result = resolve_multi_documents(
    "Compare three PDFs",
    documents
)

check(
    result["documents"] == []
    and "3 documents" in result["message"],
    "Insufficient matching document count handled"
)

result = resolve_multi_documents(
    "Compare two files",
    documents
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Excess matching documents require clarification"
)

result = resolve_multi_documents(
    "Compare 3 files",
    documents,
    folder_id="folder-1"
)

check(
    result["selected_count"] == 3,
    "Exact numeric count within folder resolved"
)

result = resolve_multi_documents(
    "Compare 1 document and 1 file",
    documents
)

# Singular nouns are not part of the count detector.
# The request must not silently select arbitrary files.
check(
    result["documents"] == [],
    "Unclear singular count does not select arbitrary files"
)


# ---------------------------------------------------------
# 9. UNKNOWN FILE REFERENCES
# ---------------------------------------------------------

check(
    detect_unmatched_file_references(
        "Compare unknown.py and missing.pdf",
        []
    ) == ["unknown.py", "missing.pdf"],
    "Unknown filenames detected"
)

result = resolve_multi_documents(
    "Compare main.py and unknown.py",
    documents
)

check(
    result["documents"] == []
    and "unknown.py" in result["message"],
    "Missing explicit file rejected"
)

result = resolve_multi_documents(
    "Compare notes.pdf and failed.pdf",
    documents
)

check(
    result["documents"] == []
    and "failed.pdf" in result["message"],
    "Unavailable explicit document rejected"
)

result = resolve_multi_documents(
    "Compare main.py and main.py",
    documents
)

check(
    result["documents"] == [],
    "Repeated filename does not count as two documents"
)


# ---------------------------------------------------------
# 10. AMBIGUOUS FILE REFERENCES
# ---------------------------------------------------------

ambiguous_documents = documents + [
    {
        "id": "doc-8",
        "filename": "utils.py",
        "relative_path": "OtherProject/utils.py",
        "file_type": "py",
        "folder_id": "folder-2",
        "status": "ready",
    }
]

result = resolve_multi_documents(
    "Compare main.py and utils.py",
    ambiguous_documents
)

check(
    result["documents"] == []
    and "Multiple documents match" in result["message"],
    "Ambiguous filename rejected"
)

result = resolve_multi_documents(
    "Compare main.py and Project/src/utils.py",
    ambiguous_documents
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Exact path resolves filename ambiguity"
)

result = resolve_multi_documents(
    "Compare main.py and utils.py",
    ambiguous_documents,
    folder_id="folder-1"
)

check(
    selected_ids(result) == {"doc-1", "doc-2"},
    "Folder scope resolves filename ambiguity"
)

result = resolve_multi_documents(
    "Analyze this folder",
    ambiguous_documents
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Multiple folders require clarification"
)


# ---------------------------------------------------------
# 11. FALLBACK AND EDGE CASES
# ---------------------------------------------------------

result = resolve_multi_documents(
    "Compare them",
    documents[:2]
)

check(
    result["selected_count"] == 2,
    "Available pair fallback"
)

check(
    result["selection_mode"] == "available_pair",
    "Available pair selection mode recorded"
)

result = resolve_multi_documents(
    "Compare them",
    documents
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Unclear selection with multiple candidates rejected"
)

result = resolve_multi_documents(
    "Compare all documents",
    []
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Empty document collection handled"
)

result = resolve_multi_documents(
    "Compare all documents",
    documents[:1]
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Single available document rejected"
)

result = resolve_multi_documents(
    "",
    documents
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Empty question rejected"
)

result = resolve_multi_documents(
    "Compare all files",
    documents,
    folder_id="missing-folder"
)

check(
    result["documents"] == []
    and result["message"] is not None,
    "Unavailable folder scope handled"
)

result = resolve_multi_documents(
    "Compare all files",
    documents[:2] + documents[:2]
)

check(
    result["selected_count"] == 2,
    "Duplicate document records removed"
)


print("\n" + "=" * 60)

print(
    "ALL MULTI-DOCUMENT SELECTION TESTS PASSED:",
    f"{passed}/62"
)

print("=" * 60)