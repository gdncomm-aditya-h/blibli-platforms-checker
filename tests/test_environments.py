import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import helpers
from adit_parity import cli, config, environments


class EnvironmentTests(unittest.TestCase):
    def test_resolve_uatb_defaults(self):
        env = environments.resolve("uatb")
        self.assertEqual(env["web_url"], "https://wwwuatb.gdn-app.com/")
        self.assertEqual(env["ios"]["label"], "UAT B")
        self.assertEqual(env["ios"]["taps"], 3)
        self.assertEqual(env["android"]["label"], "QA")
        self.assertEqual(env["android"]["taps"], 10)
        self.assertIs(env["requires_confirmation"], False)

    def test_production_requires_confirmation(self):
        env = environments.resolve("production")
        self.assertIs(env["requires_confirmation"], True)
        self.assertEqual(env["web_url"], "https://blibli.com/")
        self.assertIn("www.blibli.com", env["traffic_hosts"])

    def test_preprod_labels(self):
        env = environments.resolve("preprod")
        self.assertEqual(env["ios"]["label"], "PRE PROD")
        self.assertEqual(env["android"]["label"], "Pre-Prod")
        self.assertIn("wwwpreprod.gdn-app.com", env["traffic_hosts"])

    def test_case_insensitive(self):
        self.assertEqual(environments.resolve("UATB")["name"], "uatb")

    def test_unknown_lists_valid_names(self):
        with self.assertRaises(environments.UnknownEnvironment) as cm:
            environments.resolve("staging")
        for name in ("production", "preprod", "uatb"):
            self.assertIn(name, str(cm.exception))

    def test_override_merges_one_field(self):
        env = environments.resolve("uatb", {"uatb": {"ios": {"label": "UAT-B"}}})
        self.assertEqual(env["ios"]["label"], "UAT-B")
        self.assertEqual(env["ios"]["taps"], 3)
        self.assertEqual(env["android"]["label"], "QA")

    def test_apply_to_config_sets_web_url_and_environment(self):
        cfg = {"web": {"viewport": "375x812"}}
        out = environments.apply_to_config(cfg, "preprod")
        self.assertEqual(out["web"]["url"], "https://wwwpreprod.gdn-app.com/")
        self.assertEqual(out["web"]["viewport"], "375x812")
        self.assertEqual(out["environment"], "preprod")
        self.assertEqual(cfg, {"web": {"viewport": "375x812"}})

    def test_override_with_passphrase_key_loads(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump({"environments": {"uatb": {"android": {"passphrase": "x"}}}}, f)
        self.addCleanup(os.remove, path)
        config.load_config(path)

    def test_cli_env_prints_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cli.main(["env", "uatb", "--config", "/nonexistent.json"]), 0)
        self.assertEqual(json.loads(buf.getvalue())["name"], "uatb")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["env", "nope"]), 2)


if __name__ == "__main__":
    unittest.main()
