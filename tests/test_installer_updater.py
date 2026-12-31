import json
from pathlib import Path
import tempfile
import unittest

from tools import installer_updater


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, _limit=-1):
        return self.data


class InstallerUpdaterTests(unittest.TestCase):
    def test_version_key_orders_releases(self):
        self.assertGreater(installer_updater.version_key("1.2.0"), installer_updater.version_key("1.1.9"))
        self.assertIsNone(installer_updater.version_key("not-a-version"))

    def test_release_check_requires_newer_release_and_checksum(self):
        payload = {
            "tag_name": "v1.0.2",
            "draft": False,
            "prerelease": False,
            "assets": [{
                "name": "LeagueHelper-Setup-1.0.2.exe",
                "browser_download_url": "https://github.com/leaguebuilderguy/LeagueHelper/releases/download/v1.0.2/LeagueHelper-Setup-1.0.2.exe",
                "digest": "sha256:" + ("a" * 64),
                "size": 123,
            }],
        }
        opener = lambda *_args, **_kwargs: FakeResponse(json.dumps(payload).encode())
        result = installer_updater.fetch_latest_release("1.0.1", opener=opener)
        self.assertEqual(result["status"], "update_available")
        self.assertEqual(result["latest"], "1.0.2")
        self.assertEqual(installer_updater.fetch_latest_release("1.0.2", opener=opener)["status"], "up_to_date")

    def test_release_without_digest_is_rejected(self):
        payload = {
            "tag_name": "v1.0.2", "draft": False, "prerelease": False,
            "assets": [{
                "name": "LeagueHelper-Setup-1.0.2.exe",
                "browser_download_url": "https://github.com/leaguebuilderguy/LeagueHelper/releases/download/v1.0.2/LeagueHelper-Setup-1.0.2.exe",
            }],
        }
        opener = lambda *_args, **_kwargs: FakeResponse(json.dumps(payload).encode())
        self.assertEqual(
            installer_updater.fetch_latest_release("1.0.1", opener=opener)["status"],
            "missing_checksum",
        )

    def test_download_verifies_digest_before_writing(self):
        payload = b"test installer bytes"
        import hashlib
        release = {
            "status": "update_available",
            "name": "LeagueHelper-Setup-1.0.2.exe",
            "url": "https://github.com/leaguebuilderguy/LeagueHelper/releases/download/v1.0.2/installer.exe",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
        }
        with tempfile.TemporaryDirectory() as folder:
            opener = lambda *_args, **_kwargs: FakeResponse(payload)
            result = installer_updater.download_verified_installer(release, folder, opener=opener)
            self.assertTrue(result["ok"])
            self.assertEqual(Path(result["path"]).read_bytes(), payload)
            release["sha256"] = "0" * 64
            failed = installer_updater.download_verified_installer(release, folder, opener=opener)
            self.assertFalse(failed["ok"])


if __name__ == "__main__":
    unittest.main()
