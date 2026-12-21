
import re
from enum import Enum
from backend.context_manager import group_conversation_turns
from backend.token_utils import estimate_tokens
from backend.reference_detector import detect_file_references
from backend.query_router import (
    is_general_query,
    has_ambiguous_file_reference,
)

class FollowUpType(str, Enum):
    INDEPENDENT = "independent"
    CONTINUATION = "continuation"
    ELABORATION = "elaboration"
    TRANSFORMATION = "transformation"
    EXAMPLE = "example"
    FORMULA = "formula"
    ATTRIBUTE = "attribute"
    REFERENCE = "reference"
    COMPARISON = "comparison"

ORDINAL_NUMBERS = {
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10,
    "last": -1,
}

FOLLOW_UP_PATTERNS = {

    FollowUpType.COMPARISON: (
        r"compare (?:them|both|these|those)",
        r"compare (?:it|this|that) with "
        r"(?:the )?other (?:file|document|report|one)",
        r"what are (?:their|the) "
        r"(?:similarities|differences)",
        r"which (?:one|of them) is "
        r"(?:better|faster|slower|cheaper|more profitable)",
    ),

    FollowUpType.TRANSFORMATION: (
        r"make (?:it|this|that) "
        r"(?:shorter|longer|simpler|better|more detailed)",
        r"(?:simplify|rewrite|summarize|summarise) "
        r"(?:it|this|that)",
        r"(?:explain|describe) (?:it|this|that) "
        r"in (?:simple|simpler|easy|easier) "
        r"(?:words|language|terms)",
        r"(?:convert|put) (?:it|this|that) "
        r"into (?:a table|bullet points|a list)",
        r"give me a shorter version",
    ),

    FollowUpType.FORMULA: (
        r"(?:give|show)(?: me)? "
        r"(?:its|the) (?:formula|equation)",
        r"what is (?:its|the) (?:formula|equation)",
        r"how (?:is it|is that) calculated",
        r"show (?:me )?(?:its|the) calculation",
    ),

    FollowUpType.EXAMPLE: (
        r"(?:give|show)(?: me)? "
        r"(?:an example|some examples|more examples)",
        r"(?:give|show)(?: me)? "
        r"(?:a numerical|a practical|a simple|"
        r"a real.world) example",
        r"(?:give|show)(?: me)? an example "
        r"(?:of|for) (?:it|this|that)",
    ),

    FollowUpType.REFERENCE: (
        r"(?:explain|describe|elaborate on) "
        r"(?:the )?"
        r"(?:first|second|third|fourth|fifth|"
        r"sixth|seventh|eighth|ninth|tenth|last) "
        r"(?:point|step|topic|concept|algorithm)"
        r"(?: in (?:more )?detail)?",

        r"(?:explain|describe) "
        r"(?:the )?(?:point|step|topic) "
        r"\d+(?: in (?:more )?detail)?",
    ),

    FollowUpType.ATTRIBUTE: (
        r"what (?:parameters|arguments|inputs) "
        r"does (?:it|this|that) "
        r"(?:accept|take|require|use)",

        r"what does (?:it|this|that) "
        r"(?:return|do|mean)",

        r"what (?:is|are) (?:its|their) "
        r"(?:purpose|advantages|disadvantages|"
        r"limitations|applications|features|"
        r"benefits|drawbacks|complexity)",

        r"how does (?:it|this|that) work",

        r"why (?:is|does) (?:it|this|that) "
        r"(?:important|useful|needed|used)",
    ),

    FollowUpType.ELABORATION: (
        r"(?:explain|describe|elaborate on) "
        r"(?:it|this|that)"
        r"(?: (?:again|further|in more detail|in detail))?",

        r"explain (?:again|further|more)",
        r"tell me more(?: about (?:it|that|this))?",
        r"why(?: is that)?",
        r"how",
    ),

    FollowUpType.CONTINUATION: (
        r"(?:continue|go on|keep going|carry on)",
        r"what else",
        r"continue (?:the|your) explanation",
        r"continue from the last point",
    ),
}


