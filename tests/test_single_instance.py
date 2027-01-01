import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock
import uuid

from tools import desktop_app, single_instance

ROOT = Path(__file__).resolve().parents[1]
CHILD = """
import sys
from tools.single_instance import InstanceGuard
guard = InstanceGuard(sys.argv[1], names=sys.argv[2:5])
print(guard.acquire(), flush=True)
sys.stdin.readline()
"""


class InstanceGuardTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        prefix = "Local\\LeagueHelperTest-" + uuid.uuid4().hex
        self.names = [prefix + suffix for suffix in ("-m", "-a", "-k")]

    def guard(self):
        guard = single_instance.InstanceGuard(self.folder.name, names=self.names)
        self.addCleanup(guard.close)
        return guard

    def child(self):
        process = subprocess.Popen(
            [sys.executable, "-c", CHILD, self.folder.name, *self.names], cwd=str(ROOT),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.stdin.close)
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.kill)
        return process, process.stdout.readline().strip()

    def test_only_one_process_owns_the_instance_and_a_crash_releases_it(self):
        process, owned = self.child()
        self.assertEqual(owned, "True")
        guard = self.guard()
        self.assertFalse(guard.acquire())
        process.kill()
        process.wait(10)
        self.assertTrue(guard.acquire_within(5))
        self.assertEqual(self.child()[1], "False")

    def test_close_releases_ownership_from_any_thread(self):
        first, second = self.guard(), self.guard()
        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        thread = threading.Thread(target=first.close)
        thread.start()
        thread.join()
        self.assertTrue(second.acquire())

    @unittest.skipUnless(os.name == "nt", "Windows events")
    def test_second_launch_surfaces_the_owner(self):
        owner, second = self.guard(), self.guard()
        surfaced = threading.Event()
        owner.acquire()
        owner.listen(surfaced.set)
        self.assertTrue(second.activate_existing(timeout=5))
        self.assertTrue(surfaced.wait(5))

    @unittest.skipUnless(os.name == "nt", "Windows events")
    def test_hung_owner_is_detected(self):
        owner, second = self.guard(), self.guard()
        owner.acquire()  # never listens, like a frozen process
        self.assertFalse(second.activate_existing(timeout=0.3))


class ClaimTests(unittest.TestCase):
    def claim(self, acquired, responds=True, answer=6, owner=77, image=None, leftovers=(), frozen=False):
        guard, ask, stop = mock.Mock(), mock.Mock(return_value=answer), mock.Mock()
        guard.acquire.return_value = acquired
        guard.activate_existing.return_value = responds
        guard.owner_pid.return_value = owner
        guard.acquire_within.return_value = True
        with mock.patch.object(sys, "frozen", frozen, create=True):
            result = desktop_app.claim_single_instance(
                guard, mock.Mock(), ask=ask, older=lambda name: list(leftovers), stop=stop,
                process_info=lambda pid: (image or sys.executable, 1), leftover_wait=0)
        return result, ask, stop, guard

    def test_healthy_owner_makes_the_second_launch_exit_quietly(self):
        result, ask, stop, _ = self.claim(acquired=False)
        self.assertFalse(result)
        ask.assert_not_called()
        stop.assert_not_called()

    def test_hung_owner_is_closed_only_with_consent(self):
        result, _, stop, _ = self.claim(acquired=False, responds=False, answer=7)
        self.assertFalse(result)
        stop.assert_not_called()
        result, _, stop, _ = self.claim(acquired=False, responds=False, answer=6)
        self.assertTrue(result)
        self.assertEqual(stop.call_args.args[0], [77])

    def test_reused_pid_of_another_program_is_never_closed(self):
        result, _, stop, _ = self.claim(acquired=False, responds=False, image=r"C:\\other\\game.exe")
        self.assertFalse(result)
        stop.assert_not_called()

    def test_old_version_without_a_lock_is_detected(self):
        result, _, stop, _ = self.claim(acquired=True, leftovers=[18504], frozen=True)
        self.assertTrue(result)
        self.assertEqual(stop.call_args.args[0], [18504])
        result, _, stop, guard = self.claim(acquired=True, leftovers=[18504], frozen=True, answer=7)
        self.assertFalse(result)
        stop.assert_not_called()
        guard.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
