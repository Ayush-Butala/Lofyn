from backend.token_utils import estimate_messages_tokens


def group_conversation_turns(
    messages: list[dict]
) -> list[list[dict]]:
    """Group completed user-assistant conversation turns."""

    turns = []
    current_turn = []

    for message in messages:

        role = message["role"]

        if role == "user":

            if (
                current_turn
                and current_turn[-1]["role"] == "assistant"
            ):
                turns.append(current_turn)

            current_turn = [message]

        elif role == "assistant":

            if current_turn:
                current_turn.append(message)

        else:
            raise ValueError(
                f"Unsupported conversation role: {role}"
            )

    if (
        current_turn
        and current_turn[-1]["role"] == "assistant"
    ):
        turns.append(current_turn)

    return turns


def select_history_turns(
    messages: list[dict],
    token_budget: int,
    max_turns: int | None = None
) -> dict:
    """Select the newest complete turns within a token budget."""

    if token_budget < 0:
        raise ValueError(
            "History token budget cannot be negative."
        )

    if max_turns is not None and max_turns < 0:
        raise ValueError(
            "Maximum turns cannot be negative."
        )

    turns = group_conversation_turns(messages)

    selected_turns = []
    used_tokens = 0

    for turn in reversed(turns):

        if (
            max_turns is not None
            and len(selected_turns) >= max_turns
        ):
            break

        turn_tokens = estimate_messages_tokens(turn)

        if used_tokens + turn_tokens > token_budget:
            break

        selected_turns.append(turn)
        used_tokens += turn_tokens

    selected_turns.reverse()

    selected_messages = [
        message
        for turn in selected_turns
        for message in turn
    ]

    return {
        "messages": selected_messages,
        "available_turns": len(turns),
        "selected_turns": len(selected_turns),
        "excluded_turns": len(turns) - len(selected_turns),
        "available_messages": len(messages),
        "selected_messages": len(selected_messages),
        "excluded_messages": (
            len(messages) - len(selected_messages)
        ),
        "used_tokens": used_tokens,
        "token_budget": token_budget,
        "remaining_tokens": token_budget - used_tokens,
    }

def calculate_context_budget(
    system_messages: list[dict],
    current_message: dict,
    context_window: int = 4096,
    output_tokens: int = 768,
    safety_margin: int = 256,
    history_limit: int | None = None
) -> dict:
    """Calculate the available conversation history budget."""

    if context_window <= 0:
        raise ValueError(
            "Context window must be positive."
        )

    if output_tokens <= 0:
        raise ValueError(
            "Output token budget must be positive."
        )

    if safety_margin < 0:
        raise ValueError(
            "Safety margin cannot be negative."
        )

    if history_limit is not None and history_limit < 0:
        raise ValueError(
            "History limit cannot be negative."
        )

    if current_message["role"] != "user":
        raise ValueError(
            "Current message must have the user role."
        )

    if any(
        message["role"] != "system"
        for message in system_messages
    ):
        raise ValueError(
            "System messages must have the system role."
        )

    system_tokens = estimate_messages_tokens(
        system_messages
    )

    current_message_tokens = estimate_messages_tokens(
        [current_message]
    )

    mandatory_tokens = (
        system_tokens
        + current_message_tokens
        + output_tokens
        + safety_margin
    )

    available_tokens = (
        context_window - mandatory_tokens
    )

    overflow_tokens = max(
        0, -available_tokens
    )

    history_tokens = max(
        0, available_tokens
    )

    if history_limit is not None:
        history_tokens = min(
            history_tokens,
            history_limit
        )

    return {
        "context_window": context_window,
        "system_tokens": system_tokens,
        "current_message_tokens": current_message_tokens,
        "output_tokens": output_tokens,
        "safety_margin": safety_margin,
        "mandatory_tokens": mandatory_tokens,
        "available_history_tokens": history_tokens,
        "overflow_tokens": overflow_tokens,
        "fits_context": overflow_tokens == 0,
    }