def normalize_follow_up(message: str) -> str:
    """Normalize text for follow-up classification."""

    if not message:
        return ""

    normalized = message.lower().strip()

    normalized = re.sub(r"\s+", " ", normalized)

    return normalized.rstrip("?.!").strip()


def classify_follow_up(message: str) -> FollowUpType:
    """Classify context-dependent user requests."""

    normalized = normalize_follow_up(message)

    if not normalized:
        return FollowUpType.INDEPENDENT

    for follow_up_type, patterns in FOLLOW_UP_PATTERNS.items():

        if any(
            re.fullmatch(pattern, normalized)
            for pattern in patterns
        ):
            return follow_up_type

    return FollowUpType.INDEPENDENT


def extract_conversation_reference(
    history: list[dict],
    max_turns: int = 5
) -> dict:
    """Identify the recent conversation topic and answer."""

    if max_turns <= 0:
        raise ValueError(
            "Maximum reference turns must be positive."
        )

    turns = group_conversation_turns(history)

    result = {
        "has_context": bool(turns),
        "anchor_found": False,
        "anchor_question": None,
        "latest_question": None,
        "latest_answer": None,
        "anchor_distance": None,
        "examined_turns": 0,
    }

    if not turns:
        return result

    latest_turn = turns[-1]

    result["latest_question"] = (
        latest_turn[0]["content"]
    )

    result["latest_answer"] = "\n\n".join(
        message["content"]
        for message in latest_turn
        if message["role"] == "assistant"
    )

    recent_turns = turns[-max_turns:]

    for distance, turn in enumerate(
        reversed(recent_turns)
    ):

        result["examined_turns"] += 1

        question = turn[0]["content"].strip()

        if not question:
            continue

        follow_up_type = classify_follow_up(
            question
        )

        if follow_up_type == FollowUpType.INDEPENDENT:

            result["anchor_found"] = True
            result["anchor_question"] = question
            result["anchor_distance"] = distance

            break

    return result


def resolve_follow_up_query(
    message: str,
    history: list[dict],
    max_turns: int = 5,
    max_anchor_tokens: int = 256
) -> dict:
    """Build a contextual retrieval query for follow-ups."""

    if max_turns <= 0:
        raise ValueError(
            "Maximum reference turns must be positive."
        )

    if max_anchor_tokens <= 0:
        raise ValueError(
            "Anchor token budget must be positive."
        )

    follow_up_type = classify_follow_up(message)

    result = {
        "original_query": message,
        "retrieval_query": message,
        "follow_up_type": follow_up_type.value,
        "is_follow_up": (
            follow_up_type != FollowUpType.INDEPENDENT
        ),
        "resolved": False,
        "requires_clarification": False,
        "requires_retrieval": True,
        "anchor_question": None,
        "anchor_distance": None,
        "reason": None,
    }

    # Independent requests remain unchanged.
    if follow_up_type == FollowUpType.INDEPENDENT:

        result["reason"] = "independent_query"

        return result

    reference = extract_conversation_reference(
        history=history,
        max_turns=max_turns
    )

    # Follow-up without previous completed conversation.
    if not reference["has_context"]:

        result["requires_clarification"] = True
        result["requires_retrieval"] = False
        result["reason"] = "missing_conversation_context"

        return result

    result["anchor_question"] = reference["anchor_question"]
    result["anchor_distance"] = reference["anchor_distance"]

    # Transformations can use the previous answer directly.
    if follow_up_type == FollowUpType.TRANSFORMATION:

        if not reference["latest_answer"].strip():

            result["requires_clarification"] = True
            result["requires_retrieval"] = False
            result["reason"] = "missing_previous_answer"

            return result

        result["resolved"] = True
        result["requires_retrieval"] = False
        result["reason"] = "previous_answer_transformation"

        return result

    # These references require additional disambiguation.
    if follow_up_type in {
        FollowUpType.REFERENCE,
        FollowUpType.COMPARISON,
    }:

        result["requires_clarification"] = True
        result["requires_retrieval"] = False
        result["reason"] = "reference_resolution_required"

        return result

    # Retrieval-dependent follow-ups need a topic anchor.
    if not reference["anchor_found"]:

        result["requires_clarification"] = True
        result["requires_retrieval"] = False
        result["reason"] = "missing_topic_anchor"

        return result

    anchor = reference["anchor_question"]

    # Avoid injecting excessively large previous requests.
    if estimate_tokens(anchor) > max_anchor_tokens:

        result["requires_clarification"] = True
        result["requires_retrieval"] = False
        result["reason"] = "anchor_budget_exceeded"

        return result

    # Enrich retrieval without modifying the original message.
    result["retrieval_query"] = (
        f"{anchor}\n{message.strip()}"
    )

    result["resolved"] = True
    result["reason"] = "contextual_query_enrichment"

    return result


