from __future__ import annotations

import os
import unittest

from jira_sync.backlog_file import load_backlog_file as load_jira_plan
from jira_sync.updatefile import load_update_file as load_jira_update
from redmine_sync.backlog_file import load_backlog_file as load_redmine_plan
from redmine_sync.updatefile import load_update_file as load_redmine_update

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _example(name: str) -> str:
    return os.path.join(ROOT, name)


class ExampleFileTests(unittest.TestCase):
    """The templates the README points people at must parse with the real
    loaders, so the documentation cannot drift from the file formats."""

    def test_redmine_plan_example_parses(self):
        plan = load_redmine_plan(_example("redmine.plan.example.json"))
        self.assertTrue(plan.nodes)
        self.assertTrue(plan.relations)

    def test_redmine_update_example_parses(self):
        update = load_redmine_update(_example("redmine.update.example.json"))
        self.assertTrue(update.updates)

    def test_jira_plan_example_parses(self):
        self.assertTrue(load_jira_plan(_example("jira.plan.example.json")).nodes)

    def test_jira_update_example_parses(self):
        self.assertTrue(load_jira_update(_example("jira.update.example.json")).updates)


if __name__ == "__main__":
    unittest.main()
