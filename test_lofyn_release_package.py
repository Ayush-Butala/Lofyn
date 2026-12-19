"""Static checks of the Windows installer source, without installing anything."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent
ISS = ROOT / "installer" / "lofyn.iss"


class ReleasePackageTests(unittest.TestCase):
    def setUp(self):
        self.source = ISS.read_text(encoding="utf-8")
        self.file_section = self.source.split("[Files]", 1)[1].split("[Run]", 1)[0]
        self.payload = re.findall(r'^Source: "([^"]+)"', self.file_section, re.M)

    def test_explicit_payload(self):
        self.assertTrue(self.payload)
        self.assertIn("backend\\*.py", self.payload)
        self.assertIn("launcher\\*.py", self.payload)
        self.assertIn("installer\\model_catalog.json", self.payload)
        for entry in self.payload:
            self.assertNotRegex(entry.lower(), r"(^|\\)(data|\.venv|\.git|dist|__pycache__)(\\|$)")
            self.assertNotIn("test_", entry)
            self.assertNotEqual(entry, "*")
            self.assertNotEqual(entry, "*.*")

    def test_prerequisite_stages_in_order(self):
        worker = (ROOT / "installer/lofyn_setup_progress.ps1").read_text(encoding="utf-8")
        stages = ["'lofyn_setup.ps1' '-Install'", "'lofyn_desktop_setup.ps1' '-Install'",
                  "'lofyn_models.ps1' '-Install -RequireSelection'", " --backend",
                  "'lofyn_release_shortcuts.ps1' $shortcutExtra"]
        indices = [worker.index(stage) for stage in stages]
        self.assertEqual(indices, sorted(indices))

    def test_backend_verification_gate(self):
        self.assertIn("lofyn_setup_progress.ps1", self.source)
        self.assertIn("SetupReady := RunSetupProgress(ShortcutArgs)", self.source)
        self.assertIn("if Code = 0 then", self.source)
        checker = (ROOT / "installer/lofyn_check_environment.py").read_text(encoding="utf-8-sig")
        self.assertIn('importlib.import_module("backend.api")', checker)
        self.assertIn("rank_bm25", checker)

    def test_progress_worker_checks_child_exit_and_safe_cancel(self):
        worker = (ROOT / "installer/lofyn_setup_progress.ps1").read_text(encoding="utf-8")
        self.assertIn("Windows.Forms.Timer", worker)
        self.assertIn("-PassThru", worker)
        self.assertIn("$script:Child.HasExited", worker)
        self.assertIn("$script:Child.ExitCode", worker)
        self.assertIn("if ($code -ne 0)", worker)
        self.assertIn("if ($script:CancelRequested)", worker)
        self.assertNotIn("Stop-Process", worker)
        self.assertIn("WizardForm.Hide", self.source)
        self.assertIn("WizardForm.Show", self.source)

    def test_launch_is_gated_on_success(self):
        run = self.source.split("[Run]", 1)[1].split("[UninstallRun]", 1)[0]
        self.assertIn("Check: InstallationReady", run)
        self.assertIn("Result := SetupReady", self.source)
        self.assertIn("if not SetupReady then", self.source)
        self.assertIn("Result := 10", self.source)

    def test_uninstall_retains_data(self):
        uninstall = self.source.split("[UninstallDelete]", 1)[1].split("[Code]", 1)[0]
        self.assertIn('Name: "{app}\\.venv"', uninstall)
        self.assertNotIn('Name: "{app}\\data', uninstall)
        self.assertNotIn('Name: "{app}\\*', uninstall)
        self.assertIn('Check: ManagedDirectory', uninstall)

    def test_non_destructive_destination_checks(self):
        self.assertIn("DirectoryNotEmpty(Target) and not ManagedDirectory", self.source)
        self.assertIn("CloseApplications=no", self.source)
        self.assertIn("PrivilegesRequired=lowest", self.source)
        self.assertIn("ArchitecturesAllowed=x64os", self.source)

    def test_model_selection_cancel_is_nonzero_for_installer(self):
        wrapper = (ROOT / "installer/lofyn_models.ps1").read_text(encoding="utf-8-sig")
        self.assertIn("[switch]$RequireSelection", wrapper)
        self.assertIn("if ($RequireSelection) { exit 2 }", wrapper)

    def test_shortcuts_ownership_guards(self):
        script = (ROOT / "installer/lofyn_release_shortcuts.ps1").read_text(encoding="utf-8")
        self.assertIn("Test-OwnedLink", script)
        self.assertIn("$link.TargetPath -eq $pythonw -and $link.Arguments -eq $arguments", script)
        self.assertIn("if (Test-OwnedLink -Path $path)", script)
        self.assertIn("Kept unchanged", script)

    def test_build_outputs_checksum_and_does_not_package_data(self):
        script = (ROOT / "installer/build_lofyn.ps1").read_text(encoding="utf-8")
        self.assertIn("Get-FileHash", script)
        self.assertIn("LofynSetup.exe.sha256", script)
        self.assertIn("Review the compiler output", script)


if __name__ == "__main__":
    unittest.main()
