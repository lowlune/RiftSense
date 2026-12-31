import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tools import desktop_app


class FakeProcess:
    pid = 1234
    stdout = None

    def __init__(self, code=None):
        self.code = code
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.code

    def wait(self, timeout=None):
        self.code = 0
        return 0

    def terminate(self):
        self.terminated = True
        self.code = 0

    def kill(self):
        self.killed = True
        self.code = 1


class DesktopPathTests(unittest.TestCase):
    def test_port_and_urls_honor_environment(self):
        self.assertEqual(desktop_app.resolve_port({"LEAGUEHELPER_PORT": "8888"}), 8888)
        self.assertEqual(desktop_app.dashboard_url(8888), "http://127.0.0.1:8888")
        self.assertEqual(desktop_app.health_url(8888), "http://127.0.0.1:8888/api/health")

    def test_invalid_port_is_rejected(self):
        for value in ("zero", "0", "65536", "-1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                desktop_app.resolve_port({"LEAGUEHELPER_PORT": value})

    def test_windows_default_data_dir_and_override(self):
        path = desktop_app.resolve_data_dir(
            {"LOCALAPPDATA": r"C:\Users\Tester\AppData\Local"},
            platform="nt", home=r"C:\Users\Tester"
        )
        # On a POSIX CI runner, pathlib intentionally models the host OS.
        # Assert the selected AppData root and final folder without assuming
        # that the host can instantiate a native WindowsPath.
        self.assertEqual(path.name, "LeagueHelper")
        self.assertIn(r"C:\Users\Tester\AppData\Local", str(path))
        override = desktop_app.resolve_data_dir(
            {"LEAGUEHELPER_DATA_DIR": "/tmp/lh-custom"}, platform="nt"
        )
        self.assertEqual(str(override), str(Path("/tmp/lh-custom").resolve()))

    def test_first_run_seeds_only_missing_configs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "resources"
            data = Path(temp) / "user-data"
            root.mkdir()
            (root / "build_intent.txt").write_text("default plan", encoding="utf-8")
            (root / "coach_modes.json").write_text('{"triage": false}', encoding="utf-8")
            data.mkdir()
            (data / "build_intent.txt").write_text("my personal plan", encoding="utf-8")

            desktop_app.seed_user_config(root, data)

            self.assertEqual(
                (data / "build_intent.txt").read_text(encoding="utf-8"),
                "my personal plan"
            )
            self.assertEqual(
                json.loads((data / "coach_modes.json").read_text(encoding="utf-8")),
                {"triage": False}
            )


class OverlayNativeStyleTests(unittest.TestCase):
    def test_overlay_is_tool_window_not_taskbar_app_window(self):
        app_window = 0x00040000
        tool_window = 0x00000080
        layered = 0x00080000
        transparent = 0x00000020
        no_activate = 0x08000000
        original = app_window | transparent | no_activate | 0x100
        normal = desktop_app.overlay_extended_style(original, interactive=False)
        self.assertFalse(normal & app_window)
        self.assertTrue(normal & tool_window)
        self.assertTrue(normal & layered)
        self.assertTrue(normal & transparent)
        self.assertTrue(normal & no_activate)
        editing = desktop_app.overlay_extended_style(original, interactive=True)
        self.assertFalse(editing & app_window)
        self.assertTrue(editing & tool_window)
        self.assertFalse(editing & transparent)
        self.assertFalse(editing & no_activate)

    def test_tray_uses_its_own_message_loop_thread(self):
        source = (Path(__file__).resolve().parents[1] / "tools" / "desktop_app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('target=self.icon.run, name="LeagueHelperTray"', source)
        self.assertNotIn("self.icon.run_detached()", source)

    def test_exiting_edit_mode_does_not_resurface_a_hidden_overlay(self):
        app = desktop_app.DesktopApplication.__new__(desktop_app.DesktopApplication)
        app._overlay_edit_mode = True
        app._overlay_visible = False
        app.window = mock.Mock()
        app.supervisor = mock.Mock()
        with mock.patch("tools.desktop_app.threading.Timer") as timer:
            self.assertTrue(app._set_overlay_edit_mode(False))
        app.window.show.assert_not_called()
        self.assertFalse(app._overlay_edit_mode)
        timer.assert_called_once()

    def test_entering_edit_mode_shows_a_hidden_overlay(self):
        app = desktop_app.DesktopApplication.__new__(desktop_app.DesktopApplication)
        app._overlay_edit_mode = False
        app._overlay_visible = False
        app.window = mock.Mock()
        app.supervisor = mock.Mock()
        with mock.patch("tools.desktop_app.threading.Timer"):
            self.assertTrue(app._set_overlay_edit_mode(True))
        app.window.show.assert_called_once()
        self.assertTrue(app._overlay_visible)
        self.assertTrue(app._overlay_edit_mode)


class OverlayLayoutTests(unittest.TestCase):
    def test_default_overlay_geometry_is_top_right(self):
        with tempfile.TemporaryDirectory() as temp:
            bounds = desktop_app.load_overlay_geometry(temp, screen_width=1600)
        self.assertEqual(bounds, {"x": 1076, "y": 32, "width": 500, "height": 310})

    def test_overlay_geometry_round_trips_and_clamps_size(self):
        with tempfile.TemporaryDirectory() as temp:
            desktop_app.save_overlay_geometry(temp, {
                "x": 145, "y": 70, "width": 5000, "height": 20
            })
            bounds = desktop_app.load_overlay_geometry(temp)
        self.assertEqual(bounds, {"x": 145, "y": 70, "width": 1400, "height": 180})

    def test_invalid_overlay_geometry_uses_safe_default(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "overlay_layout.json").write_text("{broken", encoding="utf-8")
            bounds = desktop_app.load_overlay_geometry(temp, screen_width=1280)
        self.assertEqual(bounds["x"], 756)
        self.assertEqual(bounds["width"], desktop_app.OVERLAY_WIDTH)


class OverlayEditorMarkupTests(unittest.TestCase):
    def test_overlay_editor_supports_card_dragging_and_reset(self):
        html = (Path(__file__).resolve().parents[1] / "ui" / "overlay.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("window.__leagueHelperSetEditMode", html)
        self.assertIn("window.__leagueHelperResetLayout", html)
        self.assertIn("CARD_LAYOUT_KEY", html)
        self.assertIn("begin_overlay_drag", html)
        self.assertIn("resize_overlay", html)


class HealthAndLifecycleTests(unittest.TestCase):
    def test_health_probe_accepts_degraded_but_valid_leaguehelper_response(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"app":"1.0.0","status":"degraded"}'

        opener = mock.Mock(return_value=Response())
        self.assertTrue(desktop_app.probe_health(7777, opener=opener))
        opener.assert_called_once_with(
            "http://127.0.0.1:7777/api/health", timeout=2.0
        )

    def test_health_probe_rejects_non_leaguehelper_response(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"ok":true}'

        self.assertFalse(
            desktop_app.probe_health(
                7777, opener=lambda *args, **kwargs: Response()
            )
        )

    def test_autocoach_is_gated_on_server_readiness(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "build_intent.txt").write_text("", encoding="utf-8")
            (root / "coach_modes.json").write_text("{}", encoding="utf-8")
            supervisor = desktop_app.DesktopSupervisor(
                resources=root, data_dir=root / "data", port=7777,
                process_factory=mock.Mock(), logger=mock.Mock()
            )
            with mock.patch.object(
                supervisor, "ensure_server", side_effect=RuntimeError("not ready")
            ), mock.patch.object(supervisor, "start_autocoach") as start_coach:
                with self.assertRaises(RuntimeError):
                    supervisor.start()
                start_coach.assert_not_called()

    def test_restart_autocoach_stops_old_process_before_new_start(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "AutoCoach.ps1").write_text("", encoding="utf-8")
            old = FakeProcess()
            factory = mock.Mock(return_value=FakeProcess())
            supervisor = desktop_app.DesktopSupervisor(
                resources=root, data_dir=root / "data", port=7777,
                process_factory=factory, logger=mock.Mock()
            )
            supervisor.coach_process = old

            with mock.patch(
                "tools.desktop_app.shutil.which", return_value="powershell.exe"
            ), mock.patch(
                "tools.desktop_app.terminate_process_tree", return_value=True
            ) as stop:
                new_process = supervisor.restart_autocoach()

            stop.assert_called_once_with(old, supervisor.logger)
            self.assertIs(new_process, supervisor.coach_process)
            self.assertIsNot(new_process, old)
            self.assertEqual(factory.call_args.args[0][0], "powershell.exe")
            self.assertIn(
                "http://127.0.0.1:7777/api/events",
                factory.call_args.args[0]
            )

    def test_shutdown_does_not_stop_a_reused_external_server(self):
        with tempfile.TemporaryDirectory() as temp:
            supervisor = desktop_app.DesktopSupervisor(
                resources=temp, data_dir=Path(temp) / "data",
                logger=mock.Mock()
            )
            external = FakeProcess()
            supervisor.server_process = external
            supervisor.server_owned = False

            supervisor.shutdown()

            self.assertFalse(external.terminated)

    def test_process_tree_shutdown_uses_taskkill_tree_on_windows(self):
        process = FakeProcess()
        with mock.patch("tools.desktop_app.os.name", "nt"), mock.patch(
            "tools.desktop_app.subprocess.run"
        ) as run:
            self.assertTrue(desktop_app.terminate_process_tree(process))

        command = run.call_args.args[0]
        self.assertEqual(command[:4], ["taskkill.exe", "/PID", "1234", "/T"])
        self.assertIn("/F", command)



class AutomaticUpdateTests(unittest.TestCase):
    def test_game_process_detection_matches_the_game_executable(self):
        class Result:
            returncode = 0
            stdout = '"League of Legends.exe","1234","Console","1","123,456 K"\n'
        with mock.patch("tools.desktop_app.os.name", "nt"):
            self.assertTrue(desktop_app.league_game_running(runner=lambda *a, **k: Result()))

    def test_game_process_detection_reports_closed_when_tasklist_succeeds_without_game(self):
        class Result:
            returncode = 0
            stdout = '"LeagueClient.exe","1234","Console","1","10,000 K"\n'
        with mock.patch("tools.desktop_app.os.name", "nt"):
            self.assertFalse(desktop_app.league_game_running(runner=lambda *a, **k: Result()))

    def test_game_process_detection_fails_safe_when_tasklist_fails(self):
        with mock.patch("tools.desktop_app.os.name", "nt"):
            self.assertIsNone(desktop_app.league_game_running(
                runner=mock.Mock(side_effect=OSError("tasklist unavailable"))
            ))

    def test_automatic_update_loop_retries_when_game_status_unknown(self):
        app = desktop_app.DesktopApplication.__new__(desktop_app.DesktopApplication)
        app._quit_event = mock.Mock()
        app._quit_event.wait.side_effect = [False, True]
        app.supervisor = mock.Mock()
        app.debug_run = mock.Mock()
        with mock.patch("tools.desktop_app.league_game_running", return_value=None), \
             mock.patch.object(app, "_perform_update_check") as check:
            app._automatic_update_loop()
        check.assert_not_called()
        app.supervisor.logger.info.assert_called_once()

    def test_tray_source_exposes_debug_run_and_test_feedback(self):
        source = (Path(__file__).resolve().parents[1] / "tools" / "desktop_app.py").read_text(
            encoding="utf-8"
        )
        self.assertIn('pystray.MenuItem("Start Debugging Run"', source)
        self.assertIn('pystray.MenuItem("Record Test Result"', source)
        self.assertIn('pystray.MenuItem("Export Debug Bundle"', source)

    def test_installer_handoff_waits_for_the_game_process_to_exit(self):
        helper = (Path(__file__).resolve().parents[1] / "tools" / "apply_installer_update.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("Get-Process -Name 'League of Legends'", helper)
        self.assertIn("Start-Sleep -Seconds 15", helper)
        self.assertLess(helper.index("Get-Process -Name 'League of Legends'"),
                        helper.index("$installer = Start-Process"))


if __name__ == "__main__":
    unittest.main()
