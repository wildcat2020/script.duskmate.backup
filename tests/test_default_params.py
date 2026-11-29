import sys
import types
import unittest
from pathlib import Path


class DefaultParameterParsingTest(unittest.TestCase):
    def test_execute_addon_combined_query_string_is_parsed(self):
        source = Path(__file__).resolve().parents[1].joinpath("default.py").read_text(encoding="utf-8")
        start = source.index("def get_params():")
        end = source.index("\n\n# the program mode", start)
        namespace = {"sys": types.SimpleNamespace(argv=[]), "urllib": __import__("urllib")}
        namespace["urllib"].parse = __import__("urllib.parse", fromlist=["parse"])
        exec(source[start:end], namespace)

        namespace["sys"].argv = [
            "default.py",
            "?action=backup_cloud&upload_url=https%3A%2F%2Fexample.invalid%2Fput%3Fx%3D1%26y%3D2&key=abc-123&backup_mode=full",
        ]

        self.assertEqual(
            namespace["get_params"](),
            {
                "action": "backup_cloud",
                "upload_url": "https://example.invalid/put?x=1&y=2",
                "key": "abc-123",
                "backup_mode": "full",
            },
        )

    def test_execute_addon_separate_arguments_still_work(self):
        source = Path(__file__).resolve().parents[1].joinpath("default.py").read_text(encoding="utf-8")
        start = source.index("def get_params():")
        end = source.index("\n\n# the program mode", start)
        namespace = {"sys": types.SimpleNamespace(argv=[]), "urllib": __import__("urllib")}
        namespace["urllib"].parse = __import__("urllib.parse", fromlist=["parse"])
        exec(source[start:end], namespace)
        namespace["sys"].argv = ["default.py", "action=restore_cloud", "key=abc%20123"]
        self.assertEqual(namespace["get_params"](), {"action": "restore_cloud", "key": "abc 123"})


if __name__ == "__main__":
    unittest.main()
