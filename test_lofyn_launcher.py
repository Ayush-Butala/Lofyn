import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.runtime_identity import installation_id
from launcher import lofyn_launcher as launch


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime = launch.Runtime(root=self.root)
        self.addCleanup(self.runtime.lock.close)

    def response(self):
        return {
            "status": "ok", "application": "Lofyn",
            "installation_id": installation_id(self.root),
        }

    def test_identity_same_root(self):
        self.assertEqual(installation_id(self.root), installation_id(self.root / "."))

    def test_other_installation_identity(self):
        self.assertNotEqual(installation_id(self.root), installation_id(self.root / "other"))

    def test_health_requires_identity(self):
        self.assertTrue(launch.is_our_server(self.response(), self.runtime.identity))
        for invalid in (None, [], {"status": "ok"}, {
            **self.response(), "installation_id": "wrong"
        }, {**self.response(), "status": "failed"}):
            self.assertFalse(launch.is_our_server(invalid, self.runtime.identity))

    def test_lock_blocks_duplicate_and_releases(self):
        first = self.runtime.lock
        second = launch.InstanceLock(first.path)
        self.addCleanup(second.close)
        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        first.close()
        self.assertTrue(second.acquire())

    def test_existing_manual_server_is_reused(self):
        with patch.object(self.runtime, "healthy", return_value=True), \
             patch.object(self.runtime, "ensure_ollama") as engine:
            self.runtime.startup()
        self.assertEqual(self.runtime.events.get_nowait()[0], "external")
        self.assertIsNone(self.runtime.server)
        engine.assert_not_called()

    def test_unrelated_port_never_starts_or_stops_server(self):
        with patch.object(self.runtime, "healthy", return_value=False), \
             patch.object(launch, "port_in_use", return_value=True), \
             patch.object(self.runtime, "ensure_ollama") as engine, \
             patch.object(launch.traceback, "print_exc"):
            self.runtime.startup()
        state, message = self.runtime.events.get_nowait()
        self.assertEqual(state, "error")
        self.assertIn("Port 8000", message)
        self.assertIsNone(self.runtime.server)
        engine.assert_not_called()

    def test_duplicate_reuses_only_matching_server(self):
        with patch.object(self.runtime.lock, "acquire", return_value=False), \
             patch.object(self.runtime, "healthy", return_value=True), \
             patch.object(self.runtime, "ensure_ollama") as engine:
            self.runtime.startup()
        self.assertEqual(self.runtime.events.get_nowait()[0], "starting")
        self.assertEqual(self.runtime.events.get_nowait()[0], "duplicate")
        self.assertIsNone(self.runtime.server)
        engine.assert_not_called()

    def test_running_ollama_is_reused(self):
        with patch.object(launch, "ollama_ready", return_value=True), \
             patch.object(launch.subprocess, "Popen") as process:
            self.runtime.ensure_ollama()
        process.assert_not_called()

    def test_missing_ollama_requires_setup(self):
        with patch.object(launch, "ollama_ready", return_value=False), \
             patch.object(launch, "port_in_use", return_value=False), \
             patch.object(launch, "find_ollama", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "not installed"):
                self.runtime.ensure_ollama()

    def test_started_ollama_left_running_when_ready(self):
        with patch.object(launch, "ollama_ready", side_effect=[False, True]), \
             patch.object(launch, "port_in_use", return_value=False), \
             patch.object(launch, "find_ollama", return_value="ollama.exe"), \
             patch.object(launch.subprocess, "Popen") as start:
            self.runtime.ensure_ollama()
        self.assertEqual(start.call_args.args[0], ["ollama.exe", "serve"])
        self.assertEqual(start.call_args.kwargs["env"]["OLLAMA_HOST"], "127.0.0.1:11434")
        start.return_value.terminate.assert_not_called()

    def test_ollama_failed_before_ready(self):
        with patch.object(launch, "ollama_ready", return_value=False), \
             patch.object(launch, "port_in_use", return_value=False), \
             patch.object(launch, "find_ollama", return_value="ollama.exe"), \
             patch.object(launch.subprocess, "Popen") as start:
            start.return_value.poll.return_value = 1
            with self.assertRaisesRegex(RuntimeError, "did not become ready"):
                self.runtime.ensure_ollama()

    def test_cancel_before_start_does_not_create_server(self):
        self.runtime.request_stop()
        with patch.object(self.runtime, "ensure_ollama") as engine:
            self.runtime.startup()
        self.assertIsNone(self.runtime.server)
        engine.assert_not_called()

    def test_stop_signals_only_owned_backend(self):
        self.runtime.server = MagicMock()
        self.runtime.server.should_exit = False
        self.runtime.request_stop()
        self.assertTrue(self.runtime.server.should_exit)
        self.assertTrue(self.runtime.cancel.is_set())

    def test_wait_for_live_server_before_exit(self):
        release = threading.Event()
        thread = threading.Thread(target=release.wait)
        thread.start()
        try:
            self.runtime.server_thread = thread
            self.assertFalse(self.runtime.stopped())
            with self.assertRaises(RuntimeError):
                self.runtime.close()
        finally:
            release.set()
            thread.join()
        self.assertTrue(self.runtime.stopped())
        self.runtime.close()

    def test_own_backend_start_and_stop(self):
        # Simulate an owned Uvicorn server while exercising real launcher threads.
        release = threading.Event()
        server = MagicMock()
        server.started = True
        server.run.side_effect = release.wait
        server.should_exit = False
        with patch.object(self.runtime, "healthy", side_effect=[False, True]), \
             patch.object(launch, "port_in_use", return_value=False), \
             patch.object(self.runtime, "ensure_ollama"), \
             patch("uvicorn.Config") as config, \
             patch("uvicorn.Server", return_value=server):
            try:
                self.runtime.startup()
                states = []
                while not self.runtime.events.empty():
                    states.append(self.runtime.events.get_nowait()[0])
                self.assertIn("owned", states)
                self.assertEqual(config.call_args.kwargs["host"], "127.0.0.1")
                self.assertFalse(config.call_args.kwargs["reload"])
                self.runtime.request_stop()
                self.assertTrue(server.should_exit)
            finally:
                release.set()
                if self.runtime.server_thread:
                    self.runtime.server_thread.join()


if __name__ == "__main__":
    unittest.main()
