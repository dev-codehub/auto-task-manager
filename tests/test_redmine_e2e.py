"""The Redmine CLIs exactly as people run them: the executable scripts in
scripts/, as subprocesses, talking over HTTP to the in-memory Redmine, using
the template files the README points at. The other tests call the Python
functions in-process; these catch what only shows when the real entry points
run (a lost executable bit, a broken import path after a move, a template that
no longer matches the file format)."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest

from tests.fake_redmine import demo_fake

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
KEY = "E2E-SECRET-KEY-9c1d"


def _plugin_version() -> str:
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["version"]


class RedmineEndToEnd(unittest.TestCase):
    def setUp(self):
        self.fake = demo_fake(key=KEY).start()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.home = os.path.join(self.dir, "home")  # no credentials file in here
        os.makedirs(self.home)
        self.project = os.path.join(self.dir, "project with spaces")
        os.makedirs(self.project)
        self.write_json(".redmine.json", {"url": self.fake.url, "project": "demo",
                                          "text_format": "markdown"})

    def tearDown(self):
        self.fake.stop()
        self.tmp.cleanup()

    def write_json(self, name, doc):
        path = os.path.join(self.project, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        return path

    def example(self, name, **changes):
        """A shipped template, with only the placeholders filled in."""
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            doc = json.load(f)
        doc.update(changes)
        return self.write_json(name, doc)

    def run_cli(self, script, *args, key=KEY):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": self.home}
        if key is not None:
            env["REDMINE_API_KEY"] = key
        proc = subprocess.run([os.path.join(SCRIPTS, script), *args], cwd=self.project,
                              env=env, capture_output=True, text=True, timeout=60)
        return proc.returncode, proc.stdout, proc.stderr

    def writes(self):
        return [r for r in self.fake.requests if not r.startswith("GET ")]

    # -- the scripts themselves ------------------------------------------------

    def test_every_script_is_executable_and_reports_the_plugin_version(self):
        for script in ("redmine-sync", "redmine-backlog"):
            self.assertTrue(os.access(os.path.join(SCRIPTS, script), os.X_OK), script)
            code, out, err = self.run_cli(script, "--version", key=None)
            self.assertEqual(code, 0, err)
            self.assertIn(_plugin_version(), out + err)

    def test_no_key_is_reported_and_nothing_is_sent(self):
        code, out, err = self.run_cli("redmine-sync", "status", "EX-01.1", key=None)
        self.assertEqual(code, 1)
        self.assertIn("no API key", out + err)
        self.assertEqual(self.fake.requests, [])

    def test_a_wrong_key_is_reported_as_rejected(self):
        code, out, err = self.run_cli("redmine-sync", "status", "EX-01.1", key="wrong")
        self.assertEqual(code, 1)
        self.assertIn("API key was rejected", out + err)

    def test_the_key_is_never_printed(self):
        code, out, err = self.run_cli("redmine-sync", "status", "EX-01.1", "EX-77")
        self.assertNotIn(KEY, out + err)

    # -- session close -----------------------------------------------------------

    def test_status_reads_an_issue_by_subject_prefix_and_by_number(self):
        code, out, err = self.run_cli("redmine-sync", "status", "EX-01.1", "#102")
        self.assertEqual(code, 0, err)
        self.assertIn("#101", out)
        self.assertIn("#102", out)

    def test_session_close_from_the_shipped_example_dry_run_then_write_then_rerun(self):
        path = self.example("redmine.update.example.json")
        journals_before = len(self.fake.issues[102]["journals"])

        code, out, err = self.run_cli("redmine-sync", "apply", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("dry run", out)
        self.assertEqual(self.writes(), [], "a dry run must not write")

        code, out, err = self.run_cli("redmine-sync", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        issue = self.fake.issues[102]
        self.assertEqual(issue["status_id"], 2)  # In Progress
        self.assertEqual(issue["done_ratio"], 60)
        self.assertTrue(any("_redmine-sync: 2026-01-15-onboarding-flow_" in j.get("notes", "")
                            for j in issue["journals"]), "the re-run marker is in the comment")
        self.assertEqual(len(issue["journals"]), journals_before + 1)

        puts = len(self.fake.puts)
        code, out, err = self.run_cli("redmine-sync", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.fake.puts), puts, "re-running must not comment twice")

    def test_session_close_sets_an_assignee_and_reads_it_back(self):
        path = self.write_json("assign.json", {"session": "2026-01-15-assign", "updates": [
            {"issue": "EX-01.1", "note": "handing over", "assignee": "Maria Silva"}]})
        code, out, err = self.run_cli("redmine-sync", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.fake.issues[101].get("assigned_to_id"), 5)

    def test_an_unknown_assignee_stops_the_write_and_lists_the_members(self):
        path = self.write_json("bad.json", {"session": "2026-01-15-bad", "updates": [
            {"issue": "EX-01.1", "note": "x", "assignee": "Nobody Here"}]})
        code, out, err = self.run_cli("redmine-sync", "apply", path, "--write")
        self.assertEqual(code, 1)
        self.assertIn("Maria Silva", out + err)
        self.assertEqual(self.writes(), [])

    # -- backlog -----------------------------------------------------------------

    def plan(self):
        return self.example("redmine.plan.example.json", project="demo")

    def test_backlog_plan_apply_rerun_from_the_shipped_example(self):
        path = self.plan()
        issues_before = len(self.fake.issues)

        code, out, err = self.run_cli("redmine-backlog", "plan", path)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.writes(), [])

        code, out, err = self.run_cli("redmine-backlog", "apply", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("dry run", out)
        self.assertEqual(self.writes(), [], "a dry run must not write")

        code, out, err = self.run_cli("redmine-backlog", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.fake.issues), issues_before + 3)
        self.assertEqual(len(self.fake.relations), 1)
        self.assertEqual(self.fake.relations[0]["relation_type"], "blocks")
        subjects = {i["subject"]: i for i in self.fake.issues.values()}
        parent = subjects["US-01 A user story"]
        child = subjects["US-01.1 A task under it"]
        self.assertEqual(child["parent_id"], parent["id"])

        count, relations = len(self.fake.issues), len(self.fake.relations)
        code, out, err = self.run_cli("redmine-backlog", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(len(self.fake.issues), count, "re-running must create nothing")
        self.assertEqual(len(self.fake.relations), relations)

    def test_backlog_fix_parents_and_update_descriptions_after_a_create(self):
        path = self.plan()
        self.run_cli("redmine-backlog", "apply", path, "--write")

        code, out, err = self.run_cli("redmine-backlog", "fix-parents", path)
        self.assertEqual(code, 0, out + err)

        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        doc["nodes"][1]["description"] = "Rewritten description."
        self.write_json("plan.json", doc)
        edited = os.path.join(self.project, "plan.json")

        code, out, err = self.run_cli("redmine-backlog", "update-descriptions", edited,
                                      "--write")
        self.assertNotEqual(code, 0, "--write without --only must be refused")

        code, out, err = self.run_cli("redmine-backlog", "update-descriptions", edited,
                                      "--only=US-01.1", "--write")
        self.assertEqual(code, 0, out + err)
        child = next(i for i in self.fake.issues.values()
                     if i["subject"] == "US-01.1 A task under it")
        self.assertEqual(child["description"], "Rewritten description.")

    def test_backlog_plan_with_an_unknown_tracker_is_an_error_before_anything_is_created(self):
        with open(self.plan(), encoding="utf-8") as f:
            doc = json.load(f)
        doc["nodes"][0]["tracker"] = "No Such Tracker"
        path = self.write_json("bad-plan.json", doc)
        code, out, err = self.run_cli("redmine-backlog", "apply", path, "--write")
        self.assertEqual(code, 1)
        self.assertIn("No Such Tracker", out + err)
        self.assertEqual(self.writes(), [])

    def test_backlog_node_with_an_assignee_is_assigned_on_creation(self):
        with open(self.plan(), encoding="utf-8") as f:
            doc = json.load(f)
        doc["nodes"][1]["assignee"] = "João Costa"
        path = self.write_json("assign-plan.json", doc)
        code, out, err = self.run_cli("redmine-backlog", "apply", path, "--write")
        self.assertEqual(code, 0, out + err)
        child = next(i for i in self.fake.issues.values()
                     if i["subject"] == "US-01.1 A task under it")
        self.assertEqual(child.get("assigned_to_id"), 6)


if __name__ == "__main__":
    unittest.main()
