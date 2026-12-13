import re
from enum import Enum

from backend.reference_detector import (
    detect_section_references,
    detect_file_references,
)

class QueryType(str, Enum):
    """Supported query processing routes."""

    GENERAL_CHAT = "general_chat"
    PROJECT_STRUCTURE = "project_structure"
    EXACT_RETRIEVAL = "exact_retrieval"
    HYBRID_RETRIEVAL = "hybrid_retrieval"
    FULL_DOCUMENT = "full_document"
    MULTI_DOCUMENT = "multi_document"
    CLARIFICATION = "clarification"

def normalize_query(message: str) -> str:
    """Normalize a query for rule-based intent detection."""

    normalized = message.lower().strip()

    normalized = re.sub(r"\s+", " ", normalized)

    normalized = normalized.rstrip("?.!")

    return normalized

def is_structure_query(message: str) -> bool:
    """Detect requests to display a project or directory tree."""

    normalized = normalize_query(message)

    structure_patterns = [
        r"(?:show|display|list|print|give)"
        r"(?: me)?"
        r"(?: the)?"
        r"(?: complete| full| entire)?"
        r" (?:project|folder|directory|file)"
        r" (?:structure|tree)"
        r"(?: of (?:this|the|my) (?:project|folder|directory))?",

        r"what is the (?:project|folder|directory|file)"
        r" (?:structure|tree)",

        r"(?:project|folder|directory|file)"
        r" (?:structure|tree)",

        r"list all files"
        r"(?: in (?:this|the|my) (?:project|folder|directory))?",

        r"show me all files"
        r"(?: in (?:this|the|my) (?:project|folder|directory))?"
    ]

    return any(
        re.fullmatch(pattern, normalized)
        for pattern in structure_patterns
    )

def is_general_query(message: str) -> bool:
    """Detect clearly general conversational queries."""

    normalized = normalize_query(message)

    general_patterns = [
        # Greetings
        r"(?:hi|hello|hey|hey there|hello there|hi there)",

        # Time-based greetings
        r"good (?:morning|afternoon|evening|night)",

        # Casual conversation
        r"how are you(?: doing)?",
        r"how is it going",
        r"what's up",

        # Gratitude
        r"(?:thanks|thank you|thanks a lot|thank you very much)",

        # Farewells
        r"(?:bye|goodbye|see you|see you later|take care)",

        # Assistant identity
        r"who are you",
        r"what is your name",
        r"what can you do",
        r"tell me about yourself",

        # Basic arithmetic
        r"(?:what is |calculate |solve )?"
        r"\d+(?:\.\d+)?"
        r"(?:\s*[+\-*/%]\s*\d+(?:\.\d+)?)+",
    ]

    return any(
        re.fullmatch(pattern, normalized)
        for pattern in general_patterns
    )

def is_exact_query(
    message: str,
    documents: list[dict]
) -> bool:
    """Detect explicit references to files or document sections."""

    section_references = detect_section_references(message)

    if section_references:
        return True

    file_references = detect_file_references(
        message,
        documents
    )

    return bool(file_references)

def is_full_document_query(
    message: str,
    documents: list[dict]
) -> bool:
    """Detect requests requiring complete document processing."""

    normalized = normalize_query(message)

    # Explicit section requests should use exact retrieval.
    if detect_section_references(message):
        return False

    # Detect operations that commonly require complete documents.
    summary_operation = re.search(
        r"\b(?:summarize|summarise|summary|overview)\b",
        normalized
    )

    analysis_operation = re.search(
        r"\b(?:explain|analyze|analyse|review|read|study)\b",
        normalized
    )

    complete_scope = re.search(
        r"\b(?:entire|whole|complete|full|all)\b",
        normalized
    )

    document_reference = re.search(
        r"\b(?:document|pdf|file|report|paper|notes|"
        r"presentation|notebook|spreadsheet|slides)\b",
        normalized
    )

    named_file = bool(
        detect_file_references(message, documents)
    )

    notes_operation = re.search(
        r"\b(?:make|create|prepare|generate|write)"
        r"\s+(?:study\s+)?notes\b",
        normalized
    )

    extraction_operation = re.search(
        r"\b(?:extract|list|identify|cover)"
        r"\s+all\s+(?:the\s+)?"
        r"(?:important\s+|key\s+|main\s+)?"
        r"(?:topics|concepts|points|headings)\b",
        normalized
    )

    has_document_reference = bool(
        document_reference or named_file
    )

    if not has_document_reference:
        return False

    if summary_operation:
        return True

    if analysis_operation and complete_scope:
        return True

    if notes_operation:
        return True

    if extraction_operation:
        return True

    return False

