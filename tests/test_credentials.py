import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.modules.setdefault('xbmcvfs', types.SimpleNamespace(translatePath=lambda value: value))
from resources.lib.credentials import clear_restored_credentials, clear_restored_credentials_report


class CredentialSanitizerTest(unittest.TestCase):
    def test_clears_all_restored_addon_credentials_but_keeps_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            managed = Path(folder) / 'script.module.duskmate.sync.trakt'
            unrelated = Path(folder) / 'plugin.video.unrelated'
            managed.mkdir(); unrelated.mkdir()
            player = unrelated / 'players' / 'owner-player.json'
            player.parent.mkdir()
            player_bytes = b'{"plugin":"owner.player","custom":true}\n'
            player.write_bytes(player_bytes)
            managed.joinpath('settings.xml').write_text(
                '<settings><setting id="access_token" value="old"/><setting id="region" value="GR"/></settings>', encoding='utf-8')
            unrelated.joinpath('settings.xml').write_text(
                '<settings><setting id="access_token" value="keep"/></settings>', encoding='utf-8')
            self.assertEqual(clear_restored_credentials(folder), 2)
            self.assertNotIn('value="old"', managed.joinpath('settings.xml').read_text(encoding='utf-8'))
            self.assertIn('value="GR"', managed.joinpath('settings.xml').read_text(encoding='utf-8'))
            self.assertNotIn('value="keep"', unrelated.joinpath('settings.xml').read_text(encoding='utf-8'))
            self.assertEqual(player.read_bytes(), player_bytes)

    def test_unknown_opaque_credential_format_blocks_handover(self):
        with tempfile.TemporaryDirectory() as folder:
            addon = Path(folder) / 'plugin.video.opaque'
            addon.mkdir()
            addon.joinpath('account.db').write_bytes(b'opaque')
            report = clear_restored_credentials_report(folder)
            self.assertFalse(report['clean'])
            self.assertEqual(report['unknown'], ['plugin.video.opaque/account.db'])
            self.assertTrue(addon.joinpath('account.db').exists())


if __name__ == '__main__':
    unittest.main()
