from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .client import Client, NotFoundError
from .config import Config
from .updatefile import Update, UpdateFile


def marker_line(session: str) -> str:
    return f"_redmine-sync: {session}_"


def with_marker(note: str, session: str) -> str:
    return note.rstrip() + "\n\n" + marker_line(session)


def has_marker(journals: Optional[List[dict]], session: str, user_id: int) -> bool:
    """Only the current user's own comments count: session ids are dates, so two
    people can close sessions with the same id on the same issue."""
    target = marker_line(session)
    for journal in journals or []:
        if (journal.get("user") or {}).get("id") != user_id:
            continue
        for line in (journal.get("notes") or "").splitlines():
            if line.strip() == target:
                return True
    return False


def resolve_custom_fields(supplied: Dict[str, str],
                          config: Config) -> Tuple[List[Tuple[int, str, str]], List[str]]:
    """Cross-checks an update's 'custom_fields' against what .redmine.json declares -
    updatefile.py cannot do this itself, it has no config. Returns (resolved,
    errors); resolved is (field id, field name, value), ready for the API."""
    by_key = {f.key: f for f in config.required_fields_on_close}
    resolved: List[Tuple[int, str, str]] = []
    errors: List[str] = []
    for key, value in supplied.items():
        required_field = by_key.get(key)
        if required_field is None:
            errors.append(f"unknown custom field '{key}'; this project declares: "
                          f"{', '.join(sorted(by_key)) or 'none'}")
            continue
        if value not in required_field.values:
            errors.append(f"'{key}' value '{value}' is not one of: "
                          f"{', '.join(required_field.values)}")
            continue
        resolved.append((required_field.id, required_field.name, value))
    return resolved, errors


def subject_key(subject: str) -> str:
    stripped = subject.strip()
    if not stripped:
        return ""
    token = stripped.split(None, 1)[0]
    return token.split(":", 1)[0]


def normalize_subject(subject: str) -> str:
    """The whole subject with runs of whitespace collapsed to one space - a
    node's id when its subject has no code of its own (e.g. only an emoji up
    front, so the first word names many issues)."""
    return " ".join(subject.split())


def is_node_id_of(node_id: str, subject: str) -> bool:
    """Whether `node_id` names this subject: its first word, or the whole subject."""
    return node_id == subject_key(subject) or node_id == normalize_subject(subject)


class ResolveError(Exception):
    pass


class IssueIndex:
    """Resolves update keys to issue ids, listing the project at most once."""

    def __init__(self, client: Client, config: Config, project_id: Optional[int] = None):
        self._client = client
        self._config = config
        self._by_key: Optional[Dict[str, List[int]]] = None
        self._project_id = project_id

    def project_id(self) -> int:
        if self._project_id is None:
            self._project_id = self._client.get_project(self._config.project)["id"]
        return self._project_id

    def resolve(self, key: str) -> int:
        if key.startswith("#"):
            if not key[1:].isdigit():
                raise ResolveError(f"'{key}' is not an issue number")
            return int(key[1:])
        if self._config.issue_key == "id_only":
            raise ResolveError(f"'{key}': this repository is configured for #number keys only")
        if self._by_key is None:
            index: Dict[str, List[int]] = {}
            for issue in self._client.list_issues(self._config.project):
                casefolded = subject_key(issue.get("subject", "")).casefold()
                index.setdefault(casefolded, []).append(issue["id"])
            self._by_key = index
        ids = self._by_key.get(key.casefold(), [])
        if not ids:
            raise ResolveError(
                f"no issue in project '{self._config.project}' has a subject starting with '{key}'")
        if len(ids) > 1:
            raise ResolveError(
                f"'{key}' is ambiguous, it matches {', '.join(f'#{i}' for i in sorted(ids))}")
        return ids[0]


_MAX_LISTED_MEMBERS = 20


