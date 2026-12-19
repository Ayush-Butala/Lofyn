import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from launcher import desktop_window as desktop
from launcher.lofyn_launcher import Runtime


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime = MagicMock()
        self.runtime.stopped.return_value = True
        self.window = MagicMock()
        self.lifecycle = desktop.DesktopLifecycle(
            self.runtime, self.window, "http://127.0.0.1:8000", self.root / "test.log"
        )

    def test_runtime_version(self):
        self.assertTrue(desktop.valid_runtime_version("140.0.1234.2"))
        for version in (None, "0.0.0.0", "", "invalid", "1", "-1.0.0.0"):
            self.assertFalse(desktop.valid_runtime_version(version))

    def test_status_escapes_user_visible_error(self):
        value = desktop.status_html("<script>alert(1)</script>", error=True)
        self.assertNotIn("<script>", value)
        self.assertIn("&lt;script&gt;", value)

    def test_initializing_stays_in_window(self):
        self.lifecycle.handle_event("starting", "Loading...")
        self.window.load_html.assert_called_once()
        self.window.load_url.assert_not_called()

    def test_verified_owned_server_navigates(self):
        self.lifecycle.handle_event("owned", "Ready")
        self.window.load_url.assert_called_once_with("http://127.0.0.1:8000")

    def test_manual_server_navigates(self):
        self.lifecycle.handle_event("external", "Ready")
        self.window.load_url.assert_called_once_with("http://127.0.0.1:8000")

    def test_error_never_opens_workspace(self):
        self.lifecycle.handle_event("error", "Port in use")
        self.window.load_html.assert_called_once()
        self.window.load_url.assert_not_called()

    def test_close_when_already_stopped(self):
        self.assertTrue(self.lifecycle.on_closing())
        self.runtime.request_stop.assert_called_once()
        self.assertTrue(self.lifecycle.ready_to_close.is_set())

    def test_no_navigation_during_shutdown(self):
        self.lifecycle.closing.set()
        self.lifecycle.handle_event("owned", "Ready")
        self.window.load_url.assert_not_called()

    def test_shutdown_waits_before_destroy(self):
        self.runtime.stopped.side_effect = [False, False, False, True]
        with patch.object(desktop.time, "sleep"):
            self.assertFalse(self.lifecycle.on_closing())
            self.lifecycle.stop_thread.join(2)
        self.assertTrue(self.lifecycle.ready_to_close.is_set())
        self.window.destroy.assert_called_once()
        self.runtime.request_stop.assert_called_once()
        self.assertTrue(self.lifecycle.on_closing())

    def test_preacquired_runtime_lock_is_reused(self):
        runtime = Runtime(root=self.root)
        self.addCleanup(runtime.lock.close)
        self.assertTrue(runtime.lock.acquire())
        with patch.object(runtime.lock, "acquire") as acquire, \
             patch.object(runtime, "healthy", return_value=True):
            runtime.startup()
        acquire.assert_not_called()
        self.assertEqual(runtime.events.get_nowait()[0], "external")

    def test_native_window_requests_webview2_and_persistent_profile(self):
        runtime = self.runtime
        runtime.lock.acquire.return_value = True
        runtime.worker = runtime.server_thread = None
        webview = MagicMock()
        webview.settings = {}
        webview.create_window.return_value = self.window
        with patch.object(desktop, "check_desktop", return_value=(webview, "140.0.1.2")), \
             patch.object(desktop.os, "chdir"):
            result = desktop.run_desktop(lambda **_: runtime, self.root, "http://127.0.0.1:8000")
        self.assertEqual(result, 0)
        runtime.start.assert_called_once()
        webview.create_window.assert_called_once()
        self.assertEqual(webview.create_window.call_args.args[0], "Lofyn")
        kwargs = webview.start.call_args.kwargs
        self.assertEqual(kwargs["gui"], "edgechromium")
        self.assertFalse(kwargs["private_mode"])
        self.assertEqual(kwargs["storage_path"], str(self.root / "data" / "desktop_profile"))
        runtime.request_stop.assert_called_once()
        runtime.close.assert_called_once()
        self.assertFalse((self.root / "data" / "lofyn_desktop.pid").exists())

    def test_duplicate_does_not_create_second_window(self):
        self.runtime.lock.acquire.return_value = False
        with patch.object(desktop, "focus_existing", return_value=True) as focus, \
             patch.object(desktop, "check_desktop") as check, \
             patch.object(desktop.os, "chdir"):
            result = desktop.run_desktop(lambda **_: self.runtime, self.root, "http://127.0.0.1:8000")
        self.assertEqual(result, 0)
        check.assert_not_called()
        self.runtime.start.assert_not_called()
        self.runtime.request_stop.assert_not_called()
        focus.assert_called_once()


if __name__ == "__main__":
    unittest.main()
