import json
import os
import tempfile
import unittest

import helpers
from adit_parity import config


class ConfigTests(unittest.TestCase):
    def _write(self, obj):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(obj, f)
        self.addCleanup(os.remove, path)
        return path

    def test_password_key_rejected_nested(self):
        with self.assertRaises(config.ConfigError):
            config.load_config(self._write({"ios": {"Password": "x"}}))

    def test_example_config_loads(self):
        cfg = config.load_config(os.path.join(helpers.ROOT, "config.example.json"))
        self.assertIn("web", cfg)
        self.assertEqual(cfg["web"]["viewport"], "375x812")

    def test_example_config_mweb_and_language(self):
        cfg = config.load_config(os.path.join(helpers.ROOT, "config.example.json"))
        self.assertEqual(cfg["language"], "id")
        self.assertEqual(cfg["web"]["viewport"], "375x812")
        self.assertIn("Mobile", cfg["web"]["user_agent"])


if __name__ == "__main__":
    unittest.main()