def is_multi_document_query(
    message: str,
    documents: list[dict]
) -> bool:
    """Detect requests involving multiple documents."""

    # Structure-only requests do not require document analysis.
    if is_structure_query(message):
        return False

    normalized = normalize_query(message)

    file_references = detect_file_references(
        message,
        documents
    )

    referenced_documents = {
        reference["document_id"]
        for reference in file_references
    }

    # Explicit references to multiple documents.
    multiple_scope = re.search(
        r"\b(?:all|both|multiple|several|these|those|"
        r"two|three|four|five|six|seven|eight|nine|ten|"
        r"uploaded|\d+)\b"
        r"(?:\s+[\w-]+){0,3}\s+"
        r"(?:documents|files|pdfs|reports|papers|"
        r"presentations|notebooks|spreadsheets|"
        r"pyqs|question papers|slides|csvs)\b",
        normalized
    )

    # Requests spanning a collection of documents.
    cross_document_scope = re.search(
        r"\b(?:across|between|among|from|throughout)"
        r"\s+(?:(?:all|both|the|these|those|uploaded)\s+)*"
        r"(?:documents|files|pdfs|reports|papers|"
        r"presentations|notebooks|spreadsheets|"
        r"pyqs|question papers)\b",
        normalized
    )

    # Comparison and common-information operations.
    comparison_operation = re.search(
        r"\b(?:compare|comparison|contrast|differences|"
        r"similarities|common|overlap|versus|vs|"
        r"repeated|recurring|shared|frequent)\b",
        normalized
    )

    # Combined analysis and information extraction.
    synthesis_operation = re.search(
        r"\b(?:combine|combined|merge|consolidate|"
        r"consolidated|synthesize|synthesise|"
        r"summarize|summarise|summary|analyze|analyse|"
        r"review|explain|extract|identify|find|"
        r"describe|create|prepare|generate|study|"
        r"list|overview)\b",
        normalized
    )

    # Cross-file relationships and project architecture.
    relationship_operation = re.search(
        r"\b(?:relationships?|dependencies|"
        r"interactions?|architecture|"
        r"work together|connect together|"
        r"interact with each other|"
        r"depend on each other|"
        r"related to each other|"
        r"data flow|function calls|"
        r"communicate with each other)\b",
        normalized
    )

    # References to a project or folder.
    folder_scope = re.search(
        r"\b(?:this|the|my|entire|whole|complete|"
        r"uploaded|selected)\s+"
        r"(?:project|folder|directory|codebase)\b",
        normalized
    )

    plural_file_scope = re.search(
        r"\b(?:files|documents|modules|components|"
        r"scripts|source files)\b",
        normalized
    )

    has_operation = bool(
        comparison_operation
        or synthesis_operation
        or relationship_operation
    )

    # Explicitly named multiple files.
    if len(referenced_documents) >= 2:
        return has_operation

    # Preserve exact retrieval for single-document
    # page, slide and notebook cell requests.
    if detect_section_references(message):
        return False

    # Explicit collective or cross-document scope.
    if multiple_scope or cross_document_scope:
        return has_operation

    # Relationships across project files.
    if relationship_operation and (
        folder_scope or plural_file_scope
    ):
        return True

    # Comprehensive project or folder analysis.
    if folder_scope and synthesis_operation:

        if re.search(
            r"\b(?:entire|whole|complete|full|"
            r"all|summarize|summarise|summary|"
            r"overview|analyze|analyse|review)\b",
            normalized
        ):
            return True

    return False

