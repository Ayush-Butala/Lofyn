"""Offline regression checks for the model installer and registry."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend import model_registry as registry
from installer import lofyn_model_setup as setup


def entry(name, size=1_000_000_000, **extra):
    return dict(name=name, size=size, **extra)


class ModelSetupTests(unittest.TestCase):
    def setUp(self):
        registry._CAPABILITY_CACHE.clear()
        self.catalog = setup.load_catalog()
        self.names = {"qwen2.5:3b", "qwen2.5:1.5b", "nomic-embed-text:latest"}

    def test_reuses_existing_models(self):
        plan = setup.prepare_plan(self.catalog, ["qwen2.5:3b", "qwen2.5:1.5b"],
                                  "qwen2.5:3b", self.names, 11.65)
        self.assertEqual(plan["missing_models"], [])
        self.assertEqual(plan["download_gb"], 0)

    def test_missing_embedding_and_chat_model(self):
        plan = setup.prepare_plan(self.catalog, ["qwen2.5:3b"],
                                  "qwen2.5:3b", set(), 11.65)
        self.assertEqual([m["tag"] for m in plan["missing_models"]],
                         ["nomic-embed-text", "qwen2.5:3b"])
        self.assertEqual(plan["download_gb"], 2.174)

    def test_unknown_tag_rejected(self):
        with self.assertRaises(ValueError):
            setup.prepare_plan(self.catalog, ["unknown:3b"], "unknown:3b", self.names, 12)

    def test_invalid_default_rejected(self):
        with self.assertRaises(ValueError):
            setup.prepare_plan(self.catalog, ["qwen2.5:3b"], "qwen2.5:1.5b", self.names, 12)

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            setup.prepare_plan(self.catalog, ["qwen2.5:3b", "qwen2.5:3b"],
                               "qwen2.5:3b", self.names, 12)

    def test_ram_guard(self):
        with self.assertRaises(ValueError):
            setup.prepare_plan(self.catalog, ["qwen2.5:14b"], "qwen2.5:14b", self.names, 11.65)

    def test_existing_only_guard(self):
        plan = setup.prepare_plan(self.catalog, ["qwen2.5-coder:3b"],
                                  "qwen2.5-coder:3b", self.names, 11.65)
        with patch.object(setup, "pull_model") as pull, patch.object(registry, "save_model_settings") as save:
            with self.assertRaises(ValueError):
                setup.execute_plan(plan, Path("."), existing_only=True)
            pull.assert_not_called()
            save.assert_not_called()

    def test_existing_only_completion(self):
        plan = setup.prepare_plan(self.catalog, ["qwen2.5:3b"], "qwen2.5:3b", self.names, 11.65)
        with patch.object(registry, "installed_names", return_value=self.names), \
                patch.object(registry, "list_local_chat_models", return_value=[entry("qwen2.5:3b")]), \
                patch.object(setup, "verify_embedding", return_value=768), \
                patch.object(registry, "save_model_settings") as save, \
                patch.object(setup, "pull_model") as pull:
            setup.execute_plan(plan, Path("."), existing_only=True)
            pull.assert_not_called()
            save.assert_called_once_with(["qwen2.5:3b"], "qwen2.5:3b")

    def test_embedding_and_cloud_names_excluded(self):
        models = [entry("nomic-embed-text:latest"), entry("model:cloud"),
                  entry("other:7b-cloud"), entry("custom:latest")]
        with patch.object(registry, "installed_model_entries", return_value=models), \
                patch.object(registry, "request_json", return_value={"capabilities": ["completion"]}) as request:
            self.assertEqual(registry.list_local_chat_models(), [entry("custom:latest")])
            request.assert_called_once_with("POST", "/api/show", payload={"model": "custom:latest"})

    def test_other_embedding_filtered_by_capability(self):
        with patch.object(registry, "request_json", return_value={"capabilities": ["embedding"]}):
            self.assertFalse(registry.is_chat_capable(entry("my-embed:latest")))

    def test_hidden_remote_metadata_excluded(self):
        with patch.object(registry, "request_json",
                          return_value={"capabilities": ["completion"], "remote_host": "example.invalid"}):
            self.assertFalse(registry.is_chat_capable(entry("alias:latest")))

    def test_no_capabilities_fails_closed(self):
        with patch.object(registry, "request_json", return_value={}):
            with self.assertRaises(registry.ModelRegistryError):
                registry.is_chat_capable(entry("custom:latest"))

    def test_cache_uses_digest(self):
        with patch.object(registry, "request_json", return_value={"capabilities": ["completion"]}) as request:
            self.assertTrue(registry.is_chat_capable(entry("custom:latest", digest="one")))
            self.assertTrue(registry.is_chat_capable(entry("custom:latest", digest="one")))
            self.assertTrue(registry.is_chat_capable(entry("custom:latest", digest="two")))
            self.assertEqual(request.call_count, 2)

    def test_settings_and_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            path.write_text('{"unrelated": true}', encoding="utf-8")
            registry.save_model_settings(["qwen2.5:3b"], "qwen2.5:3b", path)
            self.assertTrue(json.loads(path.read_text())["unrelated"])
            models = [entry("qwen2.5:1.5b"), entry("qwen2.5:3b")]
            self.assertEqual(registry.preferred_model(models, settings_path=path), "qwen2.5:3b")
            self.assertEqual(registry.preferred_model(models[:1], settings_path=path), "qwen2.5:1.5b")

    def test_embedding_response_validation(self):
        with patch.object(registry, "request_json", return_value={"embeddings": [[0.1, 0.2]]}):
            self.assertEqual(setup.verify_embedding(), 2)
        with patch.object(registry, "request_json", return_value={"embeddings": [[]]}):
            with self.assertRaises(registry.ModelRegistryError):
                setup.verify_embedding()

    def test_pull_stream_success(self):
        session = MagicMock()
        response = MagicMock()
        response.status_code = 200
        response.iter_lines.return_value = [
            b'{"status":"pulling","total":100,"completed":50}',
            b'{"status":"success"}',
        ]
        session.__enter__.return_value.post.return_value.__enter__.return_value = response
        with patch.object(registry, "local_session", return_value=session):
            setup.pull_model("qwen2.5:3b")
        kwargs = session.__enter__.return_value.post.call_args.kwargs
        self.assertEqual(kwargs["json"]["model"], "qwen2.5:3b")
        self.assertFalse(kwargs["json"]["insecure"])
        self.assertFalse(kwargs["allow_redirects"])

    def test_pull_stream_requires_success(self):
        session = MagicMock()
        response = MagicMock()
        response.status_code = 200
        response.iter_lines.return_value = [b'{"status":"pulling"}']
        session.__enter__.return_value.post.return_value.__enter__.return_value = response
        with patch.object(registry, "local_session", return_value=session):
            with self.assertRaises(registry.ModelRegistryError):
                setup.pull_model("qwen2.5:3b")

    def test_disk_guard(self):
        with patch.object(setup.shutil, "disk_usage", return_value=type("Disk", (), {"free": 1})()):
            with self.assertRaises(ValueError):
                setup.ensure_free_space(Path("."), 1.9)


if __name__ == "__main__":
    unittest.main()
