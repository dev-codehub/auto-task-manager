# Changelog

## Unreleased

### Added
- A plan-file node's `id` may be the **whole subject** (Jira: the whole
  summary), for backlogs whose subjects have no code of their own, e.g. only an
  emoji up front. Before, the first word was the only possible id, so
  `📗 Login` and `📗 Logout` both became `📗`, every node was "ambiguous" and
  `apply --write` created nothing. The whole subject is matched with runs of
  whitespace collapsed (Jira also ignores case); two issues with the same whole
  subject are still reported as ambiguous.

## 0.5.1

### Changed
- Clearer plugin and marketplace descriptions: they now start with what the
  plugin does for you and end with the safety contract (dry run first, written
  only after your yes, every write read back).

### Added
- `tests/test_redmine_e2e.py`: the Redmine scripts run as real subprocesses
  against the in-memory Redmine, with the shipped example files.

## 0.5.0

### Added
- Optional `assignee` in both trackers, on an update-file row (existing issue)
  and on a plan-file node (set when the issue is created). A name as the tracker
  shows it (or an email in Jira, when shown), or `"me"`; resolved among the
  project's members (Redmine) or the users assignable in the project (Jira),
  never guessed, and an unknown or ambiguous name is a plan error that lists the
  candidates. Shown in the dry run and verified on read-back. No dates are sent.

### Fixed
- A wrong email or token is now reported as such; before, `jira-sync` and
  `jira-backlog` said the project did not exist, because Jira answers 404 to
  unrecognised credentials on everything except `/myself`.

### Changed
- The CLIs moved from `bin/` to `scripts/`: claude.ai rejects a plugin with a
  top-level `bin/` directory, which blocked publishing to an organization
  library. The skills now run them as `${CLAUDE_PLUGIN_ROOT}/scripts/<cli>`, so
  nothing needs to be on PATH in Claude Code. Anyone who ran the CLIs by hand
  through the plugin's PATH entry should call them by path or add `scripts/` to
  PATH (Codex users: change the `export PATH` line from `bin` to `scripts`).
  `plugin.json` gains `displayName`.
- Documentation for publishing to an organization library: the README now has
  an Install section for Claude Code and for Codex (PATH, skill discovery in
  `.agents/skills` or `~/.agents/skills`, and a table of what differs), a
  Redmine section on a par with Jira's (configuration table, troubleshooting,
  verification note), a Redmine/Jira side-by-side table and a Publishing
  section. Added `SECURITY.md`, `CONTRIBUTING.md`,
  `redmine.plan.example.json` and `redmine.update.example.json`, and
  `tests/test_examples.py` so the example files cannot drift from the
  loaders. `plugin.json` gains `homepage` and `keywords`.
- The test Jira site's address was removed from `docs/superpowers/`.
- `TESTING.md` rewritten for testers: a short path (prepare, try six things in
  order, what to send back) with the technical detail moved to the end, and the
  test run in its own project folder instead of inside the plugin folder.
- README and AGENTS.md say where `.redmine.json` and `.jira.json` go: the root
  of each project, one per project, never in a folder above several projects and
  never both in the same folder.
- The Python requirement is explained in plain words.

## 0.4.0

Jira Cloud support, next to Redmine, in the same plugin.

### Added
- Skills `jira-session-close` and `jira-backlog`, and the CLIs `jira-sync` and
  `jira-backlog` (`bin/`, package `jira_sync/`, standard library only).
  - Session close: a comment per issue, a move to a target status by name (the
    tool finds the transition and reports the fields it requires), and story
    points when given. Jira has no `% Done`; there is no substitute.
  - Backlog: create Epics, Tasks and Sub-tasks from a plan file with their
    parents and story points, `relates`/`duplicates`/`blocks` links, fix parents
    and update descriptions.
- Same safety contract as the Redmine skills: dry run first, `--write` only
  after approval, every write read back, and re-runs never duplicate (comments
  carry `_jira-sync: <session>_`; backlog nodes are found by their id as the
  summary prefix).
- Configuration: `.jira.json` (`url`, `project`, `updates_dir`,
  `story_points_field`), credentials `JIRA_EMAIL` / `JIRA_API_TOKEN` or
  `~/.config/jira-sync/credentials` (mode 600). Templates: `jira.example.json`,
  `jira.plan.example.json`, `jira.update.example.json`.
- `AGENTS.md`, `README.md` and `TESTING.md` cover the Jira skills.

### Notes
- Jira Cloud only; Data Center and Server are not supported.
- Transition fields support text, number and single-option; other types must be
  set in Jira. Descriptions are verified only as present.
- Verified against an in-memory fake and one Jira Cloud test site. The live run
  corrected the direction of `blocks` links. At the time of this release,
  transitions with required fields, `fix-parents`, `update-descriptions`,
  `relates` and `duplicates` links and priorities had not been seen live; the
  README's "How far this has been verified" lists what has been confirmed
  since, and what still has not.
- A repository with both `.redmine.json` and `.jira.json` makes the skills stop
  and ask which tracker is meant.

## 0.3.1

Re-labelled: these changes shipped on `main` with `plugin.json`, the
marketplace entry and the CLI version saying `0.3.0`, but `0.3.0` is the Codex
release below. Tag `0.3.1` marks the commit that contains them.

### Added
- `required_fields_on_close` in `.redmine.json` and per-row `custom_fields` in
  update files, for instances that require custom fields to close an issue at
  100% done (validated, sent with the closing request, verified on read-back).
- Session ids named `YYYY-MM-DD-<topic>`; the dry run notes a bare-date session.

### Changed
- The CLI version is aligned with `plugin.json`, pinned by a test.

## 0.3.0

Codex support, and a guide for testers. (Tag `0.3.0`; `plugin.json` still said
`0.2.0` at that commit.)

### Added
- Codex CLI support through the Agent Skills open standard: `.agents/skills/`
  links to the same `SKILL.md` files Claude Code reads, and `AGENTS.md`.
- `TESTING.md`, a manual-install guide (zip) for Claude Code and Codex testers,
  and the `redmine.example.json` template.

Earlier versions: see the git history.
