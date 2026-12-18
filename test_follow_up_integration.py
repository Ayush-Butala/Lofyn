"""Deterministic follow-up and chat integration tests (no Ollama calls)."""
import unittest
from unittest.mock import Mock, patch

from backend.follow_up import prepare_contextual_request
from backend.query_router import QueryType, is_follow_up_query, route_query


def doc(identifier, name, folder_id=None, status="ready"):
    return {
        "id": identifier,
        "filename": name,
        "relative_path": None,
        "folder_id": folder_id,
        "status": status,
    }


def turn(question, answer="The previous explanation."):
    return [
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ]


ALPHA = doc("d1", "alpha.pdf")
BETA = doc("d2", "beta.pdf")
GAMMA = doc("d3", "gamma.pdf")
DOCS = [ALPHA, BETA, GAMMA]


class FollowUpDecisionTests(unittest.TestCase):
    def plan(self, question, history=(), documents=()):
        return prepare_contextual_request(
            question, list(history), list(documents)
        )

    def test_independent_requests_unchanged(self):
        for question in [
            "Hello", "Explain page 9", "Explain Python",
            "Compare alpha.pdf and beta.pdf", "Summarize alpha.pdf",
        ]:
            with self.subTest(question=question):
                result = self.plan(question, turn("Explain Python."), DOCS)
                self.assertFalse(result["is_follow_up"])
                self.assertEqual(result["generation_query"], question)
                self.assertEqual(result["retrieval_query"], question)
                self.assertIsNone(result["route"])

    def test_shared_classifier(self):
        for question in [
            "Give me its formula.", "Explain the second point.",
            "Which one is more profitable?", "Continue.",
            "Make it shorter.", "What does it return?",
        ]:
            with self.subTest(question=question):
                self.assertTrue(is_follow_up_query(question))
                self.assertEqual(
                    route_query(question, DOCS, has_history=False),
                    QueryType.CLARIFICATION,
                )

    def test_formula_general_topic(self):
        result = self.plan("Give me its formula.", turn("Explain PageRank."))
        self.assertEqual(result["route"], QueryType.GENERAL_CHAT)
        self.assertIn("PageRank", result["generation_query"])
        self.assertIn("Give me its formula.", result["generation_query"])
        self.assertFalse(result["requires_retrieval"])

    def test_focused_file_follow_up(self):
        result = self.plan("What does it return?", turn("Explain alpha.pdf."), DOCS)
        self.assertEqual(result["route"], QueryType.HYBRID_RETRIEVAL)
        self.assertEqual(result["document_ids"], ["d1"])
        self.assertIsNone(result["exact_query"])
        self.assertIn("alpha.pdf", result["retrieval_query"])
        self.assertEqual(result["original_query"], "What does it return?")

    def test_inherited_page(self):
        result = self.plan(
            "Give me its formula.", turn("Explain page 9 of alpha.pdf."), DOCS
        )
        self.assertEqual(result["route"], QueryType.EXACT_RETRIEVAL)
        self.assertEqual(result["exact_query"], "Explain page 9 of alpha.pdf.")
        self.assertEqual(result["document_ids"], ["d1"])

    def test_inherited_slide_and_cell(self):
        for section in ["slide 3", "cells 1-5"]:
            question = f"Explain {section}."
            result = self.plan("Tell me more.", turn(question), [ALPHA])
            self.assertEqual(result["route"], QueryType.EXACT_RETRIEVAL)
            self.assertEqual(result["exact_query"], question)

    def test_transformation_skips_retrieval(self):
        result = self.plan("Make it shorter.", turn("Explain alpha.pdf."), DOCS)
        self.assertEqual(result["route"], QueryType.GENERAL_CHAT)
        self.assertFalse(result["requires_retrieval"])
        self.assertTrue(result["requires_previous_answer"])
        self.assertEqual(result["generation_query"], "Make it shorter.")

    def test_numbered_point(self):
        history = turn("Explain retrieval methods.", "1. Semantic retrieval\n2. Keyword retrieval")
        result = self.plan("Explain the second point.", history)
        self.assertEqual(result["route"], QueryType.GENERAL_CHAT)
        self.assertEqual(result["resolved_item"], "Keyword retrieval")
        self.assertIn("Keyword retrieval", result["generation_query"])

    def test_invalid_numbered_point(self):
        result = self.plan("Explain the third point.", turn("Explain retrieval.", "1. Semantic retrieval"))
        self.assertEqual(result["route"], QueryType.CLARIFICATION)
        self.assertEqual(result["reason"], "unresolved_numbered_reference")

    def test_comparison_retains_precise_pair(self):
        result = self.plan("Which one is more profitable?", turn("Compare alpha.pdf and beta.pdf."), DOCS)
        self.assertEqual(result["route"], QueryType.MULTI_DOCUMENT)
        self.assertEqual(set(result["document_ids"]), {"d1", "d2"})
        self.assertIn("Which one is more profitable?", result["generation_query"])
        self.assertNotIn("gamma.pdf", result["generation_query"])

    def test_other_document(self):
        result = self.plan("Compare it with the other file.", turn("Explain alpha.pdf."), [ALPHA, BETA])
        self.assertEqual(result["route"], QueryType.MULTI_DOCUMENT)
        self.assertEqual(result["document_ids"], ["d1", "d2"])

    def test_ambiguous_other_document(self):
        result = self.plan("Compare it with the other file.", turn("Explain alpha.pdf."), DOCS)
        self.assertEqual(result["reason"], "ambiguous_other_document")
        self.assertEqual(result["route"], QueryType.CLARIFICATION)

    def test_out_of_scope_document_not_substituted(self):
        result = self.plan("Compare them.", turn("Compare alpha.pdf and beta.pdf."), [ALPHA, GAMMA])
        self.assertEqual(result["route"], QueryType.CLARIFICATION)
        self.assertEqual(result["reason"], "unavailable_anchor_document")

    def test_missing_context(self):
        result = self.plan("Continue.", [], DOCS)
        self.assertEqual(result["route"], QueryType.CLARIFICATION)
        self.assertFalse(result["requires_retrieval"])

    def test_unanswered_turn_is_not_anchor(self):
        history = turn("Explain alpha.pdf.") + [{"role": "user", "content": "Explain beta.pdf."}]
        result = self.plan("Give me an example.", history, DOCS)
        self.assertEqual(result["document_ids"], ["d1"])

    def test_new_topic_replaces_old_anchor(self):
        history = turn("Explain alpha.pdf.") + turn("Give me an example.") + turn("Explain beta.pdf.")
        result = self.plan("How does it work?", history, DOCS)
        self.assertEqual(result["document_ids"], ["d2"])
        self.assertNotIn("alpha.pdf", result["retrieval_query"])

    def test_non_topic_anchor(self):
        result = self.plan("Give me an example.", turn("Hello"), DOCS)
        self.assertEqual(result["route"], QueryType.CLARIFICATION)
        self.assertEqual(result["reason"], "non_topic_anchor")

    def test_pending_document_excluded(self):
        result = self.plan("Give me an example.", turn("Explain beta.pdf."), [
            ALPHA, doc("d2", "beta.pdf", status="processing")
        ])
        self.assertEqual(result["reason"], "unavailable_anchor_document")

    def test_missing_section_document(self):
        result = self.plan("Give me its formula.", turn("Explain page 9."))
        self.assertEqual(result["route"], QueryType.CLARIFICATION)

    def test_required_previous_answer_for_continue(self):
        result = self.plan("Continue.", turn("Explain Python.", ""))
        self.assertEqual(result["reason"], "missing_previous_answer")
        self.assertEqual(result["route"], QueryType.CLARIFICATION)


