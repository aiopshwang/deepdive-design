# -*- coding: utf-8 -*-
"""The installer, the plugin manifests, and the skill text: what it promises exists."""
import importlib.util
import json
import os
import re
import shutil
import tempfile
import unittest

from helpers import ROOT, SKILL

spec = importlib.util.spec_from_file_location("design_install", os.path.join(ROOT, "install.py"))
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="design-home-")
        self.env = {"HOME": self.home, "CLAUDE_CONFIG_DIR": os.path.join(self.home, "claude"), "CODEX_HOME": os.path.join(self.home, "codex")}
        os.makedirs(self.env["CLAUDE_CONFIG_DIR"])
        os.makedirs(self.env["CODEX_HOME"])
        self.lines = []

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def run_it(self, *args):
        self.lines = []
        return install.main(list(args), env=self.env, out=self.lines.append)

    def test_install_check_uninstall(self):
        self.assertEqual(self.run_it(), 0, self.lines)
        for base in (self.env["CLAUDE_CONFIG_DIR"], self.env["CODEX_HOME"]):
            dst = os.path.join(base, "skills", "design")
            self.assertTrue(os.path.isfile(os.path.join(dst, "SKILL.md")))
            self.assertTrue(os.path.islink(os.path.join(dst, "scripts")))
            self.assertFalse(os.path.exists(os.path.join(dst, "evals")))
        self.assertEqual(self.run_it("--check"), 0)
        self.assertTrue(any("deepdive 없음" in l for l in self.lines), self.lines)
        self.assertEqual(self.run_it("--uninstall"), 0)
        self.assertFalse(os.path.exists(os.path.join(self.env["CODEX_HOME"], "skills", "design")))

    def test_someone_elses_folder_is_left_alone(self):
        other = os.path.join(self.env["CODEX_HOME"], "skills", "design")
        os.makedirs(other)
        with open(os.path.join(other, "SKILL.md"), "w") as f:
            f.write("mine")
        self.assertEqual(self.run_it(), 1)
        self.assertEqual(read(other, "SKILL.md"), "mine")
        self.assertEqual(self.run_it("--uninstall"), 1)
        self.assertTrue(os.path.exists(other))

    def test_project_install(self):
        project = os.path.join(self.home, "proj")
        os.makedirs(project)
        try:
            os.makedirs(os.path.join(project, ".claude"))
        except PermissionError:
            self.skipTest("this sandbox does not allow creating a folder named .claude")
        self.assertEqual(self.run_it("--project", project, "--copy"), 0, self.lines)
        self.assertTrue(os.path.isfile(os.path.join(project, ".claude", "skills", "design", "SKILL.md")))
        self.assertTrue(os.path.isfile(os.path.join(project, ".agents", "skills", "design", "scripts", "design.py")))


class SkillTextTest(unittest.TestCase):
    def setUp(self):
        self.text = read(SKILL, "SKILL.md")
        self.front = self.text.split("---", 2)[1]

    def test_frontmatter(self):
        self.assertRegex(self.front, r"(?m)^name: design$")
        description = re.search(r'(?m)^description: "(.*)"$', self.front).group(1)
        self.assertLessEqual(len(description), 1024, len(description))  # the Agent Skills limit
        for word in ("시안", "퍼블리싱", "발표", "land-book", "slides.wiki", "deepdive"):
            self.assertIn(word, description)

    def test_every_linked_reference_exists(self):
        for target in re.findall(r"\]\((references/[^)]+)\)", self.text):
            self.assertTrue(os.path.isfile(os.path.join(SKILL, target)), target)

    def test_every_command_named_in_the_skill_exists(self):
        from designkit import cli
        parser = cli.build_parser()
        commands = set(parser._subparsers._group_actions[0].choices)
        named = set(re.findall(r"design\.py (\w+)", self.text)) | set(re.findall(r"\| `(\w+)[ `]", self.text))
        named -= {"python3"}
        missing = sorted(n for n in named if n not in commands)
        self.assertFalse(missing, missing)

    def test_the_owners_corrections_are_rules(self):
        # Recorded corrections from an earlier design job (deepdive replays, case 1).
        for phrase in ("카드 · 썸네일 · 미리보기는 훑음이다", "배치와 부품", "고를 때 라이선스로 거르지 않는다", "시안끼리 배치가 다르다", "원래 크기"):
            self.assertIn(phrase, self.text)

    def test_the_ledger_tool_is_deepdives(self):
        mine = read(SKILL, "scripts", "ledger.py")
        theirs = os.path.join(os.path.dirname(ROOT), "deepdive-skill", "skills", "deepdive", "scripts", "ledger.py")
        if not os.path.isfile(theirs):
            self.skipTest("deepdive-skill is not next to this repository")
        self.assertEqual(mine, read(theirs), "scripts/ledger.py must stay an identical copy of deepdive's")

    def test_manifests(self):
        plugin = json.loads(read(ROOT, ".claude-plugin", "plugin.json"))
        market = json.loads(read(ROOT, ".claude-plugin", "marketplace.json"))
        self.assertEqual(plugin["skills"], ["./skills/design"])
        self.assertEqual(market["plugins"][0]["name"], plugin["name"])
        version = re.search(r'version: "([\d.]+)"', self.front).group(1)
        self.assertEqual(plugin["version"], version)
        self.assertEqual(market["plugins"][0]["version"], version)
        self.assertIn("display_name", read(SKILL, "agents", "openai.yaml"))

    def test_galleries_list_matches_the_owners_list(self):
        listed = json.loads(read(SKILL, "assets", "galleries.json"))["galleries"]
        self.assertEqual(len(listed), 11)
        owners = os.path.join(ROOT, "read.md")
        if os.path.isfile(owners):
            hosts = set(re.sub(r"^www\.", "", re.match(r"https?://([^/]+)", u).group(1)) for u in re.findall(r"\((https?://[^)?]+)", read(owners)))
            mine = set(re.sub(r"^www\.", "", re.match(r"https?://([^/]+)", g["url"]).group(1)) for g in listed)
            self.assertEqual(hosts, mine)


if __name__ == "__main__":
    unittest.main()
