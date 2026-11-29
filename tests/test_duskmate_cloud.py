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
    executeJSONRPC=lambda _request: '{"jsonrpc":"2.0","id":1,"result":"OK"}',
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

    def test_tmdbhelper_players_and_default_setting_are_explicit_and_hash_verified(self):
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as destination, tempfile.TemporaryDirectory() as work:
            player = Path(source, "userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json")
            settings = Path(source, "userdata/addon_data/plugin.video.themoviedb.helper/settings.xml")
            player.parent.mkdir(parents=True)
            player.write_text('{"plugin":"plugin.video.duskmate"}', encoding="utf-8")
            settings.write_text('<settings><setting id="default_player">duskmate</setting></settings>', encoding="utf-8")
            archive = str(Path(work, "backup.zip"))
            original = duskmate_cloud.xbmcvfs.translatePath
            try:
                duskmate_cloud.xbmcvfs.translatePath = lambda value: source if value == "special://home/" else value
                manifest = duskmate_cloud._safe_archive("full", archive)
                self.assertIn("userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json", manifest["player_state"])
                self.assertIn("userdata/addon_data/plugin.video.themoviedb.helper/settings.xml", manifest["player_state"])
                with __import__('zipfile').ZipFile(archive) as saved:
                    self.assertIn("payload/userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json", saved.namelist())

                marker_folder = str(Path(destination, "userdata/addon_data/script.duskmate.backup"))
                duskmate_cloud.xbmcvfs.translatePath = lambda value: destination if value == "special://home/" else (marker_folder if value.startswith("special://profile/addon_data/script.duskmate.backup") else value)
                restored = duskmate_cloud._restore_archive_with_stopped_players(archive)
                self.assertEqual(restored["player_state"], manifest["player_state"])
                self.assertEqual(Path(destination, "userdata/addon_data/plugin.video.themoviedb.helper/settings.xml").read_text(encoding="utf-8"), settings.read_text(encoding="utf-8"))
                self.assertTrue(duskmate_cloud.resume_restored_player_addons())
                self.assertFalse(Path(marker_folder, duskmate_cloud.PLAYER_RESTORE_MARKER).exists())
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original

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

    def test_download_identifies_the_duskmate_client_to_cloudflare(self):
        original_urlopen = duskmate_cloud.urllib.request.urlopen
        captured = []

        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, _size=-1): return b""

        try:
            def open_request(request, timeout):
                captured.append((request, timeout))
                return Response()
            duskmate_cloud.urllib.request.urlopen = open_request
            with tempfile.TemporaryDirectory() as folder:
                duskmate_cloud._download(
                    "https://api-staging.duskmate.tv/v1/kodi-backups/download/testtoken",
                    os.path.join(folder, "backup.dmkb"),
                )
        finally:
            duskmate_cloud.urllib.request.urlopen = original_urlopen

        self.assertEqual(captured[0][0].get_header("User-agent"), "DuskmateKodiBackup/1")
        self.assertEqual(captured[0][1], 120)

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

    def test_restore_reports_safe_stage_specific_failure(self):
        original_download = duskmate_cloud._download
        original_status = duskmate_cloud._set_status
        original_workspace = duskmate_cloud._temporary_workspace
        statuses = []
        try:
            def fail_download(_url, _destination):
                raise OSError("private detail")

            duskmate_cloud._download = fail_download
            duskmate_cloud._set_status = statuses.append
            duskmate_cloud._temporary_workspace = lambda _prefix: tempfile.mkdtemp()
            with self.assertRaises(OSError):
                duskmate_cloud.restore_cloud("https://example.invalid/backup", "cGFzc3dvcmQ", operation_id="restore-42")
        finally:
            duskmate_cloud._download = original_download
            duskmate_cloud._set_status = original_status
            duskmate_cloud._temporary_workspace = original_workspace

        self.assertEqual(statuses[-1]["stage"], "download")
        self.assertEqual(statuses[-1]["code"], "restore_download_failed")
        self.assertEqual(statuses[-1]["operation_id"], "restore-42")
        self.assertNotIn("private detail", str(statuses[-1]))

    def test_restore_reports_safe_http_status_without_url_or_secret(self):
        original_download = duskmate_cloud._download
        original_status = duskmate_cloud._set_status
        original_workspace = duskmate_cloud._temporary_workspace
        statuses = []

        class SafeHttpError(OSError):
            code = 410

        try:
            duskmate_cloud._download = lambda _url, _destination: (_ for _ in ()).throw(
                SafeHttpError("https://secret.example/download/token")
            )
            duskmate_cloud._set_status = statuses.append
            duskmate_cloud._temporary_workspace = lambda _prefix: tempfile.mkdtemp()
            with self.assertRaises(SafeHttpError):
                duskmate_cloud.restore_cloud("https://secret.example/download/token", "cGFzc3dvcmQ")
        finally:
            duskmate_cloud._download = original_download
            duskmate_cloud._set_status = original_status
            duskmate_cloud._temporary_workspace = original_workspace

        self.assertEqual(statuses[-1]["code"], "restore_download_http_410")
        self.assertNotIn("secret.example", str(statuses[-1]))


if __name__ == "__main__":
    unittest.main()
