from backend.operations import check_cancelled
import re
from rank_bm25 import BM25Plus

STOP_WORDS = {
    "a", "an", "the",
    "is", "are", "was", "were",
    "be", "been", "being",
    "of", "to", "in", "on", "at",
    "for", "from", "with", "by",
    "and", "or",
    "what", "which", "who",
    "when", "where", "how", "why",
    "this", "that", "these", "those",
    "it", "its",
    "do", "does", "did",
    "can", "could", "would", "should",
    "please", "explain", "describe",
    "tell", "me"
}

def tokenize_text(text: str) -> list[str]:
    """Tokenize natural language and programming identifiers."""

    words = re.findall(r"\w+", text)

    tokens = []

    for word in words:

        # Preserve the complete original word or identifier.
        check_cancelled()
        normalized_word = word.lower()
        tokens.append(normalized_word)

        # Split snake_case identifiers.
        parts = word.split("_")

        for part in parts:

            check_cancelled()
            if not part:
                continue

            # Split PascalCase and camelCase identifiers.
            separated = re.sub(
                r"([A-Z]+)([A-Z][a-z])",
                r"\1 \2",
                part
            )

            separated = re.sub(
                r"([a-z0-9])([A-Z])",
                r"\1 \2",
                separated
            )

            for subword in separated.split():

                check_cancelled()
                subword = subword.lower()

                if subword != normalized_word:
                    tokens.append(subword)

    return tokens

def retrieve_keyword_chunks(
    question: str,
    chunks: list[dict],
    n_results: int = 5
) -> list[dict]:
    """Retrieve relevant document chunks using BM25."""

    if not chunks or n_results <= 0:
        return []

    query_tokens = [
    token
    for token in tokenize_text(question)
    if token not in STOP_WORDS
    ]

    if not query_tokens:
        return []

    searchable_chunks = []
    tokenized_corpus = []

    for chunk in chunks:

        check_cancelled()
        searchable_text = " ".join([
            chunk.get("filename") or "",
            chunk.get("relative_path") or "",
            chunk.get("text") or ""
        ])

        tokens = tokenize_text(searchable_text)

        if tokens:
            searchable_chunks.append(chunk)
            tokenized_corpus.append(tokens)

    if not tokenized_corpus:
        return []

    # Build the BM25 index.
    bm25 = BM25Plus(tokenized_corpus)

    # Calculate relevance scores.
    scores = bm25.get_scores(query_tokens)

    ranked_chunks = []

    for chunk, tokens, score in zip(
        searchable_chunks,
        tokenized_corpus,
        scores
    ):

        # Ignore chunks without matching query terms.
        check_cancelled()
        if not set(query_tokens).intersection(tokens):
            continue

        ranked_chunks.append({
            **chunk,
            "keyword_score": float(score)
        })

    # Sort from highest to lowest relevance.
    ranked_chunks.sort(
        key=lambda chunk: chunk["keyword_score"],
        reverse=True
    )

    return ranked_chunks[:n_results]

