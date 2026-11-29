import os
import sys
import tempfile
import types
import unittest
from pathlib import Path


class _Window:
    values = {}

    def setProperty(self, key, value):
        self.values[key] = value

    def getProperty(self, key):
        return self.values.get(key, "")

    def clearProperty(self, key):
        self.values.pop(key, None)


sys.modules.setdefault("xbmc", types.SimpleNamespace(
    LOGWARNING=2, LOGERROR=4, log=lambda *_args: None,
    getInfoLabel=lambda _name: "21.1", getCondVisibility=lambda _name: True,
))
sys.modules.setdefault("xbmcgui", types.SimpleNamespace(Window=lambda _id: _Window()))
sys.modules.setdefault("xbmcvfs", types.SimpleNamespace(translatePath=lambda value: value))

from resources.lib import duskmate_cloud


class DuskmateCloudCryptoTest(unittest.TestCase):
    def setUp(self):
        # Cancellation is process-wide in Kodi. Every operation resets it before
        # starting, and every isolated test must model that boundary too.
        duskmate_cloud._reset_cancel()

    def test_encrypted_archive_round_trip_and_wrong_password_fails_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "source.bin")
            encrypted = os.path.join(folder, "backup.dmkb")
            restored = os.path.join(folder, "restored.bin")
            with open(source, "wb") as stream:
                stream.write((b"Kodi settings and token material\0" * 8192))
            duskmate_cloud._encrypt(source, encrypted, b"correct horse battery staple")
            self.assertNotIn(b"Kodi settings", Path(encrypted).read_bytes())
            duskmate_cloud._decrypt(encrypted, restored, b"correct horse battery staple")
            self.assertEqual(Path(source).read_bytes(), Path(restored).read_bytes())
            with self.assertRaisesRegex(ValueError, "backup_password_or_integrity"):
                duskmate_cloud._decrypt(encrypted, restored, b"wrong password")

    def test_every_mode_excludes_rebuildable_caches_but_keeps_addon_data(self):
        for mode in ("move", "full"):
            _home, exclusions = duskmate_cloud._paths(mode)
            self.assertIn("Thumbnails", exclusions)
            self.assertIn("packages", exclusions)
            self.assertNotIn("userdata", exclusions)

    def test_cloud_transfer_urls_fail_closed_without_https(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = os.path.join(folder, "backup.dmkb")
            Path(archive).write_bytes(b"ciphertext")
            with self.assertRaisesRegex(ValueError, "backup_upload_url_invalid"):
                duskmate_cloud._upload("http://example.invalid/upload", archive)
            with self.assertRaisesRegex(ValueError, "backup_download_url_invalid"):
                duskmate_cloud._download("http://example.invalid/download", archive)
            with self.assertRaisesRegex(ValueError, "backup_completion_url_invalid"):
                duskmate_cloud._complete("http://example.invalid/complete")

    def test_workspace_uses_kodi_writable_temp_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            original = duskmate_cloud.xbmcvfs.translatePath
            duskmate_cloud.xbmcvfs.translatePath = lambda value: folder if value == "special://temp/" else value
            try:
                workspace = duskmate_cloud._temporary_workspace("duskmate-test-")
                self.assertEqual(Path(workspace).parent, Path(folder))
                self.assertTrue(Path(workspace).is_dir())
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original

    def test_cancel_request_interrupts_crypto_and_reports_codes_only_status(self):
        duskmate_cloud._reset_cancel()
        duskmate_cloud.request_cancel("kb_test")
        with self.assertRaisesRegex(InterruptedError, "backup_cancelled"):
            duskmate_cloud._check_cancelled()
        status = _Window.values["Duskmate.Backup.Status"]
        self.assertIn('"state":"cancelling"', status)
        self.assertIn('"operation_id":"kb_test"', status)
        self.assertNotIn("password", status.lower())


if __name__ == "__main__":
    unittest.main()
