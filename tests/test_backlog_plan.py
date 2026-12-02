from __future__ import annotations

import json
import unittest

from redmine_sync.backlog_file import parse_backlog_file
from redmine_sync.backlog_plan import build_backlog_plan
from redmine_sync.client import Client
from redmine_sync.render import format_backlog_plan
from tests.fake_redmine import demo_fake


def doc(**overrides):
    d = {
        "project": "demo",
        "nodes": [
            {"id": "US-90", "subject": "US-90 A brand new story", "description": "d",
             "tracker": "User Story", "priority": "Normal", "parent": None},
            {"id": "US-90.1", "subject": "US-90.1 A task under it", "description": "d",
             "tracker": "Task", "priority": "Normal", "parent": "US-90"},
        ],
        "relations": [],
    }
    d.update(overrides)
    return d


class BacklogPlanTests(unittest.TestCase):
    def setUp(self):
        self.fake = demo_fake().start()
        self.client = Client(self.fake.url, self.fake.key)

    def tearDown(self):
        self.fake.stop()

    def test_new_nodes_ordered_parent_before_child(self):
        f = parse_backlog_file(json.dumps(doc()))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        ids = [p.node.id for p in plan.order]
        self.assertEqual(ids.index("US-90"), 0)
        self.assertEqual(ids.index("US-90.1"), 1)
        self.assertFalse(plan.order[0].exists)
        self.assertIsNone(plan.order[0].parent_ref)
        self.assertEqual(plan.order[1].parent_ref, "US-90")

    def test_already_existing_node_matched_by_subject(self):
        d = doc()
        d["nodes"][0]["id"] = "EX-01.1"
        d["nodes"][0]["subject"] = "EX-01.1 Build the thing"
        d["nodes"] = [d["nodes"][0]]
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        self.assertTrue(plan.order[0].exists)
        self.assertEqual(plan.order[0].issue_id, 101)

    def test_unknown_tracker_is_an_error_not_an_exception(self):
        d = doc()
        d["nodes"][0]["tracker"] = "Epic"
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertFalse(plan.ok)
        self.assertTrue(any("Epic" in e for e in plan.errors))

    def test_ambiguous_existing_match_is_a_plan_error_naming_both_issues(self):
        self.fake.add_issue(105, "US-90 A duplicate import")
        self.fake.add_issue(106, "US-90 Another duplicate")
        d = doc()
        d["nodes"] = [d["nodes"][0]]
        d["relations"] = []
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertFalse(plan.ok)
        msg = " ".join(plan.errors)
        self.assertIn("ambiguous", msg.lower())
        self.assertIn("105", msg)
        self.assertIn("106", msg)

    def emoji_doc(self, *subjects):
        return {"project": "demo", "relations": [], "nodes": [
            {"id": s, "subject": s, "description": "d", "tracker": "User Story",
             "priority": "Normal", "parent": None} for s in subjects]}

    def test_whole_subject_id_matches_only_that_issue_not_every_issue_with_the_emoji(self):
        self.fake.add_issue(105, "\U0001F4D7 Login do utilizador")
        self.fake.add_issue(106, "\U0001F4D7 Logout")
        self.fake.add_issue(107, "\U0001F4D7 Recuperar password")
        d = self.emoji_doc("\U0001F4D7 Login do utilizador", "\U0001F4D7 Logout",
                           "\U0001F4D7 Registo")
        plan = build_backlog_plan(self.client, parse_backlog_file(json.dumps(d)))
        self.assertTrue(plan.ok, plan.errors)
        by_id = {p.node.id: p for p in plan.order}
        self.assertEqual(by_id["\U0001F4D7 Login do utilizador"].issue_id, 105)
        self.assertEqual(by_id["\U0001F4D7 Logout"].issue_id, 106)
        self.assertFalse(by_id["\U0001F4D7 Registo"].exists)

    def test_whole_subject_match_ignores_extra_spaces_in_the_existing_subject(self):
        self.fake.add_issue(105, "\U0001F4D7  Login   do utilizador ")
        d = self.emoji_doc("\U0001F4D7 Login do utilizador")
        plan = build_backlog_plan(self.client, parse_backlog_file(json.dumps(d)))
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(plan.order[0].issue_id, 105)

    def test_two_issues_with_the_same_whole_subject_are_ambiguous(self):
        self.fake.add_issue(105, "\U0001F4D7 Logout")
        self.fake.add_issue(106, "\U0001F4D7 Logout")
        d = self.emoji_doc("\U0001F4D7 Logout")
        plan = build_backlog_plan(self.client, parse_backlog_file(json.dumps(d)))
        self.assertFalse(plan.ok)
        msg = " ".join(plan.errors)
        self.assertIn("ambiguous", msg.lower())
        self.assertIn("105", msg)
        self.assertIn("106", msg)

    def test_emoji_only_first_word_is_still_ambiguous_when_used_as_the_id(self):
        self.fake.add_issue(105, "\U0001F4D7 Login")
        self.fake.add_issue(106, "\U0001F4D7 Logout")
        d = self.emoji_doc("\U0001F4D7")
        d["nodes"][0]["subject"] = "\U0001F4D7 Registo"
        plan = build_backlog_plan(self.client, parse_backlog_file(json.dumps(d)))
        self.assertFalse(plan.ok)
        self.assertIn("ambiguous", " ".join(plan.errors).lower())

    def test_tracker_not_enabled_for_the_project_is_rejected_even_if_it_exists_globally(self):
        # "Task" exists on the instance (demo_fake's global /trackers.json)
        # but is not one of the trackers enabled for the "demo" project.
        self.fake.project_trackers["demo"] = [{"id": 1, "name": "User Story"}]
        d = doc()
        d["nodes"][1]["tracker"] = "Task"
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertFalse(plan.ok)
        self.assertTrue(any("Task" in e for e in plan.errors), plan.errors)

    def test_hash_number_parent_must_exist(self):
        d = doc()
        d["nodes"][0]["parent"] = "#999999"
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertFalse(plan.ok)
        self.assertTrue(any("999999" in e for e in plan.errors))

    def test_categories_forbidden_still_resolved_via_project_include(self):
        # The dedicated /issue_categories.json endpoint is forbidden, but the
        # project's own `issue_categories` include (used first) needs no
        # extra permission, so the real category (id 1) is still found.
        self.fake.categories_forbidden = True
        d = doc()
        d["nodes"][0]["category"] = "SUPPORT"
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(plan.order[0].category_id, 1)

    def test_categories_forbidden_and_unused_by_any_issue_still_resolves(self):
        # Regression test: a category that exists but isn't attached to any
        # existing issue used to be reported as "does not exist" once the
        # dedicated endpoint was forbidden, because the last-resort fallback
        # can only see categories already in use. The project include fixes
        # this for any category, used or not.
        self.fake.categories_forbidden = True
        self.fake.add_category("demo", 2, "SECURITY")
        d = doc()
        d["nodes"][0]["category"] = "SECURITY"
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(plan.order[0].category_id, 2)

    def test_cycle_among_new_nodes_is_an_error(self):
        d = doc()
        d["nodes"][0]["parent"] = "US-90.1"  # US-90 -> US-90.1 -> US-90
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertFalse(plan.ok)
        self.assertTrue(any("cycle" in e.lower() for e in plan.errors))

    def test_relations_resolved_against_order(self):
        d = doc(relations=[{"type": "blocks", "from": "US-90.1", "to": "US-90"}])
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual(len(plan.relations), 1)
        self.assertFalse(plan.relations[0].exists)

    def test_existing_relation_marked_exists(self):
        self.client.create_relation(101, 102, "blocks")
        d = doc()
        d["nodes"][0]["id"] = "EX-01.1"
        d["nodes"][0]["subject"] = "EX-01.1 Build the thing"
        d["nodes"].append({"id": "EX-01.2", "subject": "EX-01.2 Test the thing",
                           "description": "d", "tracker": "Task", "priority": "Normal",
                           "parent": None})
        d["nodes"] = [d["nodes"][0], d["nodes"][-1]]
        d["relations"] = [{"type": "blocks", "from": "EX-01.1", "to": "EX-01.2"}]
        f = parse_backlog_file(json.dumps(d))
        plan = build_backlog_plan(self.client, f)
        self.assertTrue(plan.ok, plan.errors)
        self.assertTrue(plan.relations[0].exists)


