import os
import re
import unittest

import helpers
from adit_parity import cli

SKILL = os.path.join(helpers.ROOT, "SKILL.md")
DEFAULTS = os.path.join(helpers.ROOT, "defaults", "allowed_differences.md")


def read(path):
    with open(path) as f:
        return f.read()


class SkillTests(unittest.TestCase):
    def test_frontmatter_name_and_description(self):
        text = read(SKILL)
        self.assertTrue(text.startswith("---\n"))
        front = text.split("---")[1]
        self.assertIn("name: adit-qa-feature-parity", front)
        self.assertTrue(re.search(r"description: \S", front))

    def test_every_script_path_mentioned_exists(self):
        paths = set(re.findall(r"scripts/[A-Za-z0-9_./-]*[A-Za-z0-9_]\.py", read(SKILL)))
        self.assertTrue(paths)
        for p in paths:
            self.assertTrue(os.path.exists(os.path.join(helpers.ROOT, p)), p)

    def test_every_run_py_subcommand_exists(self):
        subs = set(re.findall(r"run\.py (\w[\w-]*)", read(SKILL)))
        self.assertTrue(subs)
        for sub in subs:
            with self.assertRaises(SystemExit) as cm:
                cli.main([sub, "--help"])
            self.assertEqual(cm.exception.code, 0, sub)

    def test_both_skills_are_valid_and_their_commands_exist(self):
        for folder, name in (("platform-correctness", "adit-platform-correctness"), ("platform-compare", "adit-platform-compare")):
            self.check_skill(folder, name)

    def check_skill(self, folder, name):
        path = os.path.join(helpers.ROOT, "skills", folder, "SKILL.md")
        text = read(path)
        self.assertIn(f"name: {name}", text.split("---")[1])
        for sub in set(re.findall(r"run\.py (\w[\w-]*)", text)):
            with self.assertRaises(SystemExit) as cm:
                cli.main([sub, "--help"])
            self.assertEqual(cm.exception.code, 0, sub)
        for doc in re.findall(r"`(docs/[\w./-]+)`", text):
            self.assertTrue(os.path.exists(os.path.join(helpers.ROOT, doc)), doc)

    def test_defaults_file_lists_platform_conventions(self):
        text = read(DEFAULTS).lower()
        for item in ("back button", "picker", "status bar", "keyboard", "permission prompt"):
            self.assertIn(item, text)


if __name__ == "__main__":
    unittest.main()
