import unittest

from backend.context_manager import (
    build_adaptive_context_messages,
    build_continuation_tail_context,
)
from backend.follow_up import (
    classify_follow_up,
    prepare_contextual_request,
    FollowUpType,
)


NOTICE = (
    "\n\n**Response notice:** The response reached its generation limit. "
    "Ask me to continue from the last point, or ask a more specific question."
)
QUERY = "Continue from the last point."


class ContinueButtonTests(unittest.TestCase):
    def test_phrase_classified_as_continuation(self):
        self.assertEqual(classify_follow_up(QUERY), FollowUpType.CONTINUATION)

    def test_general_topic_and_stop_instruction(self):
        request = prepare_contextual_request(
            QUERY,
            [{"role": "user", "content": "Explain binary search."},
             {"role": "assistant", "content": "First, sort the list." + NOTICE}],
            [],
        )
        self.assertTrue(request["resolved"])
        self.assertTrue(request["requires_previous_answer"])
        self.assertIn("binary search", request["generation_query"])
        self.assertIn("Do not restart or repeat", request["generation_query"])

    def test_exact_section_scope_preserved(self):
        request = prepare_contextual_request(
            QUERY,
            [{"role": "user", "content": "Explain page 2 of alpha.pdf."},
             {"role": "assistant", "content": "The first idea is..." + NOTICE}],
            [{"id": "d1", "filename": "alpha.pdf", "status": "ready"},
             {"id": "d2", "filename": "beta.pdf", "status": "ready"}],
        )
        self.assertTrue(request["resolved"])
        self.assertEqual(request["exact_query"], "Explain page 2 of alpha.pdf.")
        self.assertEqual(request["document_ids"], ["d1"])

    def inputs(self, answer):
        return dict(
            system_messages=[{"role": "system", "content": "Evidence: ALPHA-17"}],
            history=[
                {"role": "user", "content": "Explain binary search."},
                {"role": "assistant", "content": answer},
            ],
            current_message={"role": "user", "content": QUERY + " Explain binary search."},
            context_window=4096,
            output_tokens=768,
            safety_margin=256,
        )

    def test_tail_recovers_when_full_turn_wont_fit(self):
        args = self.inputs("Earlier material. " * 3000 + "Stopping point: 12345." + NOTICE)
        original = [dict(m) for m in args["history"]]
        baseline = build_adaptive_context_messages(**args, max_turns=1)
        self.assertEqual(baseline["history"]["selected_turns"], 0)
        result = build_continuation_tail_context(baseline, **args)
        self.assertEqual(result["history"]["selected_turns"], 1)
        ending = result["messages"][-2]["content"]
        self.assertIn("Stopping point: 12345.", ending)
        self.assertNotIn("Response notice:", ending)
        self.assertIn("Earlier portion omitted", ending)
        self.assertEqual(result["messages"][0], args["system_messages"][0])
        self.assertEqual(result["messages"][-1], args["current_message"])
        self.assertEqual(args["history"], original)
        self.assertLessEqual(result["total_reserved_tokens"], args["context_window"])
        self.assertEqual(result["budget"]["safety_margin"], 256)

    def test_full_turn_is_not_clipped(self):
        args = self.inputs("Short answer." + NOTICE)
        baseline = build_adaptive_context_messages(**args, max_turns=1)
        self.assertEqual(build_continuation_tail_context(baseline, **args), baseline)

    def test_no_context_still_fails_closed(self):
        args = self.inputs("Long answer. " * 2000)
        baseline = build_adaptive_context_messages(**args, max_turns=1)
        # Pick a window with precisely the baseline's mandatory reservation.
        args["context_window"] = baseline["estimated_prompt_tokens"] + 768 + 256
        baseline = build_adaptive_context_messages(**args, max_turns=1)
        self.assertEqual(build_continuation_tail_context(baseline, **args), baseline)


if __name__ == "__main__":
    unittest.main()
