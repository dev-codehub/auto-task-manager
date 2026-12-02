# auto-task-manager, for Codex

This repository ships four Agent Skills (the open, cross-tool format —
see https://agentskills.io) under `.agents/skills/`, symlinked to the same
files Claude Code reads from `skills/`: `redmine-session-close` and
`redmine-backlog` for Redmine, `jira-session-close` and `jira-backlog` for
Jira Cloud. There is one copy of each `SKILL.md`; both tools read it as-is.

## Setup

1. **Put `scripts/` on PATH.** Claude Code runs the CLIs by their full path
   inside the plugin; Codex has no such path, so add it yourself, once:

   ```bash
   export PATH="$PATH:/path/to/auto-task-manager/scripts"
   ```

   Put that line in your shell profile to make it permanent. Confirm with
   `redmine-sync --version` (and `jira-sync --version` and `jira-backlog --version`
   for the Jira skills).

2. **Credentials and `.redmine.json`** are unchanged from the main
   [README](README.md) - same `REDMINE_API_KEY` / `~/.config/redmine-sync/credentials`,
   same per-repository `.redmine.json`. If an instance requires custom
   fields to close an issue, `.redmine.json` declares them under
   `required_fields_on_close` and an update file sets them per row with
   `custom_fields` (see the README); ask the person for those values, do not
   guess them.

3. **Jira** is set up as described in the README's [Jira](README.md#jira)
   section: credentials are `JIRA_EMAIL` /
   `JIRA_API_TOKEN` or `~/.config/jira-sync/credentials` (see "Jira
   credentials" there), and each repository has a `.jira.json`
   (`jira.example.json` is the template; `jira.plan.example.json` and
   `jira.update.example.json` are starting points for a backlog plan and a
   session-update file). A repository with both
   `.redmine.json` and `.jira.json` is ambiguous: the skills stop and ask
   which tracker is meant. Keep each file in the root of its own project, never
   in a folder above several projects (the README's "Where `.redmine.json` and
   `.jira.json` go" explains why). The token is never read, printed or asked for by
   the skill.

4. Codex discovers the skills from `.agents/skills/` automatically, but only
   when it runs inside **this** repository. To use them in another project,
   link them into that project (`.agents/skills` next to its `.git`) or once for
   every project into `$HOME/.agents/skills` (Codex follows symbolic links), and
   restart Codex. The commands are in the README's
   [Install → Codex](README.md#codex-chatgpt-codex-cli) section.

## Notes

- The `redmine_sync/` and `jira_sync/` CLIs are plain Python 3 standard
  library; nothing about them is Claude-Code-specific.
- `.claude-plugin/` (plugin.json, marketplace.json) is only read by
  Claude Code and can be ignored when using Codex.
