from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .client import Client, JiraError, TransportError
from .plan import Plan, Row, has_marker, with_marker_adf


class ApplyError(Exception):
    pass


class _CommentUncertain(Exception):
    """add_comment failed in a way that does not say whether Jira stored it."""


class _AlreadyStated(ApplyError):
    """An error whose message already says what landed and what did not."""


@dataclass
class Outcome:
    issue_key: str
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
            report.outcomes.append(_apply_row(client, plan, row))
        except (ApplyError, JiraError) as e:
            report.error = f"{row.update.issue}: {e}"
            return report
    return report


def display(value: Any) -> str:
    """A field value as the person would write it: an option's name or value,
    a number without a trailing .0."""
    if isinstance(value, dict) and len(value) == 1:
        value = next(iter(value.values()))
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _is_number(value: Any) -> bool:
    return type(value) in (int, float)


def _reads_back_as(sent: Any, live: Any) -> bool:
    """Exact comparison. An option is sent as {"name": ...} or {"value": ...}
    and read back as a fuller object, so only the keys sent are compared."""
    if isinstance(sent, dict):
        return isinstance(live, dict) and all(live.get(k) == v for k, v in sent.items())
    if _is_number(sent):
        return _is_number(live) and live == sent
    return live == sent


def _apply_row(client: Client, plan: Plan, row: Row) -> Outcome:
    key = row.update.issue
    if row.already_applied or has_marker(client.list_comments(key), plan.session,
                                         plan.account_id):
        return Outcome(key, key, "skipped", [], ["already applied in this session"])
    verified: List[str] = []
    try:
        _write_row(client, plan, row, verified)
    except _AlreadyStated as e:
        raise ApplyError(str(e)) from None
    except _CommentUncertain as e:
        done = f"already done on this issue: {', '.join(verified)}; " if verified else ""
        raise ApplyError(f"{e} ({done}the comment may not have been written - a re-run checks "
                         f"for the marker and writes the comment only if it is missing)") from None
    except (ApplyError, JiraError) as e:
        if verified:
            raise ApplyError(f"{e} (already done on this issue: {', '.join(verified)}; "
                             f"the comment was not written)") from None
        raise
    return Outcome(key, key, "written", verified, list(row.warnings))


def _write_row(client: Client, plan: Plan, row: Row, verified: List[str]) -> None:
    """Transition, then story points and assignee (one edit), then the comment.
    The comment carries the marker that makes a re-run skip the row, so it
    goes last: a row that stops part-way is picked up again by the next run."""
    key = row.update.issue
    if row.transition_id is not None:
        _transition(client, row, verified)
    if row.story_points_target is not None or row.target_assignee_id is not None:
        _edit(client, plan, row, verified)
    try:
        client.add_comment(key, with_marker_adf(row.update.note, plan.session))
    except TransportError as e:
        # A timeout or a 5xx can come after Jira stored the comment.
        raise _CommentUncertain(str(e)) from None
    if not has_marker(client.list_comments(key), plan.session, plan.account_id):
        raise ApplyError("the comment was sent but is not on the issue")
    verified.append("comment recorded")


def _edit(client: Client, plan: Plan, row: Row, verified: List[str]) -> None:
    """Story points and the assignee go in one PUT, each verified on the
    read-back: Jira answers success to an edit and drops a field that is not on
    the issue's edit screen."""
    key = row.update.issue
    fields: Dict[str, Any] = {}
    if row.story_points_target is not None:
        assert plan.story_points_field is not None
        fields[plan.story_points_field] = row.story_points_target
    if row.target_assignee_id is not None:
        fields["assignee"] = {"accountId": row.target_assignee_id}
    try:
        client.update_issue(key, fields)
    except TransportError:
        raise  # a lost answer: the edit may have landed, so claim nothing
    except JiraError as e:
        _refused(e, fields, row, verified)
    live = client.get_issue(key).get("fields") or {}
    problems: List[str] = []
    if row.story_points_target is not None:
        target, have = row.story_points_target, live.get(plan.story_points_field)
        if _reads_back_as(target, have):
            verified.append(f"story points {display(target)}")
        else:
            problems.append(
                f"story points were sent as {display(target)} but read back as {have!r} - "
                f"Jira accepted the edit without storing it; the story points field "
                f"({plan.story_points_field}) is probably not on this issue's edit screen")
    if row.target_assignee_id is not None:
        have = live.get("assignee") or {}
        if have.get("accountId") == row.target_assignee_id:
            verified.append(f"assignee {row.target_assignee}")
        else:
            problems.append(
                f"assignee was sent as '{row.target_assignee}' but reads back as "
                f"'{(have.get('displayName') or '').strip() or 'nobody'}' - Jira accepted the "
                f"edit without storing it; the assignee field is probably not on this issue's "
                f"edit screen - remove `assignee` from this row, or assign the issue in Jira")
    if problems:
        raise ApplyError("; ".join(problems))


def _refused(error: JiraError, fields: Dict[str, Any], row: Row, verified: List[str]) -> None:
    """Jira refused the edit. When the transition already landed a bare
    "rejected" would hide that, and a re-run skips the transition (the status
    is already there) and fails the same way: say what was and was not done."""
    hint = ("; if it refused the assignee, remove `assignee` from this row and re-run"
            if "assignee" in fields else "")
    if not verified:
        raise ApplyError(f"{error}{hint}")
    unwritten = []
    if row.story_points_target is not None:
        unwritten.append("story points")
    if "assignee" in fields:
        unwritten.append("the assignee")
    unwritten.append("the comment")
    listed = (unwritten[0] if len(unwritten) == 1
              else ", ".join(unwritten[:-1]) + " and " + unwritten[-1])
    raise _AlreadyStated(f"{'; '.join(verified)} "
                         f"{'was' if len(verified) == 1 else 'were'} applied; {listed} "
                         f"{'was' if len(unwritten) == 1 else 'were'} not written - "
                         f"{error}{hint}")


def _transition(client: Client, row: Row, verified: List[str]) -> None:
    key = row.update.issue
    move = f"'{row.current_status}' -> '{row.target_status}'"
    try:
        client.do_transition(key, row.transition_id, row.fields)
    except JiraError as e:
        raise ApplyError(f"transition {move} failed: {e}; nothing else was written "
                         f"to this issue") from None
    live = client.get_issue(key, ("status", *row.fields)).get("fields") or {}
    status = (live.get("status") or {}).get("name")
    if status != row.target_status:
        raise ApplyError(
            f"transition {move} did not land - Jira accepted it but the issue reads back as "
            f"'{status}' (a workflow rule or automation may have moved it); nothing else "
            f"was written to this issue")
    verified.append(f"status {row.current_status} -> {row.target_status}")
    for (fid, sent), (name, _) in zip(row.fields.items(), row.field_labels):
        if not _reads_back_as(sent, live.get(fid)):
            raise ApplyError(f"{name} was sent as '{display(sent)}' with the transition but "
                             f"reads back as {live.get(fid)!r}")
        verified.append(f"{name} = {display(sent)}")
