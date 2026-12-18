def estimate_tokens(text: str) -> int:
    """Estimate token usage conservatively."""

    if not text:
        return 0

    character_estimate = (len(text) + 2) // 3

    byte_estimate = (
        len(text.encode("utf-8")) + 3
    ) // 4

    return max(
        character_estimate,
        byte_estimate
    )


def estimate_message_tokens(
    message: dict,
    overhead: int = 8
) -> int:
    """Estimate message tokens including formatting overhead."""

    if overhead < 0:
        raise ValueError(
            "Message overhead cannot be negative."
        )

    return (
        estimate_tokens(message["content"])
        + overhead
    )


def estimate_messages_tokens(
    messages: list[dict],
    overhead: int = 8
) -> int:
    """Estimate total token usage across model messages."""

    if overhead < 0:
        raise ValueError(
            "Message overhead cannot be negative."
        )

    return sum(
        estimate_message_tokens(message, overhead)
        for message in messages
    )