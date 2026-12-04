import io
import json
import os
import re
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout

import helpers
from adit_parity import cli, mocks


class MockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_prepare_copies_body_bytes(self):
        out = mocks.prepare("pdp-recommendations", "preprod", self.tmp)
        src = os.path.join(helpers.ROOT, "mocks", "pdp-recommendations.json")
        with open(src, "rb") as a, open(out["body_path"], "rb") as b:
            self.assertEqual(a.read(), b.read())
        self.assertTrue(out["body_path"].startswith(self.tmp))
        with open(out["body_path"]) as f:
            self.assertEqual(len(json.load(f)["data"]["content"]), 10)
        self.assertEqual((out["method"], out["status"], out["content_type"]), ("POST", 200, "application/json"))

    def test_url_regex_matches_environment_host(self):
        rx = mocks.prepare("pdp-recommendations", "preprod", self.tmp)["url_regex"]
        self.assertTrue(re.fullmatch(rx, "https://wwwpreprod.gdn-app.com/backend/brs-api/recommendations"))
        self.assertFalse(re.fullmatch(rx, "https://wwwpreprodXgdn-app.com/backend/brs-api/recommendations"))
        prod = mocks.prepare("pdp-recommendations", "production", self.tmp)["url_regex"]
        self.assertTrue(re.fullmatch(prod, "https://www.blibli.com/backend/brs-api/recommendations"))

    def test_ssl_hosts_from_environment(self):
        hosts = mocks.prepare("pdp-recommendations", "preprod", self.tmp)["ssl_hosts"]
        self.assertEqual(hosts, ["wwwpreprod.gdn-app.com", "bwa-preprod-gcp.gdn-app.com"])

    def test_unknown_mock_and_missing_body_raise(self):
        with self.assertRaises(mocks.MockError):
            mocks.prepare("nope", "preprod", self.tmp)
        broken = os.path.join(self.tmp, "mocks.json")
        with open(broken, "w") as f:
            json.dump({"x": {"body": "missing.json", "method": "POST", "path": "/p", "status": 200, "source": "s"}}, f)
        with self.assertRaises(mocks.MockError):
            mocks.prepare("x", "preprod", self.tmp, mocks_dir=self.tmp)

    def test_cli_mock_prepare_prints_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["mock-prepare", "pdp-recommendations", "--env", "uatb", "--dest", self.tmp,
                             "--config", "/nonexistent.json"])
        self.assertEqual(code, 0)
        self.assertIn("wwwuatb", json.loads(buf.getvalue())["url_regex"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["mock-prepare", "nope", "--env", "uatb", "--dest", self.tmp]), 2)


if __name__ == "__main__":
    unittest.main()
