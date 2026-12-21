import ast
from pathlib import Path
import unittest

from backend.context_manager import (
    build_context_messages,
    build_adaptive_context_messages,
)


class AdaptiveGenerationTests(unittest.TestCase):
    def inputs(self, **changes):
        args = dict(
            system_messages=[{"role": "system", "content": "Answer clearly."}],
            history=[],
            current_message={"role": "user", "content": "Explain binary search."},
            context_window=4096,
            output_tokens=512,
            safety_margin=256,
        )
        args.update(changes)
        return args

    def test_short_exact_request_can_use_2048(self):
        result = build_adaptive_context_messages(**self.inputs(max_turns=0))
        self.assertEqual(result["budget"]["output_tokens"], 2048)
        self.assertLessEqual(result["total_reserved_tokens"], 4096)

    def test_short_chat_can_use_2048(self):
        result = build_adaptive_context_messages(**self.inputs(output_tokens=768))
        self.assertEqual(result["budget"]["output_tokens"], 2048)

    def test_partial_spare_capacity(self):
        args = self.inputs()
        base = build_context_messages(**args)
        args["context_window"] = base["total_reserved_tokens"] + 100
        result = build_adaptive_context_messages(**args)
        self.assertEqual(result["budget"]["output_tokens"], 612)
        self.assertLessEqual(result["total_reserved_tokens"], args["context_window"])

    def test_full_context_keeps_baseline(self):
        args = self.inputs()
        args["context_window"] = build_context_messages(**args)["total_reserved_tokens"]
        self.assertEqual(
            build_adaptive_context_messages(**args),
            build_context_messages(**args),
        )

    def test_preserves_history_and_evidence(self):
        args = self.inputs(
            system_messages=[
                {"role": "system", "content": "Answer clearly. Evidence: code = NORTH-7319."}
            ],
            history=[
                {"role": "user", "content": "What is the code?"},
                {"role": "assistant", "content": "NORTH-7319."},
                {"role": "user", "content": "Explain it."},
                {"role": "assistant", "content": "It is a test code."},
            ],
            current_message={"role": "user", "content": "Give an example."},
            max_turns=1,
        )
        base = build_context_messages(**args)
        result = build_adaptive_context_messages(**args)
        self.assertEqual(result["messages"], base["messages"])
        self.assertEqual(result["history"]["selected_turns"], 1)
        self.assertEqual(result["budget"]["safety_margin"], 256)
        self.assertGreater(result["budget"]["output_tokens"], 512)

    def test_large_input_not_silently_discarded(self):
        args = self.inputs(current_message={"role": "user", "content": "word " * 10000})
        with self.assertRaises(ValueError):
            build_adaptive_context_messages(**args)

    def test_invalid_max_rejected(self):
        with self.assertRaises(ValueError):
            build_adaptive_context_messages(**self.inputs(), max_output_tokens=511)

    def test_api_uses_adaptive_budget(self):
        path = Path(__file__).resolve().parent / "backend" / "api.py"
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "build_adaptive_context_messages"
        ]
        self.assertTrue(calls)
        source = path.read_text(encoding="utf-8-sig")
        self.assertIn('generation_budget = context_result["budget"]["output_tokens"]', source)
        self.assertIn('"num_predict": generation_budget', source)
        self.assertIn('"num_ctx": CHAT_CONTEXT_WINDOW', source)


if __name__ == "__main__":
    unittest.main()
