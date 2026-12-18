
import pytest

from backend.context_manager import (
    group_conversation_turns,
    select_history_turns,
    calculate_context_budget,
    build_context_messages,
)

from backend.token_utils import estimate_messages_tokens


def make_history(count=5):
    history = []

    for i in range(count):
        history.extend([
            {
                "role": "user",
                "content": f"Explain topic {i}."
            },
            {
                "role": "assistant",
                "content": f"Explanation of topic {i}."
            },
        ])

    return history


SYSTEM = [
    {
        "role": "system",
        "content": "You are a helpful assistant."
    }
]

CURRENT = {
    "role": "user",
    "content": "Explain machine learning."
}


# ==========================================
# CONVERSATION TURN GROUPING
# ==========================================

def test_empty_history():
    assert group_conversation_turns([]) == []


def test_complete_turns():
    assert len(group_conversation_turns(make_history(5))) == 5


def test_incomplete_turn_excluded():
    history = make_history(3)

    history.append({
        "role": "user",
        "content": "Unanswered question."
    })

    assert len(group_conversation_turns(history)) == 3


def test_orphan_assistant_excluded():
    history = [
        {"role": "assistant", "content": "Orphan answer."}
    ] + make_history(3)

    assert len(group_conversation_turns(history)) == 3


def test_invalid_role():
    with pytest.raises(ValueError):
        group_conversation_turns([
            {"role": "invalid", "content": "Invalid"}
        ])


# ==========================================
# HISTORY SELECTION
# ==========================================

def test_zero_history_budget():
    result = select_history_turns(make_history(), 0)

    assert result["selected_turns"] == 0
    assert result["used_tokens"] == 0


def test_all_history_fits():
    history = make_history()

    result = select_history_turns(
        history,
        estimate_messages_tokens(history)
    )

    assert result["selected_turns"] == 5
    assert result["messages"] == history


def test_latest_turn_selected():
    history = make_history()
    budget = estimate_messages_tokens(history[-2:])

    result = select_history_turns(history, budget)

    assert result["selected_turns"] == 1
    assert result["messages"] == history[-2:]


def test_strict_budget_boundary():
    history = make_history()
    budget = estimate_messages_tokens(history[-2:]) - 1

    result = select_history_turns(history, budget)

    assert result["selected_turns"] == 0


def test_history_chronological_order():
    history = make_history()

    result = select_history_turns(
        history,
        estimate_messages_tokens(history[-4:])
    )

    assert result["messages"] == history[-4:]


def test_hybrid_history_limit():
    result = select_history_turns(
        make_history(),
        4096,
        max_turns=1
    )

    assert result["selected_turns"] == 1


def test_exact_history_limit():
    result = select_history_turns(
        make_history(),
        4096,
        max_turns=0
    )

    assert result["selected_turns"] == 0


def test_negative_history_budget():
    with pytest.raises(ValueError):
        select_history_turns(make_history(), -1)


def test_negative_turn_limit():
    with pytest.raises(ValueError):
        select_history_turns(
            make_history(),
            4096,
            max_turns=-1
        )


# ==========================================
# CONTEXT BUDGET
# ==========================================

def test_default_context_budget():
    result = calculate_context_budget(SYSTEM, CURRENT)

    assert result["context_window"] == 4096
    assert result["output_tokens"] == 768
    assert result["safety_margin"] == 256
    assert result["fits_context"] is True


def test_long_request_reduces_history_budget():
    short = calculate_context_budget(SYSTEM, CURRENT)

    long = calculate_context_budget(
        SYSTEM,
        {"role": "user", "content": "a" * 1000}
    )

    assert (
        long["available_history_tokens"]
        < short["available_history_tokens"]
    )


def test_history_budget_limit():
    result = calculate_context_budget(
        SYSTEM,
        CURRENT,
        history_limit=100
    )

    assert result["available_history_tokens"] == 100


def test_context_overflow_detected():
    result = calculate_context_budget(
        SYSTEM,
        {"role": "user", "content": "a" * 15000}
    )

    assert result["fits_context"] is False
    assert result["overflow_tokens"] > 0


def test_invalid_context_window():
    with pytest.raises(ValueError):
        calculate_context_budget(
            SYSTEM,
            CURRENT,
            context_window=0
        )


# ==========================================
# COMPLETE CONTEXT CONSTRUCTION
# ==========================================

def test_message_order():
    history = make_history(3)

    result = build_context_messages(
        SYSTEM,
        history,
        CURRENT
    )

    assert result["messages"] == SYSTEM + history + [CURRENT]


def test_current_message_included_once():
    result = build_context_messages(
        SYSTEM,
        make_history(),
        CURRENT
    )

    assert result["messages"].count(CURRENT) == 1
    assert result["messages"][-1] == CURRENT


def test_repeated_user_question_preserved():
    history = [
        CURRENT.copy(),
        {
            "role": "assistant",
            "content": "Previous explanation."
        }
    ]

    result = build_context_messages(
        SYSTEM,
        history,
        CURRENT
    )

    assert result["messages"].count(CURRENT) == 2


def test_total_context_budget_respected():
    result = build_context_messages(
        SYSTEM,
        make_history(500),
        CURRENT
    )

    assert result["total_reserved_tokens"] <= 4096
    assert result["remaining_context_tokens"] >= 0
    assert result["history"]["excluded_turns"] > 0


def test_exact_context_excludes_history():
    result = build_context_messages(
        SYSTEM,
        make_history(),
        CURRENT,
        max_turns=0
    )

    assert result["messages"] == SYSTEM + [CURRENT]


def test_hybrid_context_retains_one_turn():
    history = make_history()

    result = build_context_messages(
        SYSTEM,
        history,
        CURRENT,
        max_turns=1
    )

    assert result["messages"] == SYSTEM + history[-2:] + [CURRENT]


def test_oversized_context_rejected():
    with pytest.raises(ValueError):
        build_context_messages(
            SYSTEM,
            [],
            {"role": "user", "content": "a" * 15000}
        )


def test_database_metadata_removed():
    history = [
        {
            "id": 1,
            "conversation_id": 99,
            "role": "user",
            "content": "Hello"
        },
        {
            "id": 2,
            "conversation_id": 99,
            "role": "assistant",
            "content": "Hello!"
        }
    ]

    result = build_context_messages(
        SYSTEM,
        history,
        CURRENT
    )

    for message in result["messages"]:
        assert set(message.keys()) == {"role", "content"}