def extract_numbered_reference(
    message: str
) -> int | None:
    """Extract an ordinal or explicit numbered reference."""

    if classify_follow_up(message) != FollowUpType.REFERENCE:
        return None

    normalized = normalize_follow_up(message)

    ordinal_pattern = (
        r"\b("
        + "|".join(ORDINAL_NUMBERS)
        + r")\s+"
        r"(?:point|step|topic|concept|algorithm)\b"
    )

    ordinal_match = re.search(
        ordinal_pattern,
        normalized
    )

    if ordinal_match:

        return ORDINAL_NUMBERS[
            ordinal_match.group(1)
        ]

    numeric_match = re.search(
        r"\b(?:point|step|topic)\s+(\d+)\b",
        normalized
    )

    if numeric_match:

        number = int(numeric_match.group(1))

        return number if number > 0 else None

    return None


def extract_numbered_items(
    answer: str
) -> dict[int, str]:
    """Extract a single unambiguous numbered list."""

    if not answer or not answer.strip():
        return {}

    items = {}
    inside_code = False

    for line in answer.splitlines():

        stripped = line.strip()

        # Ignore numbered content inside code blocks.
        if stripped.startswith(("```", "~~~")):

            inside_code = not inside_code
            continue

        if inside_code:
            continue

        # Only support top-level numbered list items.
        if line.startswith((" ", "\t")):
            continue

        match = re.match(
            r"^(\d+)[.)]\s+(.+)$",
            line
        )

        if not match:
            continue

        number = int(match.group(1))
        content = match.group(2).strip()

        if number <= 0 or number in items:

            # Repeated numbering may indicate multiple lists.
            return {}

        items[number] = content

    # Require sequential numbering starting from one.
    if list(items) != list(range(1, len(items) + 1)):
        return {}

    return items


def resolve_numbered_reference(
    message: str,
    answer: str,
    max_reference_tokens: int = 128
) -> str | None:
    """Resolve a numbered reference against a previous answer."""

    if max_reference_tokens <= 0:
        raise ValueError(
            "Reference token budget must be positive."
        )

    number = extract_numbered_reference(message)

    if number is None:
        return None

    items = extract_numbered_items(answer)

    if not items:
        return None

    if number == -1:
        number = max(items)

    selected_item = items.get(number)

    if not selected_item:
        return None

    if estimate_tokens(selected_item) > max_reference_tokens:
        return None

    return selected_item