class AssigneeResolver:
    """Resolves an 'assignee' value - a member's name as Redmine shows it, or
    "me" - to (user id, name) among the project's members. Memberships are
    fetched at most once, and only when something asks; groups are never a
    candidate. A name that matches nobody, or more than one member, is an
    error: picking one silently would assign the wrong person."""

    def __init__(self, client: Client, project: str, user: Optional[dict] = None):
        self._client = client
        self._project = project
        self._user = user
        self._members: Optional[Dict[int, str]] = None

    def _load(self) -> Dict[int, str]:
        if self._members is None:
            members: Dict[int, str] = {}
            for membership in self._client.list_memberships(self._project):
                user = membership.get("user")
                if user and "id" in user:
                    members[user["id"]] = (user.get("name") or "").strip()
            self._members = members
        return self._members

    def resolve(self, value: str) -> Tuple[int, str]:
        members = self._load()
        wanted = value.strip()
        if wanted.casefold() == "me":
            if self._user is None:
                self._user = self._client.current_user()
            uid = self._user["id"]
            if uid not in members:
                raise ResolveError(
                    f"assignee 'me' ({self._user.get('login', f'user {uid}')}) is not a member "
                    f"of project '{self._project}'")
            return uid, members[uid]
        matches = sorted((uid, name) for uid, name in members.items()
                         if name.strip().casefold() == wanted.casefold())
        if len(matches) > 1:
            raise ResolveError(
                f"assignee '{wanted}' is ambiguous, it matches "
                f"{', '.join(f'{name} (id {uid})' for uid, name in matches)}")
        if not matches:
            names = sorted(members.values(), key=lambda n: (n.casefold(), n))
            listed = ", ".join(names[:_MAX_LISTED_MEMBERS]) or "none"
            more = len(names) - _MAX_LISTED_MEMBERS
            if more > 0:
                listed += f" (and {more} more)"
            raise ResolveError(f"assignee '{wanted}' is not a member of project "
                               f"'{self._project}'; members: {listed}")
        return matches[0]


@dataclass
class Row:
    update: Update
    issue_id: Optional[int] = None
    subject: str = ""
    current_status: str = ""
    current_status_id: Optional[int] = None
    target_status: Optional[str] = None
    target_status_id: Optional[int] = None
    current_done: Optional[int] = None
    target_done: Optional[int] = None
    already_applied: bool = False
    transition_checked: bool = False
    warnings: List[str] = field(default_factory=list)
    # (field id, field name, value) - the id is what the API PUT needs, the name
    # is only for the dry-run display.
    custom_fields: List[Tuple[int, str, str]] = field(default_factory=list)
    current_assignee_id: Optional[int] = None
    current_assignee: str = ""
    # Set only when the update names an assignee who is not already the one.
    target_assignee_id: Optional[int] = None
    target_assignee: Optional[str] = None


@dataclass
class Plan:
    session: str
    rows: List[Row]
    errors: List[str]
    user_id: int
    text_format: str = "textile"
    # Plan-level notes for the dry-run (never block a write), as opposed to the
    # per-issue Row.warnings.
    warnings: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


_DATE_ONLY = re.compile(r"\d{4}-\d{2}-\d{2}(-\d+)?")


def session_warnings(session: str) -> List[str]:
    """The session id ends up in every comment as `_redmine-sync: <session>_`,
    next to a comment that already carries its date. A bare date (or date-N)
    tells the reader of the issue nothing; a short topic does."""
    if _DATE_ONLY.fullmatch(session):
        return [f"session '{session}' is only a date; name it YYYY-MM-DD-<topic> "
                f"(e.g. {session[:10]}-onboarding-flow) so the marker in Redmine says "
                f"what this update was"]
    return []