def is_follow_up_query(message: str) -> bool:
    """Detect queries that may depend on previous conversation context."""

    normalized = normalize_query(message)

    follow_up_patterns = [
        # Continuation requests
        r"(?:continue|go on|keep going|carry on)",
        r"tell me more(?: about (?:it|that|this))?",
        r"what else",

        # Requests for further explanation
        r"(?:explain|describe|elaborate on)"
        r" (?:it|this|that)"
        r"(?: (?:again|further|in more detail|in detail))?",

        # Requests for examples
        r"(?:give|show)(?: me)?"
        r" (?:an example|some examples|more examples)",

        # Response modification
        r"make (?:it|this|that)"
        r" (?:shorter|longer|simpler|better|more detailed)",

        r"(?:simplify|rewrite|summarize|summarise)"
        r" (?:it|this|that)",

        # Implicit comparison
        r"compare (?:them|both|these|those)",

        r"what are (?:their|the)"
        r" (?:similarities|differences)",

        # References to previous explanations
        r"explain (?:again|further|more)",
        r"why(?: is that)?",
        r"how(?: does that work)?",
    ]

    return any(
        re.fullmatch(pattern, normalized)
        for pattern in follow_up_patterns
    )

def has_ambiguous_file_reference(
    message: str,
    documents: list[dict]
) -> bool:
    """Detect filename references matching multiple documents."""

    file_references = detect_file_references(
        message,
        documents
    )

    grouped_references = {}

    for reference in file_references:

        reference_text = reference["reference"]
        document_id = reference["document_id"]

        grouped_references.setdefault(
            reference_text,
            set()
        ).add(document_id)

    return any(
        len(document_ids) > 1
        for document_ids in grouped_references.values()
    )

def route_query(
    message: str,
    documents: list[dict],
    has_folder: bool = False,
    has_history: bool = False,
    previous_route: QueryType | None = None,
) -> QueryType:
    """Determine the appropriate processing route for a query."""

    normalized = normalize_query(message)

    ready_documents = [
        document
        for document in documents
        if document.get("status") == "ready"
    ]

    has_documents = bool(ready_documents)

    # 1. Empty or invalid query
    if not normalized:
        return QueryType.CLARIFICATION

    # 2. Direct project structure requests
    if is_structure_query(message):

        if has_folder:
            return QueryType.PROJECT_STRUCTURE

        return QueryType.CLARIFICATION

    # 3. Ambiguous filename references
    if has_ambiguous_file_reference(
        message,
        ready_documents
    ):
        return QueryType.CLARIFICATION

    # 4. Multi-document requests
    if is_multi_document_query(
        message,
        ready_documents
    ):

        if len(ready_documents) >= 2:
            return QueryType.MULTI_DOCUMENT

        return QueryType.CLARIFICATION

    # 5. Full-document requests
    if is_full_document_query(
        message,
        ready_documents
    ):

        if not has_documents:
            return QueryType.CLARIFICATION

        file_references = detect_file_references(
            message,
            ready_documents
        )

        referenced_ids = {
            reference["document_id"]
            for reference in file_references
        }

        if len(referenced_ids) == 1:
            return QueryType.FULL_DOCUMENT

        if len(ready_documents) == 1:
            return QueryType.FULL_DOCUMENT

        return QueryType.CLARIFICATION

    # 6. Exact file or section references
    if is_exact_query(
        message,
        ready_documents
    ):

        if has_documents:
            return QueryType.EXACT_RETRIEVAL

        return QueryType.CLARIFICATION

    # 7. Clearly general conversation
    if is_general_query(message):
        return QueryType.GENERAL_CHAT

    # 8. Context-dependent follow-up requests
    if is_follow_up_query(message):

        if not has_history:
            return QueryType.CLARIFICATION

        if previous_route == QueryType.GENERAL_CHAT:
            return QueryType.GENERAL_CHAT

        if previous_route in {
            QueryType.EXACT_RETRIEVAL,
            QueryType.HYBRID_RETRIEVAL,
            QueryType.FULL_DOCUMENT,
            QueryType.MULTI_DOCUMENT,
        }:

            if has_documents:
                return QueryType.HYBRID_RETRIEVAL

            return QueryType.CLARIFICATION

        if previous_route == QueryType.CLARIFICATION:
            return QueryType.CLARIFICATION

        if previous_route == QueryType.PROJECT_STRUCTURE:
            return QueryType.CLARIFICATION

        # Previous intent is unavailable.
        if has_documents:
            return QueryType.CLARIFICATION

        return QueryType.GENERAL_CHAT

    # 9. Default routing
    if has_documents:
        return QueryType.HYBRID_RETRIEVAL

    return QueryType.GENERAL_CHAT