def resolve_comparison_documents(
    message: str,
    anchor_question: str,
    documents: list[dict]
) -> dict:
    """Resolve implicit comparisons within the available document scope."""

    result = {
        "resolved": False,
        "document_ids": [],
        "document_names": [],
        "requires_clarification": False,
        "reason": None,
    }

    if classify_follow_up(message) != FollowUpType.COMPARISON:

        result["reason"] = "not_comparison_follow_up"

        return result

    ready_documents = [
        document
        for document in documents
        if document.get("status") == "ready"
    ]

    if len(ready_documents) < 2:

        result["requires_clarification"] = True
        result["reason"] = "insufficient_documents"

        return result

    references = detect_file_references(
        anchor_question or "",
        ready_documents
    )

    # Detect ambiguous filenames.
    grouped_references = {}

    for reference in references:

        grouped_references.setdefault(
            reference["reference"],
            set()
        ).add(reference["document_id"])

    if any(
        len(document_ids) > 1
        for document_ids in grouped_references.values()
    ):

        result["requires_clarification"] = True
        result["reason"] = "ambiguous_document_reference"

        return result

    referenced_ids = list(dict.fromkeys(
        reference["document_id"]
        for reference in references
    ))

    normalized = normalize_follow_up(message)

    refers_to_other = bool(
        re.search(
            r"\bother (?:file|document|report|one)\b",
            normalized
        )
    )

    selected_ids = []

    if refers_to_other:

        # One known document and exactly one alternative.
        if (
            len(referenced_ids) == 1
            and len(ready_documents) == 2
        ):

            selected_ids = referenced_ids + [
                document["id"]
                for document in ready_documents
                if document["id"] not in referenced_ids
            ]

        else:

            result["requires_clarification"] = True
            result["reason"] = "ambiguous_other_document"

            return result

    elif len(referenced_ids) == 2:

        selected_ids = referenced_ids

    else:

        result["requires_clarification"] = True
        result["reason"] = "ambiguous_comparison_scope"

        return result

    document_lookup = {
        document["id"]: document
        for document in ready_documents
    }

    result["document_ids"] = selected_ids

    result["document_names"] = [
        document_lookup[document_id].get("relative_path")
        or document_lookup[document_id]["filename"]
        for document_id in selected_ids
    ]

    result["resolved"] = True
    result["reason"] = "comparison_documents_resolved"

    return result


def validate_conversation_anchor(
    anchor_question: str | None,
    documents: list[dict],
    max_anchor_tokens: int = 256
) -> dict:
    """Validate a conversation anchor before contextual retrieval."""

    if max_anchor_tokens <= 0:
        raise ValueError(
            "Anchor token budget must be positive."
        )

    result = {
        "valid": False,
        "reason": None,
        "document_ids": [],
    }

    if not anchor_question or not anchor_question.strip():

        result["reason"] = "missing_topic_anchor"

        return result

    if is_general_query(anchor_question):

        result["reason"] = "non_topic_anchor"

        return result

    if estimate_tokens(anchor_question) > max_anchor_tokens:

        result["reason"] = "anchor_budget_exceeded"

        return result

    ready_documents = [
        document
        for document in documents
        if document.get("status") == "ready"
    ]

    if has_ambiguous_file_reference(
        anchor_question,
        ready_documents
    ):

        result["reason"] = "ambiguous_anchor_document"

        return result

    references = detect_file_references(
        anchor_question,
        ready_documents
    )

    result["document_ids"] = list(dict.fromkeys(
        reference["document_id"]
        for reference in references
    ))

    # Detect filename-like references that cannot be
    # matched to a currently available document.
    normalized_anchor = anchor_question.replace("\\", "/")

    filename_pattern = (
        r"[\w.-]+\."
        r"(?:pdf|docx|pptx|xlsx|csv|tsv|ipynb|"
        r"py|cpp|java|js|ts|html|css|json|"
        r"txt|md|sql|yaml|yml)\b"
    )

    remaining_text = normalized_anchor

    for reference in references:

        reference_text = reference["reference"].replace(
            "\\", "/"
        )

        remaining_text = re.sub(
            r"(?<![\w./-])" + re.escape(reference_text)
            + r"(?![\w/-]|\.[\w])",
            " ",
            remaining_text,
        )

    if re.search(
        filename_pattern,
        remaining_text,
        flags=re.IGNORECASE
    ):

        result["reason"] = "unavailable_anchor_document"

        return result

    result["valid"] = True
    result["reason"] = "valid_anchor"

    return result