def build_context_messages(
    system_messages: list[dict],
    history: list[dict],
    current_message: dict,
    context_window: int = 4096,
    output_tokens: int = 768,
    safety_margin: int = 256,
    history_limit: int | None = None,
    max_turns: int | None = None
) -> dict:
    """Build model messages within the estimated context budget."""

    budget = calculate_context_budget(
        system_messages=system_messages,
        current_message=current_message,
        context_window=context_window,
        output_tokens=output_tokens,
        safety_margin=safety_margin,
        history_limit=history_limit,
    )

    if not budget["fits_context"]:
        raise ValueError(
            "Mandatory prompt content exceeds the "
            f"context window by "
            f"{budget['overflow_tokens']} estimated tokens."
        )

    selection = select_history_turns(
        messages=history,
        token_budget=budget["available_history_tokens"],
        max_turns=max_turns,
    )

    combined_messages = [
        *system_messages,
        *selection["messages"],
        current_message,
    ]

    messages = [
        {
            "role": message["role"],
            "content": message["content"],
        }
        for message in combined_messages
    ]

    prompt_tokens = estimate_messages_tokens(
        messages
    )

    total_reserved_tokens = (
        prompt_tokens
        + output_tokens
        + safety_margin
    )

    if total_reserved_tokens > context_window:
        raise RuntimeError(
            "Assembled prompt exceeds the context budget."
        )

    return {
        "messages": messages,
        "budget": budget,
        "history": {
            key: value
            for key, value in selection.items()
            if key != "messages"
        },
        "estimated_prompt_tokens": prompt_tokens,
        "total_reserved_tokens": total_reserved_tokens,
        "remaining_context_tokens": (
            context_window - total_reserved_tokens
        ),
        "fits_context": True,
    }


def build_adaptive_context_messages(
    system_messages: list[dict],
    history: list[dict],
    current_message: dict,
    context_window: int = 4096,
    output_tokens: int = 768,
    safety_margin: int = 256,
    history_limit: int | None = None,
    max_turns: int | None = None,
    max_output_tokens: int = 2048,
) -> dict:
    """Use spare estimated context for generation without dropping input."""
    if max_output_tokens < output_tokens:
        raise ValueError("Maximum output must be at least the baseline output.")

    common = dict(
        system_messages=system_messages,
        history=history,
        current_message=current_message,
        context_window=context_window,
        safety_margin=safety_margin,
        history_limit=history_limit,
        max_turns=max_turns,
    )
    baseline = build_context_messages(output_tokens=output_tokens, **common)
    expanded_tokens = min(
        max_output_tokens,
        output_tokens + baseline["remaining_context_tokens"],
    )
    if expanded_tokens <= output_tokens:
        return baseline

    # Revalidate with the existing context manager, including its separate
    # mandatory-input and history estimates. Never sacrifice evidence,
    # conversation turns or the safety margin to increase response length.
    try:
        expanded = build_context_messages(
            output_tokens=expanded_tokens, **common
        )
    except ValueError:
        return baseline

    if expanded["messages"] != baseline["messages"]:
        return baseline

    return expanded


def build_continuation_tail_context(
    baseline: dict,
    system_messages: list[dict],
    history: list[dict],
    current_message: dict,
    context_window: int,
    output_tokens: int,
    safety_margin: int,
) -> dict:
    """Recover a recent answer's tail for continuation when its full turn won't fit."""
    if baseline["history"]["selected_turns"] or not history:
        return baseline
    if history[-1]["role"] != "assistant":
        return baseline
    turns = group_conversation_turns(history)
    if not turns:
        return baseline
    last = turns[-1]
    answer = "\n\n".join(
        item["content"] for item in last if item["role"] == "assistant"
    )
    # Strip Lofyn's own appended notice, not arbitrary model text.
    marker = "\n\n**Response notice:** The response reached its generation limit. "
    if marker in answer:
        prefix, tail = answer.rsplit(marker, 1)
        for notice in (
            "Ask a more specific question for additional details.",
            "Ask me to continue from the last point, or ask a more specific question.",
        ):
            if tail == notice or tail.startswith(notice + "\n\n**Retrieval notice:**"):
                answer = prefix
                break
    if not answer.strip():
        return baseline

    # Try a bounded suffix of the latest answer, retaining the actual last
    # user turn. The validated topic and source evidence remain mandatory.
    # Only this model-only copy is shortened; the database is untouched.
    for size in (1600, 800, 400, 200, 100):
        excerpt = answer[-size:]
        if len(answer) > size:
            excerpt = "[Earlier portion omitted to fit context.]\n" + excerpt
        clipped_history = [
            last[0],
            {"role": "assistant", "content": excerpt},
        ]
        candidate = build_adaptive_context_messages(
            system_messages=system_messages,
            history=clipped_history,
            current_message=current_message,
            context_window=context_window,
            output_tokens=output_tokens,
            safety_margin=safety_margin,
            max_turns=1,
        )
        if candidate["history"]["selected_turns"]:
            return candidate
    return baseline
