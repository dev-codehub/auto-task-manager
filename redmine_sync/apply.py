from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .client import Client, RedmineError
from .plan import Plan, Row, has_marker, with_marker


class ApplyError(Exception):
    pass


@dataclass
class Outcome:
    issue_id: int
    key: str
    result: str
    verified: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class Report:
    outcomes: List[Outcome]
    error: Optional[str] = None


def apply_plan(client: Client, plan: Plan) -> Report:
    if not plan.ok:
        raise ValueError("refusing to apply a plan that has errors")
    report = Report(outcomes=[])
    for row in plan.rows:
        try:
            report.outcomes.append(_apply_row(client, plan.session, plan.user_id, row))
        except (ApplyError, RedmineError) as e:
            report.error = f"#{row.issue_id} ({row.update.issue}): {e}"
            return report
    return report


def _verify_custom_fields(issue: dict, pending: List[Tuple[int, str, str]],
                          verified: List[str]) -> None:
    live = {cf["id"]: cf.get("value") for cf in issue.get("custom_fields", [])}
    for field_id, name, value in pending:
        if live.get(field_id) != value:
            raise ApplyError(
                f"{name} was sent as '{value}' but reads back as {live.get(field_id)!r}")
        verified.append(f"{name} = {value}")


def _apply_row(client: Client, session: str, user_id: int, row: Row) -> Outcome:
    assert row.issue_id is not None
    key = row.update.issue
    issue = client.get_issue(row.issue_id)
    if has_marker(issue.get("journals"), session, user_id):
        return Outcome(row.issue_id, key, "skipped", [], ["already applied in this session"])

    verified: List[str] = []
    warnings = list(row.warnings)
    custom_fields_pending = list(row.custom_fields)

    if row.target_status_id is not None and issue["status"]["id"] != row.target_status_id:
        before = issue["status"]["name"]
        status_fields = {"status_id": row.target_status_id}
        if custom_fields_pending:
            status_fields["custom_fields"] = [{"id": i, "value": v}
                                              for i, _, v in custom_fields_pending]
        issue = client.write_and_reread(row.issue_id, status_fields)
        if issue["status"]["id"] != row.target_status_id:
            raise ApplyError(
                f"status '{before}' -> '{row.target_status}' was not applied - the workflow "
                f"does not allow it for your role; nothing else was written to this issue")
        verified.append(f"status {before} -> {row.target_status}")
        if custom_fields_pending:
            _verify_custom_fields(issue, custom_fields_pending, verified)
            custom_fields_pending = []

    fields = {"notes": with_marker(row.update.note, session)}
    if row.target_done is not None:
        fields["done_ratio"] = row.target_done
    if custom_fields_pending:
        fields["custom_fields"] = [{"id": i, "value": v} for i, _, v in custom_fields_pending]
    assignee_id = row.target_assignee_id
    if assignee_id is not None and (issue.get("assigned_to") or {}).get("id") == assignee_id:
        assignee_id = None  # assigned since the dry-run; nothing to send
    if assignee_id is not None:
        fields["assigned_to_id"] = assignee_id
    try:
        issue = client.write_and_reread(row.issue_id, fields)
    except RedmineError as e:
        if not verified:
            raise
        # The status PUT already landed: a bare "rejected" would hide that, and
        # a re-run skips the status (already at target) and fails the same way.
        unwritten = ["the comment"]
        if "done_ratio" in fields:
            unwritten.append("% Done")
        if "custom_fields" in fields:
            unwritten.append("custom fields")
        if "assigned_to_id" in fields:
            unwritten.append("assignee")
        listed = (unwritten[0] if len(unwritten) == 1
                  else ", ".join(unwritten[:-1]) + " and " + unwritten[-1])
        hint = ("; if it refused the assignee, remove `assignee` from this row and re-run"
                if "assigned_to_id" in fields else "")
        raise ApplyError(f"{'; '.join(verified)} was applied; {listed} "
                         f"{'was' if len(unwritten) == 1 else 'were'} not written - "
                         f"Redmine refused: {e}{hint}") from None
    if not has_marker(issue.get("journals"), session, user_id):
        raise ApplyError("the comment was sent but is not on the issue")
    verified.append("comment recorded")
    if custom_fields_pending:
        _verify_custom_fields(issue, custom_fields_pending, verified)
    if assignee_id is not None:
        have = issue.get("assigned_to") or {}
        if have.get("id") != assignee_id:
            raise ApplyError(
                f"assignee was sent as '{row.target_assignee}' but reads back as "
                f"'{have.get('name') or 'nobody'}' - Redmine ignored it (your role may not be "
                f"allowed to assign issues); the comment was recorded, so a re-run skips "
                f"this issue")
        verified.append(f"assignee {row.target_assignee}")
    if row.target_done is not None:
        if issue.get("done_ratio") == row.target_done:
            verified.append(f"% Done {row.target_done}")
        elif issue.get("done_ratio") is None:
            warnings.append("% Done is not available on this issue (the field is disabled "
                            "for its tracker) - not set")
        else:
            warnings.append(f"% Done stayed at {issue.get('done_ratio')} - the instance derives "
                            f"it (from the status or from subtasks)")
    return Outcome(row.issue_id, key, "written", verified, warnings)