class ChatFollowUpTests(unittest.TestCase):
    def setUp(self):
        # Only the chat API is under test; its IO dependencies are mocked.
        from backend import api
        self.api = api
        self.history = []
        self.documents = []
        self.saved = []
        self.chunks = [{
            "document_id": "d1",
            "filename": "alpha.pdf",
            "relative_path": None,
            "folder_id": None,
            "text": "Example source content.",
            "page_number": 9,
        }]
        self.ollama_response = Mock()
        self.ollama_response.json.return_value = {
            "message": {"content": "Mock answer."}, "done_reason": "stop",
        }
        self.post = Mock(return_value=self.ollama_response)
        self.hybrid = Mock(return_value=self.chunks)
        self.exact = Mock(return_value={
            "handled": True, "warnings": [], "message": None,
            "chunks": self.chunks,
        })
        self.multi = Mock(return_value={"answer": "Mock comparison.", "analysis": None})
        self.validate_model = Mock(return_value="mock-model")
        folder = {"id": "f1", "conversation_id": 1, "status": "ready", "folder_name": "Test folder"}
        self.mocked = patch.multiple(
            api,
            get_conversation=Mock(return_value={"id": 1}),
            get_messages=Mock(side_effect=lambda _: self.history.copy()),
            get_documents=Mock(side_effect=lambda _: self.documents.copy()),
            get_folders=Mock(return_value=[]),
            get_folder=Mock(return_value=folder),
            get_folder_documents=Mock(side_effect=lambda _: self.documents.copy()),
            add_message=Mock(side_effect=lambda _, role, content: self.saved.append((role, content))),
            validate_selected_model=self.validate_model,
            retrieve_hybrid_chunks=self.hybrid,
            resolve_exact_retrieval=self.exact,
            execute_multi_document_analysis=self.multi,
            format_document_context=Mock(return_value="Mock source content."),
            format_source_availability=Mock(return_value="alpha.pdf"),
            validate_section_references=Mock(return_value=[]),
        )
        self.mocked.start()
        self.addCleanup(self.mocked.stop)
        self.request_patch = patch.object(api.requests, "post", self.post)
        self.request_patch.start()
        self.addCleanup(self.request_patch.stop)

    def call(self, question, folder_id=None):
        response = self.api.chat(self.api.ChatRequest(
            message=question, conversation_id=1, model="mock-model",
            folder_id=folder_id,
        ))
        self.assertEqual(self.saved[0], ("user", question))
        self.assertEqual(len([m for m in self.saved if m[0] == "user"]), 1)
        self.assertEqual(self.saved[-1], ("assistant", response.response))
        return response

    def test_general_chat_follow_up(self):
        self.history = turn("Explain PageRank.")
        self.call("Give me its formula.")
        self.hybrid.assert_not_called()
        self.exact.assert_not_called()
        prompt = self.post.call_args.kwargs["json"]["messages"]
        self.assertIn("PageRank", prompt[-1]["content"])
        self.assertIn("Give me its formula.", prompt[-1]["content"])

    def test_transform_previous_answer_with_documents(self):
        self.history = turn("Explain alpha.pdf.", "Important previous answer.")
        self.documents = DOCS
        self.call("Make it shorter.")
        self.hybrid.assert_not_called()
        self.exact.assert_not_called()
        prompt = self.post.call_args.kwargs["json"]["messages"]
        self.assertEqual(prompt[-2]["content"], "Important previous answer.")
        self.assertEqual(prompt[-1]["content"], "Make it shorter.")

    def test_anchored_hybrid_scope(self):
        self.history = turn("Explain alpha.pdf.")
        self.documents = DOCS
        self.call("Give me an example.")
        self.exact.assert_not_called()
        self.assertEqual(self.hybrid.call_args.kwargs["allowed_document_ids"], ["d1"])
        self.assertIn("alpha.pdf", self.hybrid.call_args.kwargs["question"])
        prompt = self.post.call_args.kwargs["json"]["messages"]
        self.assertIn("Give me an example.", prompt[-1]["content"])

    def test_exact_inherited_section(self):
        self.history = turn("Explain page 9 of alpha.pdf.")
        self.documents = DOCS
        self.call("Give me its formula.")
        self.hybrid.assert_not_called()
        self.assertEqual(self.exact.call_args.kwargs["question"], "Explain page 9 of alpha.pdf.")
        self.assertEqual(self.exact.call_args.kwargs["documents"], [ALPHA])

    def test_failed_exact_does_not_fall_back_to_hybrid(self):
        self.history = turn("Explain page 9 of alpha.pdf.")
        self.documents = DOCS
        self.exact.return_value = {"handled": False}
        response = self.call("Give me its formula.")
        self.assertIn("earlier document section", response.response)
        self.hybrid.assert_not_called()
        self.post.assert_not_called()

    def test_comparison_routes_to_multi_document(self):
        self.history = turn("Compare alpha.pdf and beta.pdf.")
        self.documents = DOCS
        self.call("Which one is more profitable?")
        self.assertEqual(set(self.multi.call_args.kwargs["selected_document_ids"]), {"d1", "d2"})
        self.assertIn("Which one is more profitable?", self.multi.call_args.kwargs["question"])
        self.hybrid.assert_not_called()
        self.post.assert_not_called()

    def test_selected_folder_rejects_out_of_scope_anchor(self):
        self.history = turn("Compare alpha.pdf and beta.pdf.")
        self.documents = [doc("d1", "alpha.pdf", "f1"), doc("d2", "beta.pdf", "f2"), doc("d3", "gamma.pdf", "f1")]
        self.call("Compare them.", folder_id="f1")
        self.multi.assert_not_called()
        self.post.assert_not_called()
        self.validate_model.assert_not_called()

    def test_clarification_does_not_call_model(self):
        self.call("Continue.")
        self.post.assert_not_called()
        self.hybrid.assert_not_called()
        self.exact.assert_not_called()
        self.validate_model.assert_not_called()

    def test_no_evidence_does_not_generate(self):
        self.history = turn("Explain alpha.pdf.")
        self.documents = DOCS
        self.hybrid.return_value = []
        response = self.call("Give me an example.")
        self.assertIn("could not retrieve relevant evidence", response.response)
        self.post.assert_not_called()
        self.validate_model.assert_not_called()

    def test_oversized_previous_answer(self):
        self.history = turn("Explain alpha.pdf.", "x" * 20000)
        self.documents = DOCS
        response = self.call("Make it shorter.")
        self.assertIn("previous answer is too large", response.response)
        self.post.assert_not_called()

    def test_independent_general_unaffected(self):
        self.history = turn("Explain alpha.pdf.")
        self.documents = DOCS
        self.call("What is 15 + 27?")
        self.hybrid.assert_not_called()
        self.exact.assert_not_called()
        self.assertEqual(self.post.call_args.kwargs["json"]["messages"][-1]["content"], "What is 15 + 27?")

    def test_independent_exact_unaffected(self):
        self.history = turn("Explain beta.pdf.")
        self.documents = DOCS
        self.call("Explain page 9 of alpha.pdf.")
        self.assertEqual(self.exact.call_args.kwargs["question"], "Explain page 9 of alpha.pdf.")
        self.assertEqual(self.post.call_args.kwargs["json"]["messages"][-1]["content"], "Explain page 9 of alpha.pdf.")


class MultiDocumentScopeTests(unittest.TestCase):
    def test_invalid_resolved_pair_is_rejected_before_loading(self):
        from backend import api
        with patch.object(api, "load_multi_documents") as load:
            result = api.execute_multi_document_analysis(
                question="Compare the selected documents.",
                documents=[ALPHA, GAMMA], model="mock-model", conversation_id=1,
                selected_document_ids=["d1", "d2"],
            )
            self.assertIsNone(result["analysis"])
            self.assertIn("not available", result["answer"])
            load.assert_not_called()

    def test_exact_pair_passed_to_loader(self):
        from backend import api
        with patch.object(api, "load_multi_documents", return_value={
            "can_analyze": False, "failed_documents": [],
        }) as load:
            api.execute_multi_document_analysis(
                question="Compare the selected documents.",
                documents=DOCS, model="mock-model", conversation_id=1,
                selected_document_ids=["d1", "d2"],
            )
            load.assert_called_once_with([ALPHA, BETA])


if __name__ == "__main__":
    unittest.main()