def build_plan(client: Client, config: Config, update_file: UpdateFile,
               project_id: Optional[int] = None) -> Plan:
    user = client.current_user()
    user_id = user["id"]
    assignees = AssigneeResolver(client, config.project, user)
    statuses = client.list_statuses()
    by_name = {s["name"].casefold(): s for s in statuses}
    index = IssueIndex(client, config, project_id)
    rows: List[Row] = []
    errors: List[str] = []
    seen: Dict[int, int] = {}

    for n, update in enumerate(update_file.updates, 1):
        where = f"update {n} ({update.issue})"
        row = Row(update=update)
        rows.append(row)
        try:
            row.issue_id = index.resolve(update.issue)
        except ResolveError as e:
            errors.append(f"{where}: {e}")
            continue
        if row.issue_id in seen:
            errors.append(f"{where}: #{row.issue_id} is already updated by update {seen[row.issue_id]}")
            continue
        seen[row.issue_id] = n
        try:
            issue = client.get_issue(row.issue_id)
        except NotFoundError:
            errors.append(f"{where}: #{row.issue_id} does not exist or is not visible to you")
            continue
        if issue["project"]["id"] != index.project_id():
            errors.append(f"{where}: #{row.issue_id} belongs to project "
                          f"'{issue['project'].get('name', '?')}', not '{config.project}'")
            continue

        row.subject = issue.get("subject", "")
        row.current_status = issue["status"]["name"]
        row.current_status_id = issue["status"]["id"]
        row.current_done = issue.get("done_ratio")
        assigned = issue.get("assigned_to") or {}
        row.current_assignee_id = assigned.get("id")
        row.current_assignee = assigned.get("name", "")
        row.already_applied = has_marker(issue.get("journals"), update_file.session, user_id)
        if row.already_applied:
            continue

        resolved_fields, field_errors = resolve_custom_fields(update.custom_fields, config)
        errors += [f"{where}: {e}" for e in field_errors]
        row.custom_fields = resolved_fields

        if update.assignee is not None:
            try:
                assignee_id, assignee_name = assignees.resolve(update.assignee)
            except ResolveError as e:
                errors.append(f"{where}: {e}")
            else:
                if assignee_id != row.current_assignee_id:
                    row.target_assignee_id, row.target_assignee = assignee_id, assignee_name

        if update.status is not None:
            status = by_name.get(update.status.casefold())
            if status is None:
                errors.append(f"{where}: unknown status '{update.status}'; this instance has: "
                              f"{', '.join(s['name'] for s in statuses)}")
                continue
            row.target_status, row.target_status_id = status["name"], status["id"]
            if status["id"] != row.current_status_id and "allowed_statuses" in issue:
                row.transition_checked = True
                allowed = {a["id"]: a["name"] for a in issue["allowed_statuses"]}
                if status["id"] not in allowed:
                    errors.append(f"{where}: '{row.current_status}' -> '{status['name']}' is not "
                                  f"allowed for you; allowed: {', '.join(allowed.values()) or 'none'}")
                    continue
            final_done = update.done_ratio if update.done_ratio is not None else row.current_done
            if status.get("is_closed") and final_done is not None and final_done < 100:
                row.warnings.append(f"closing with % Done below 100 ({final_done}%)")
            if status.get("is_closed") and final_done == 100:
                missing = [f"{f.name} ({', '.join(f.values)})"
                           for f in config.required_fields_on_close
                           if f.key not in update.custom_fields]
                if missing:
                    errors.append(f"{where}: closing at 100% done requires 'custom_fields' to "
                                  f"set: {'; '.join(missing)}")

        if update.done_ratio is not None:
            row.target_done = update.done_ratio
            if update.done_ratio % 10:
                row.warnings.append(f"% Done {update.done_ratio} is not a multiple of 10 "
                                    f"(the web form offers only those)")
            if row.current_done is not None and update.done_ratio < row.current_done:
                row.warnings.append(f"% Done goes down, {row.current_done} -> {update.done_ratio}")

    return Plan(session=update_file.session, rows=rows, errors=errors, user_id=user_id,
               text_format=config.text_format,
               warnings=session_warnings(update_file.session))
