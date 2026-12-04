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


class _Dialog:
    answer = True

    def yesno(self, *_args, **_kwargs):
        return self.answer


sys.modules.setdefault("xbmc", types.SimpleNamespace(
    LOGWARNING=2, LOGERROR=4, log=lambda *_args: None,
    getInfoLabel=lambda _name: "21.1", getCondVisibility=lambda _name: True,
    executeJSONRPC=lambda _request: '{"jsonrpc":"2.0","id":1,"result":"OK"}',
))
sys.modules.setdefault("xbmcgui", types.SimpleNamespace(Window=lambda _id: _Window(), Dialog=lambda: _Dialog()))
sys.modules.setdefault("xbmcvfs", types.SimpleNamespace(translatePath=lambda value: value))

from resources.lib import duskmate_cloud


class DuskmateCloudCryptoTest(unittest.TestCase):
    def setUp(self):
        # Cancellation is process-wide in Kodi. Every operation resets it before
        # starting, and every isolated test must model that boundary too.
        duskmate_cloud._reset_cancel()
        _Dialog.answer = True

    def test_kodi_owned_file_reads_and_official_installs_require_confirmation(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "userdata/sources.xml")
            source.parent.mkdir(parents=True)
            source.write_text(
                '<sources><files><source><name>Example</name><path>https://repo.example/</path></source></files></sources>',
                encoding="utf-8",
            )
            _Dialog.answer = False
            self.assertEqual(duskmate_cloud._repository_sources(folder), [])
            _Dialog.answer = True
            self.assertEqual(duskmate_cloud._repository_sources(folder)[0]["address"], "https://repo.example/")

        original_rpc = duskmate_cloud.xbmc.executeJSONRPC
        original_builtin = getattr(duskmate_cloud.xbmc, "executebuiltin", None)
        calls = []
        try:
            duskmate_cloud.xbmc.executeJSONRPC = lambda _request: json.dumps({
                "jsonrpc": "2.0", "id": 1, "result": {"addons": []},
            })
            duskmate_cloud.xbmc.executebuiltin = calls.append
            manifest = {"addons": [{"id": "plugin.video.example", "source": "official"}]}
            _Dialog.answer = False
            self.assertEqual(duskmate_cloud._request_official_installs(manifest), [])
            self.assertEqual(calls, [])
            _Dialog.answer = True
            self.assertEqual(duskmate_cloud._request_official_installs(manifest), ["plugin.video.example"])
            self.assertEqual(calls, ["InstallAddon(plugin.video.example)"])
        finally:
            duskmate_cloud.xbmc.executeJSONRPC = original_rpc
            if original_builtin is None:
                delattr(duskmate_cloud.xbmc, "executebuiltin")
            else:
                duskmate_cloud.xbmc.executebuiltin = original_builtin

    def test_current_hardware_settings_are_read_only_after_confirmation(self):
        import json
        import zipfile
        with tempfile.TemporaryDirectory() as folder:
            guisettings = Path(folder, "userdata/guisettings.xml")
            guisettings.parent.mkdir(parents=True)
            guisettings.write_text(
                '<settings><setting id="audiooutput.passthrough" value="false"/></settings>',
                encoding="utf-8",
            )
            archive = Path(folder, "backup.zip")
            with zipfile.ZipFile(archive, "w") as saved:
                saved.writestr("duskmate-manifest.json", json.dumps({"addons": []}))
            original_path = duskmate_cloud.xbmcvfs.translatePath
            original_extract = duskmate_cloud._extract_checked
            reads = []
            try:
                marker_folder = str(Path(folder, "userdata/addon_data/script.duskmate.backup"))
                duskmate_cloud.xbmcvfs.translatePath = lambda value: (
                    folder if value == "special://home/" else
                    marker_folder if value.startswith("special://profile/addon_data/script.duskmate.backup") else value
                )
                duskmate_cloud._extract_checked = lambda _archive: {"addons": []}
                original_hardware = duskmate_cloud._hardware_settings
                duskmate_cloud._hardware_settings = lambda path: reads.append(path) or {}
                _Dialog.answer = False
                duskmate_cloud._restore_archive_with_stopped_addons(str(archive))
                self.assertEqual(reads, [])
                _Dialog.answer = True
                duskmate_cloud._restore_archive_with_stopped_addons(str(archive))
                self.assertEqual(reads, [str(guisettings)])
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original_path
                duskmate_cloud._extract_checked = original_extract
                duskmate_cloud._hardware_settings = original_hardware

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

    def test_user_addon_configuration_is_restored_byte_identical_without_player_special_case(self):
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as destination, tempfile.TemporaryDirectory() as work:
            player = Path(source, "userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json")
            settings = Path(source, "userdata/addon_data/plugin.video.themoviedb.helper/settings.xml")
            player.parent.mkdir(parents=True)
            player_bytes = b'{"plugin":"user.installed.player","custom":true}\n'
            player.write_bytes(player_bytes)
            settings.write_text('<settings><setting id="default_player">duskmate</setting></settings>', encoding="utf-8")
            archive = str(Path(work, "backup.zip"))
            original = duskmate_cloud.xbmcvfs.translatePath
            original_rpc = duskmate_cloud.xbmc.executeJSONRPC
            try:
                duskmate_cloud.xbmcvfs.translatePath = lambda value: source if value == "special://home/" else value
                manifest = duskmate_cloud._safe_archive("full", archive)
                self.assertIn("userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json", manifest["configuration_state"])
                self.assertIn("userdata/addon_data/plugin.video.themoviedb.helper/settings.xml", manifest["configuration_state"])
                with __import__('zipfile').ZipFile(archive) as saved:
                    self.assertIn("payload/userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json", saved.namelist())

                marker_folder = str(Path(destination, "userdata/addon_data/script.duskmate.backup"))
                duskmate_cloud.xbmcvfs.translatePath = lambda value: destination if value == "special://home/" else (marker_folder if value.startswith("special://profile/addon_data/script.duskmate.backup") else value)
                import json
                duskmate_cloud.xbmc.executeJSONRPC = lambda _request: json.dumps({
                    "jsonrpc": "2.0", "id": 1, "result": {"addons": [
                        {"addonid": "plugin.video.themoviedb.helper", "version": "6.0"},
                        {"addonid": "plugin.video.duskmate", "version": "1.0"},
                    ]},
                })
                restored = duskmate_cloud._restore_archive_with_stopped_addons(archive)
                self.assertEqual(restored["configuration_state"], manifest["configuration_state"])
                self.assertEqual(
                    Path(destination, "userdata/addon_data/plugin.video.themoviedb.helper/players/duskmate.json").read_bytes(),
                    player_bytes,
                )
                import xml.etree.ElementTree as ET
                restored_setting = ET.parse(Path(destination, "userdata/addon_data/plugin.video.themoviedb.helper/settings.xml")).getroot().find("setting")
                self.assertEqual(restored_setting.get("id"), "default_player")
                self.assertEqual(restored_setting.text, "duskmate")
                self.assertTrue(duskmate_cloud.resume_restored_addons())
                self.assertFalse(Path(marker_folder, duskmate_cloud.CONFIG_RESTORE_MARKER).exists())
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original
                duskmate_cloud.xbmc.executeJSONRPC = original_rpc

    def test_household_seed_carries_the_neutral_app_configuration_inside_the_encrypted_archive(self):
        import base64
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as work:
            Path(source, "userdata").mkdir()
            Path(source, "userdata/guisettings.xml").write_text("<settings/>", encoding="utf-8")
            archive = str(Path(work, "seed.zip"))
            payload = b'{"format":"duskmate-household-seed","tokens":"excluded"}'
            encoded = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
            original = duskmate_cloud.xbmcvfs.translatePath
            try:
                duskmate_cloud.xbmcvfs.translatePath = lambda value: source if value == "special://home/" else value
                manifest = duskmate_cloud._safe_archive("full", archive, encoded)
                self.assertEqual(manifest["app_configuration"], "included")
                self.assertEqual(base64.urlsafe_b64decode(duskmate_cloud._app_configuration(archive) + "==="), payload)
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original

    def test_logins_are_excluded_unless_explicitly_selected(self):
        import zipfile
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as work:
            addon_data = Path(source, "userdata/addon_data/plugin.example")
            addon_data.mkdir(parents=True)
            Path(addon_data, "settings.xml").write_text(
                '<settings><setting id="layout" value="grid"/><setting id="access_token" value="secret"/></settings>',
                encoding="utf-8",
            )
            Path(addon_data, "state.db").write_bytes(b"opaque-secret-store")
            archive = str(Path(work, "without-logins.zip"))
            original = duskmate_cloud.xbmcvfs.translatePath
            try:
                duskmate_cloud.xbmcvfs.translatePath = lambda value: source if value == "special://home/" else value
                manifest = duskmate_cloud._safe_archive("full", archive, include_addons=True, include_logins=False)
                with zipfile.ZipFile(archive) as saved:
                    settings = saved.read("payload/userdata/addon_data/plugin.example/settings.xml").decode("utf-8")
                    self.assertIn('value="grid"', settings)
                    self.assertNotIn('value="secret"', settings)
                    self.assertNotIn("payload/userdata/addon_data/plugin.example/state.db", saved.namelist())
                self.assertIn("userdata/addon_data/plugin.example/state.db", manifest["credential_files_excluded"])
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original

    def test_addon_packages_are_never_stored_and_manifest_records_origin(self):
        import json
        import zipfile
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as work:
            package = Path(source, "addons/plugin.video.example/default.py")
            package.parent.mkdir(parents=True)
            package.write_text("raise RuntimeError('must never be redistributed')", encoding="utf-8")
            settings = Path(source, "userdata/addon_data/plugin.video.example/settings.xml")
            settings.parent.mkdir(parents=True)
            settings.write_text('<settings><setting id="layout" value="grid"/></settings>', encoding="utf-8")
            Path(source, "userdata/sources.xml").write_text(
                '<sources><files><source><name>Example</name><path>https://repo.example/</path></source></files></sources>',
                encoding="utf-8",
            )
            archive = str(Path(work, "seed.zip"))
            original_path = duskmate_cloud.xbmcvfs.translatePath
            original_rpc = duskmate_cloud.xbmc.executeJSONRPC
            try:
                duskmate_cloud.xbmcvfs.translatePath = lambda value: source if value == "special://home/" else value
                duskmate_cloud.xbmc.executeJSONRPC = lambda _request: json.dumps({
                    "jsonrpc": "2.0", "id": 1, "result": {"addons": [{
                        "addonid": "plugin.video.example", "version": "2.4.0", "enabled": True,
                        "installed": True, "origin": "repository.example", "path": "special://home/addons/plugin.video.example/",
                    }]},
                })
                manifest = duskmate_cloud._safe_archive("full", archive, include_addons=True)
                with zipfile.ZipFile(archive) as saved:
                    self.assertFalse(any(name.startswith("payload/addons/") for name in saved.namelist()))
                    self.assertIn("payload/userdata/addon_data/plugin.video.example/settings.xml", saved.namelist())
                self.assertEqual(manifest["addon_packages"], "excluded")
                self.assertEqual(manifest["addons"][0]["source"], "repository")
                self.assertEqual(manifest["addons"][0]["version"], "2.4.0")
                self.assertEqual(manifest["repository_sources"][0]["address"], "https://repo.example/")
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original_path
                duskmate_cloud.xbmc.executeJSONRPC = original_rpc

    def test_missing_addon_settings_are_staged_until_addon_is_installed(self):
        import json
        import zipfile
        with tempfile.TemporaryDirectory() as source, tempfile.TemporaryDirectory() as destination, tempfile.TemporaryDirectory() as work:
            archive = str(Path(work, "seed.zip"))
            manifest = duskmate_cloud._manifest("full")
            manifest.update({"addons": [{"id": "plugin.video.ziponly", "version": "1.0", "source": "zip"}]})
            with zipfile.ZipFile(archive, "w") as saved:
                saved.writestr("duskmate-manifest.json", json.dumps(manifest))
                saved.writestr("payload/userdata/addon_data/plugin.video.ziponly/settings.xml", "<settings/>")
            original_path = duskmate_cloud.xbmcvfs.translatePath
            original_rpc = duskmate_cloud.xbmc.executeJSONRPC
            try:
                addon_data = str(Path(destination, "userdata/addon_data/script.duskmate.backup"))
                duskmate_cloud.xbmcvfs.translatePath = lambda value: (
                    destination if value == "special://home/" else
                    addon_data if value.startswith("special://profile/addon_data/script.duskmate.backup") else value
                )
                installed = set()
                def rpc(_request):
                    return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"addons": [
                        {"addonid": addon_id, "version": "1.0"} for addon_id in installed
                    ]}})
                duskmate_cloud.xbmc.executeJSONRPC = rpc
                restored = duskmate_cloud._extract_checked(archive)
                self.assertEqual(restored["restore_summary"]["manual_zip_install"], ["plugin.video.ziponly"])
                self.assertFalse(Path(destination, "userdata/addon_data/plugin.video.ziponly/settings.xml").exists())
                installed.add("plugin.video.ziponly")
                result = duskmate_cloud.resume_pending_addon_settings()
                self.assertEqual(result["applied"], ["plugin.video.ziponly"])
                self.assertTrue(Path(destination, "userdata/addon_data/plugin.video.ziponly/settings.xml").exists())
            finally:
                duskmate_cloud.xbmcvfs.translatePath = original_path
                duskmate_cloud.xbmc.executeJSONRPC = original_rpc

    def test_destination_hardware_settings_can_be_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "guisettings.xml")
            path.write_text(
                '<settings><setting id="audiooutput.passthrough" value="false"/>'
                '<setting id="videoscreen.resolution">destination</setting>'
                '<setting id="locale.language">Greek</setting></settings>', encoding="utf-8",
            )
            captured = duskmate_cloud._hardware_settings(str(path))
            path.write_text(
                '<settings><setting id="audiooutput.passthrough" value="true"/>'
                '<setting id="videoscreen.resolution">source</setting>'
                '<setting id="locale.language">English</setting></settings>', encoding="utf-8",
            )
            self.assertEqual(duskmate_cloud._restore_hardware_settings(str(path), captured), 2)
            root = __import__('xml.etree.ElementTree', fromlist=['ElementTree']).parse(path).getroot()
            settings = {node.get('id'): (node.get('value') or node.text) for node in root.iter('setting')}
            self.assertEqual(settings['audiooutput.passthrough'], 'false')
            self.assertEqual(settings['videoscreen.resolution'], 'destination')
            self.assertEqual(settings['locale.language'], 'English')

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
                    "https://example.invalid/v1/kodi-backups/download/testtoken",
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
