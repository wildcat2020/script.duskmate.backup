import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.modules.setdefault('xbmcvfs', types.SimpleNamespace(translatePath=lambda value: value))
from resources.lib.credentials import clear_restored_credentials


class CredentialSanitizerTest(unittest.TestCase):
    def test_clears_all_restored_addon_credentials_but_keeps_configuration(self):
        with tempfile.TemporaryDirectory() as folder:
            managed = Path(folder) / 'script.module.duskmate.sync.trakt'
            unrelated = Path(folder) / 'plugin.video.unrelated'
            managed.mkdir(); unrelated.mkdir()
            managed.joinpath('settings.xml').write_text(
                '<settings><setting id="access_token" value="old"/><setting id="region" value="GR"/></settings>', encoding='utf-8')
            unrelated.joinpath('settings.xml').write_text(
                '<settings><setting id="access_token" value="keep"/></settings>', encoding='utf-8')
            self.assertEqual(clear_restored_credentials(folder), 2)
            self.assertNotIn('value="old"', managed.joinpath('settings.xml').read_text(encoding='utf-8'))
            self.assertIn('value="GR"', managed.joinpath('settings.xml').read_text(encoding='utf-8'))
            self.assertNotIn('value="keep"', unrelated.joinpath('settings.xml').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
