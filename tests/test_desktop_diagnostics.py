import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.desktop_diagnostics import DebugRun, VERIFICATION_CHECKS


class DebugRunTests(unittest.TestCase):
    def test_debug_run_records_results_and_exports_selected_logs_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            logs = root / "logs"
            logs.mkdir()
            (logs / "desktop.log").write_text("desktop diagnostic output", encoding="utf-8")
            (logs / "update.log").write_text("installer handoff output", encoding="utf-8")
            (root / "gemini_api_key.dpapi").write_text("secret", encoding="utf-8")
            (root / "timeline.db").write_text("private history", encoding="utf-8")

            run = DebugRun(root)
            self.assertTrue(run.start("1.0.4", frozen=True))
            self.assertFalse(run.start("1.0.4", frozen=True))
            run.record("verification_result", check_id="tray", result="pass")
            bundle = run.export_bundle()

            self.assertTrue(bundle.is_file())
            self.assertFalse(run.active)
            with zipfile.ZipFile(bundle) as archive:
                names = set(archive.namelist())
                self.assertIn("manifest.json", names)
                self.assertIn("logs/desktop.log", names)
                self.assertIn("logs/update.log", names)
                event_name = next(name for name in names if name.startswith("debug-run-"))
                events = [json.loads(line) for line in archive.read(event_name).decode().splitlines()]
                self.assertTrue(any(event["event"] == "verification_result" for event in events))
                manifest = json.loads(archive.read("manifest.json"))
                self.assertNotIn("gemini_api_key.dpapi", names)
                self.assertNotIn("timeline.db", names)
                self.assertIn("API keys and credentials", manifest["excluded"])

    def test_active_debug_run_resumes_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            first = DebugRun(Path(folder))
            first.start("1.0.4", frozen=True)
            second = DebugRun(Path(folder))
            self.assertTrue(second.active)
            second.record("resumed_test_event")
            bundle = second.export_bundle()
            with zipfile.ZipFile(bundle) as archive:
                event_name = next(name for name in archive.namelist() if name.startswith("debug-run-"))
                events = [json.loads(line) for line in archive.read(event_name).decode().splitlines()]
            self.assertTrue(any(event["event"] == "debug_run_resumed_after_restart" for event in events))
            self.assertTrue(any(event["event"] == "resumed_test_event" for event in events))

    def test_verification_checklist_has_expected_acceptance_coverage(self):
        check_ids = {item[0] for item in VERIFICATION_CHECKS}
        self.assertTrue({"launch", "tray", "hotkeys", "window_edit", "card_edit",
                         "clickthrough", "preferences", "idle_game", "updater"} <= check_ids)


if __name__ == "__main__":
    unittest.main()