class BacklogAssigneePlanTests(unittest.TestCase):
    MEMBERSHIPS = "GET /projects/demo/memberships.json"

    def setUp(self):
        self.fake = demo_fake().start()
        self.client = Client(self.fake.url, self.fake.key)

    def tearDown(self):
        self.fake.stop()

    def plan(self, d):
        return build_backlog_plan(self.client, parse_backlog_file(json.dumps(d)))

    def test_node_assignee_is_resolved_to_the_member(self):
        d = doc()
        d["nodes"][0]["assignee"] = "maria silva"
        d["nodes"][1]["assignee"] = "me"
        plan = self.plan(d)
        self.assertTrue(plan.ok, plan.errors)
        self.assertEqual((plan.order[0].assignee_id, plan.order[0].assignee_name),
                         (5, "Maria Silva"))
        self.assertEqual((plan.order[1].assignee_id, plan.order[1].assignee_name),
                         (1, "Test User"))
        self.assertEqual(self.fake.requests.count(self.MEMBERSHIPS), 1)

    def test_unknown_assignee_is_a_plan_error_listing_members(self):
        d = doc()
        d["nodes"][1]["assignee"] = "Developers"  # a group, never a candidate
        plan = self.plan(d)
        self.assertFalse(plan.ok)
        self.assertEqual(len(plan.errors), 1)
        self.assertIn("US-90.1", plan.errors[0])
        self.assertIn("João Costa, Maria Silva, Test User", plan.errors[0])

    def test_ambiguous_assignee_is_a_plan_error_naming_both_ids(self):
        self.fake.add_member("demo", 7, "Maria Silva")
        d = doc()
        d["nodes"][0]["assignee"] = "Maria Silva"
        plan = self.plan(d)
        self.assertFalse(plan.ok)
        self.assertIn("ambiguous", plan.errors[0])
        self.assertIn("id 5", plan.errors[0])
        self.assertIn("id 7", plan.errors[0])

    def test_me_who_is_not_a_member_is_a_plan_error(self):
        self.fake.memberships["demo"] = []
        d = doc()
        d["nodes"][0]["assignee"] = "me"
        plan = self.plan(d)
        self.assertFalse(plan.ok)
        self.assertIn("not a member", plan.errors[0])

    def test_memberships_not_requested_when_no_node_sets_an_assignee(self):
        plan = self.plan(doc())
        self.assertTrue(plan.ok, plan.errors)
        self.assertNotIn(self.MEMBERSHIPS, self.fake.requests)
        self.assertIsNone(plan.order[0].assignee_id)

    def test_an_existing_node_assignee_is_not_resolved(self):
        # Applied only on creation: an issue that already exists is skipped.
        d = doc()
        d["nodes"] = [{"id": "EX-01.1", "subject": "EX-01.1 Build the thing", "description": "d",
                       "tracker": "Task", "priority": "Normal", "parent": None,
                       "assignee": "Nobody"}]
        plan = self.plan(d)
        self.assertTrue(plan.ok, plan.errors)
        self.assertNotIn(self.MEMBERSHIPS, self.fake.requests)

    def test_dry_run_shows_the_assignee(self):
        d = doc()
        d["nodes"][1]["assignee"] = "Maria Silva"
        text = format_backlog_plan(self.plan(d))
        self.assertIn("would create (parent US-90), assignee Maria Silva", text)
        self.assertNotIn("would create, assignee", text)


if __name__ == "__main__":
    unittest.main()