FOLLOW_UP_CLARIFICATIONS = {
    "missing_conversation_context": (
        "Could you specify the topic or document "
        "you are referring to?"
    ),

    "missing_previous_answer": (
        "There is no previous answer available to modify."
    ),

    "missing_topic_anchor": (
        "Could you specify which topic you want me "
        "to continue explaining?"
    ),

    "non_topic_anchor": (
        "Could you specify the topic you want "
        "to know more about?"
    ),

    "anchor_budget_exceeded": (
        "Could you specify the particular topic "
        "or section you want me to explain?"
    ),

    "ambiguous_anchor_document": (
        "Multiple documents match the previous reference. "
        "Please specify the filename or relative path."
    ),

    "unavailable_anchor_document": (
        "A document referenced earlier is not available "
        "in the current document scope. Please select "
        "or upload the intended document."
    ),

    "unresolved_numbered_reference": (
        "I could not identify that numbered point "
        "unambiguously. Please specify the topic "
        "or paste the point you mean."
    ),

    "insufficient_documents": (
        "There are not enough available documents "
        "for this comparison."
    ),

    "ambiguous_document_reference": (
        "Multiple documents match the previous reference. "
        "Please specify their relative paths."
    ),

    "ambiguous_other_document": (
        "Which other document would you like "
        "me to compare it with?"
    ),

    "ambiguous_comparison_scope": (
        "Which documents or topics would you "
        "like me to compare?"
    ),
}


def get_follow_up_clarification(
    reason: str | None
) -> str:
    """Return a user-friendly clarification message."""

    return FOLLOW_UP_CLARIFICATIONS.get(
        reason,
        "Could you clarify which topic, point "
        "or document you are referring to?"
    )


