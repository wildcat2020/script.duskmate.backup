import sys
import types
import unittest
from unittest import mock


class _Settings:
    def getString(self, _name): return ""
    def getBool(self, _name): return False
    def getInt(self, _name): return 0
    def setString(self, _name, _value): return None


class _Addon:
    def getSettings(self): return _Settings()
    def getAddonInfo(self, name): return {"profile": "/profile/", "path": "/addon/", "version": "test"}.get(name, "")
    def getLocalizedString(self, string_id): return "string-%s" % string_id
    def openSettings(self): return None


class _Window:
    values = {}
    def setProperty(self, key, value): self.values[key] = value
    def getProperty(self, key): return self.values.get(key, "")
    def clearProperty(self, key): self.values.pop(key, None)


sys.modules.setdefault("xbmc", types.SimpleNamespace(
    LOGDEBUG=0, LOGWARNING=2, LOGERROR=4,
    log=lambda *_args, **_kwargs: None,
    getRegion=lambda _name: "%H:%M",
    getInfoLabel=lambda _name: "21.1",
    getCondVisibility=lambda _name: True,
    executeJSONRPC=lambda _request: '{"jsonrpc":"2.0","id":1,"result":"OK"}',
))
sys.modules.setdefault("xbmcaddon", types.SimpleNamespace(Addon=lambda _addon_id: _Addon()))
sys.modules.setdefault("xbmcgui", types.SimpleNamespace(
    Dialog=lambda: None,
    Window=lambda _id: _Window(),
    ListItem=lambda label, label2="": types.SimpleNamespace(setArt=lambda _art: None),
))
sys.modules.setdefault("xbmcvfs", types.SimpleNamespace(translatePath=lambda value: value))

# Other test modules intentionally provide only the Kodi attributes they need.
# Extend those shared stubs without replacing their Window state.
xbmc_module = sys.modules["xbmc"]
for name, value in {
    "LOGDEBUG": 0,
    "getRegion": lambda _name: "%H:%M",
}.items():
    if not hasattr(xbmc_module, name):
        setattr(xbmc_module, name, value)
gui_module = sys.modules["xbmcgui"]
if not hasattr(gui_module, "Dialog"):
    gui_module.Dialog = lambda: None
if not hasattr(gui_module, "ListItem"):
    gui_module.ListItem = lambda label, label2="": types.SimpleNamespace(setArt=lambda _art: None)

from resources.lib import advanced_editor


class _Dialog:
    def __init__(self, *, inputs=None, selects=None, browse="", yesno=True):
        self.inputs = list(inputs or [])
        self.selects = list(selects or [])
        self.browse_value = browse
        self.yesno_value = yesno
        self.ok_calls = []

    def input(self, *_args, **_kwargs): return self.inputs.pop(0)
    def yesno(self, *_args, **_kwargs): return self.yesno_value
    def browse(self, *_args, **_kwargs): return self.browse_value
    def select(self, *_args, **_kwargs): return self.selects.pop(0)
    def contextmenu(self, _options): return -1
    def ok(self, *args): self.ok_calls.append(args)


class AdvancedEditorDialogApiTest(unittest.TestCase):
    def setUp(self):
        self.original_vfs = advanced_editor.xbmcvfs
        advanced_editor.xbmcvfs = types.SimpleNamespace(
            translatePath=lambda value: value,
            exists=lambda _value: False,
            copy=lambda _source, _dest: True,
        )

    def tearDown(self):
        advanced_editor.xbmcvfs = self.original_vfs

    def _editor(self, dialog):
        editor = advanced_editor.AdvancedBackupEditor.__new__(advanced_editor.AdvancedBackupEditor)
        editor.dialog = dialog
        return editor

    def assert_current_ok_api(self, dialog):
        self.assertEqual(len(dialog.ok_calls), 1)
        self.assertEqual(len(dialog.ok_calls[0]), 2)
        self.assertIn("\n", dialog.ok_calls[0][1])

    def test_invalid_root_uses_heading_and_single_message(self):
        dialog = _Dialog(inputs=["Set", "/missing"], yesno=True)
        self.assertIsNone(self._editor(dialog).createSet())
        self.assert_current_ok_api(dialog)

    def test_duplicate_rule_uses_heading_and_single_message(self):
        dialog = _Dialog(selects=[0, -1], browse="/root/already")
        backup_set = {"root": "/root/", "dirs": [{"path": "/root/already", "type": "include", "recurse": True}]}
        self._editor(dialog).editSet("Set", backup_set)
        self.assert_current_ok_api(dialog)

    def test_outside_root_uses_heading_and_single_message(self):
        dialog = _Dialog(selects=[0, -1], browse="/outside/")
        self._editor(dialog).editSet("Set", {"root": "/root/", "dirs": []})
        self.assert_current_ok_api(dialog)

    def test_root_details_uses_heading_and_single_message(self):
        dialog = _Dialog(selects=[2, -1])
        self._editor(dialog).editSet("Set", {"root": "/root/", "dirs": []})
        self.assert_current_ok_api(dialog)

    def test_duplicate_set_name_uses_heading_and_single_message(self):
        class _Manager:
            def getSets(self): return ["Existing"]
            def getSet(self, _index): return {"name": "Existing", "set": {"root": "/root/", "dirs": []}}
            def validateSetName(self, _name): return False

        dialog = _Dialog(selects=[0, -1])
        editor = self._editor(dialog)
        editor.createSet = lambda: {"name": "Existing", "root": "/root/"}
        with mock.patch.object(advanced_editor, "BackupSetManager", return_value=_Manager()):
            editor.showMainScreen()
        # The introductory dialog is valid too; the duplicate-name path is the second call.
        self.assertEqual(len(dialog.ok_calls), 2)
        self.assertEqual(len(dialog.ok_calls[1]), 2)
        self.assertIn("\n", dialog.ok_calls[1][1])


if __name__ == "__main__":
    unittest.main()
