import unittest

from resources.lib.arguments import get_params


class DefaultParameterParsingTest(unittest.TestCase):
    def test_execute_addon_combined_query_string_is_parsed(self):
        argv = [
            "default.py",
            "?action=backup_cloud&upload_url=https%3A%2F%2Fexample.invalid%2Fput%3Fx%3D1%26y%3D2&key=abc-123&backup_mode=full",
        ]
        self.assertEqual(
            get_params(argv),
            {
                "action": "backup_cloud",
                "upload_url": "https://example.invalid/put?x=1&y=2",
                "key": "abc-123",
                "backup_mode": "full",
            },
        )

    def test_execute_addon_separate_arguments_still_work(self):
        argv = ["default.py", "action=restore_cloud", "key=abc%20123"]
        self.assertEqual(get_params(argv), {"action": "restore_cloud", "key": "abc 123"})


if __name__ == "__main__":
    unittest.main()