def prepare_contextual_request(
    message: str,
    history: list[dict],
    documents: list[dict],
    has_folder: bool = False,
    max_turns: int = 5,
    max_anchor_tokens: int = 256,
) -> dict:
    """Resolve a follow-up into a scoped, executable API request.

    The original user message is never rewritten in storage. The
    contextual retrieval and generation strings are model-only.
    """
    from backend.query_router import QueryType, route_query
    from backend.reference_detector import detect_section_references

    result = resolve_follow_up_query(
        message, history,
        max_turns=max_turns,
        max_anchor_tokens=max_anchor_tokens,
    )
    ready = [
        doc for doc in documents if doc.get("status") == "ready"
    ]
    result.update({
        "route": None,
        "document_ids": None,
        "generation_query": message,
        "exact_query": None,
        "requires_previous_answer": False,
        "resolved_item": None,
        "clarification": None,
    })

    if not result["is_follow_up"]:
        return result

    def clarify(reason):
        result.update({
            "route": QueryType.CLARIFICATION,
            "resolved": False,
            "requires_clarification": True,
            "requires_retrieval": False,
            "reason": reason,
            "clarification": get_follow_up_clarification(reason),
        })
        return result

    def resolved(route, reason, document_ids=None):
        result.update({
            "route": route,
            "resolved": True,
            "requires_clarification": False,
            "requires_retrieval": route in {
                QueryType.EXACT_RETRIEVAL,
                QueryType.HYBRID_RETRIEVAL,
                QueryType.MULTI_DOCUMENT,
            },
            "document_ids": document_ids,
            "reason": reason,
            "clarification": None,
        })
        return result

    kind = FollowUpType(result["follow_up_type"])
    if result["reason"] == "missing_conversation_context":
        return clarify(result["reason"])

    # Rewriting an existing answer does not require fresh evidence.
    if kind == FollowUpType.TRANSFORMATION:
        if not result["resolved"]:
            return clarify(result["reason"])
        result["requires_previous_answer"] = True
        return resolved(
            QueryType.GENERAL_CHAT, "previous_answer_transformation", []
        )

    reference = extract_conversation_reference(history, max_turns)
    anchor = result["anchor_question"]

    if kind == FollowUpType.REFERENCE:
        item = resolve_numbered_reference(
            message, reference["latest_answer"] or ""
        )
        if item is None:
            return clarify("unresolved_numbered_reference")
        result["resolved_item"] = item

    validation = validate_conversation_anchor(
        anchor, ready, max_anchor_tokens=max_anchor_tokens
    )
    if not validation["valid"]:
        return clarify(validation["reason"])

    scoped_ids = validation["document_ids"]
    if kind == FollowUpType.COMPARISON:
        comparison = resolve_comparison_documents(message, anchor, ready)
        if not comparison["resolved"]:
            return clarify(comparison["reason"])
        # The engine gets exactly the resolved documents, not the folder.
        # Use a comparison verb even when the user asks "Which one ...?"
        prefix = "Compare the selected documents. Current request: "
        normalized = normalize_follow_up(message)
        if normalized.startswith("which "):
            prefix = "Compare the selected documents on this specific question: "
            if normalized.endswith("more profitable"):
                prefix = (
                    "Compare the selected documents on this specific question "
                    "about available profit figures and profit margins: "
                )
        contextual_question = prefix + message
        result["generation_query"] = contextual_question
        result["retrieval_query"] = contextual_question
        return resolved(
            QueryType.MULTI_DOCUMENT,
            comparison["reason"],
            comparison["document_ids"],
        )

    if not result["resolved"] and kind != FollowUpType.REFERENCE:
        return clarify(result["reason"])

    # Use the same topic and explicitly named file/section as the anchor.
    anchor_route = route_query(anchor, ready, has_folder=has_folder)
    if anchor_route in {QueryType.CLARIFICATION, QueryType.PROJECT_STRUCTURE}:
        return clarify("missing_topic_anchor")

    if anchor_route == QueryType.MULTI_DOCUMENT:
        # Without a stored selection, do not guess which files a
        # singular pronoun or numbered point refers to.
        return clarify("ambiguous_comparison_scope")

    item = result["resolved_item"]
    result["retrieval_query"] = (
        f"{anchor}\n{item}\n{message}" if item
        else f"{anchor}\n{message}"
    )
    result["generation_query"] = (
        "Earlier topic (context only, not a new task):\n"
        f"{anchor}\n\n"
        + (f"Referenced point from the previous answer:\n{item}\n\n"
           if item else "")
        + f"Current request (answer only this):\n{message}"
    )
    result["requires_previous_answer"] = kind in {
        FollowUpType.CONTINUATION, FollowUpType.ELABORATION,
    }
    if kind == FollowUpType.CONTINUATION:
        result["generation_query"] += (
            "\n\nResume from the stopping point in the preceding answer. "
            "Do not restart or repeat material already answered. "
            "Ignore any appended application response or retrieval notice. "
            "If the previous answer is shortened, use the available ending "
            "and original topic to continue."
        )
    if (
        result["requires_previous_answer"]
        and not (reference["latest_answer"] or "").strip()
    ):
        return clarify("missing_previous_answer")

    if detect_section_references(anchor):
        # Keep a page/slide/cell follow-up inside that section.
        result["exact_query"] = anchor
        return resolved(
            QueryType.EXACT_RETRIEVAL, "section_follow_up",
            scoped_ids or None,
        )

    if anchor_route == QueryType.GENERAL_CHAT or not ready:
        return resolved(QueryType.GENERAL_CHAT, "general_topic_follow_up", [])

    # Full-file and exact filename anchors become focused retrieval:
    # we do not re-run an entire expensive analysis for a short follow-up.
    return resolved(
        QueryType.HYBRID_RETRIEVAL, "contextual_query_enrichment",
        scoped_ids or None,
    )
