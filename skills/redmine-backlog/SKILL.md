---
name: redmine-backlog
description: Use to create features, user stories and tasks in Redmine, relate issues to each other, repair parents, or update an issue's description on request. Always shows a dry-run first (plan or a bare apply) and writes only after the person explicitly approves it.
---

# Redmine backlog management

Create and relate Redmine issues from a JSON plan file, or update what
already exists. You prepare the plan; the person approves it; only then is
anything written.

## Before you start

- The CLI is `redmine-backlog`, a script in this plugin's `scripts/` folder. In
  Claude Code run it as `${CLAUDE_PLUGIN_ROOT}/scripts/redmine-backlog` (the plugin's
  folder, filled in when this skill loads; quote it, the path may contain
  spaces); where this repository's
  `scripts/` is on PATH (Codex, after the README's setup), plain `redmine-backlog`
  works. Every command below is written as `redmine-backlog`: use whichever of the
  two forms runs here. If it is not found, say so and stop - see the plugin
  README for setup.
- `.redmine.json` must exist in the repository (root or a parent
  directory), same file `redmine-sync` uses. If it does not, stop and tell
  the person it needs `url` and `project`; see the plugin README.
- **Never read, print, echo or ask for the API key**, and never open
  `~/.config/redmine-sync/credentials`. If the CLI says there is no key,
  tell the person how to set one up (README, "Credentials") and stop.

## Creating features, stories and tasks

1. **Write the plan file.** One JSON object: `project`, `nodes` (each with
   `id`, `subject` starting with that same `id` (or, when the subjects have no
   code of their own - say only an emoji up front - the `id` is the whole
   subject), `description`, `tracker`,
   `priority`, `parent` — `null`, another node's `id` in this file, or
   `"#1234"` for an issue that already exists), and `relations` (`type`
   one of `relates`/`duplicates`/`blocks`/`precedes`, `from`, `to`, both a
   node `id` or `#number`). Validate it first, read-only:
   `redmine-backlog plan <file>`. Fix every problem it reports before
   moving on — nothing is created yet.

   A node may also carry `assignee` (optional), applied
   only when the issue is created - an issue that already exists is skipped
   as it is (to reassign one, use a `redmine-sync` update row). Set it
   only when the person says who: a project member's name exactly as Redmine
   shows it (case does not matter), or `"me"` for the person running the
   command (also when they say "eu"/"assign them to me").
   Never guess an assignee, and never derive one from git authors or commit
   history; if it is unclear to whom, ask who, or leave the key out (no
   assignee is sent). The dry-run shows
   `would create ..., assignee <name>`. A name that is not a member of the
   project is an error that lists the members; a name two members share is
   ambiguous and is an error naming both ids; `"me"` when you are not a
   member is an error too. Nothing is created while any of these stands.

2. **Dry-run:** `redmine-backlog apply <file>`. Read the output with the
   person: what would be created, what already exists and is skipped,
   what relations would be added. This is still read-only.

3. **Stop and ask:** "Create these N issues and M relations?" Only an
   unambiguous yes counts. If anything should change, edit the file,
   dry-run again (step 2), and ask again. Never run `--write` without
   this yes.

4. **Write:** `redmine-backlog apply <file> --write`. Show the report
   unedited. A `parent was not set on creation` warning means run
   `redmine-backlog fix-parents <file>` next — this can happen even when
   creation itself succeeded, and is not something to silently retry.
   An `assignee was sent as ... but reads back as ...` error means the
   issue was created without that assignee and the run stopped there; tell
   the person, who can assign it in Redmine. A re-run skips that issue and
   carries on with the rest.

5. **Offer to commit the plan file** on its own, so the repository
   records what was asked for. Commit it only if the person agrees.

## Fixing parents

`redmine-backlog fix-parents <file>` reports what is wrong, changing
nothing. Show the person the report. Only run
`redmine-backlog fix-parents <file> --write` after they say yes to fixing
specifically those issues.

## Updating a description

Never do this as part of closing a session — that is `redmine-sync`'s job
and it only ever posts a comment. Use this only when the person explicitly
asks to update one or more descriptions.

1. `redmine-backlog update-descriptions <file> --only=ID,ID` to see what
   would change. `--only` is required — there is no default of "every
   node in the file" for a write, and the CLI refuses `--write` without it.
2. Ask: "Update the description of ID, ID?" Only an explicit yes counts.
3. `redmine-backlog update-descriptions <file> --only=ID,ID --write`. Show
   the report unedited.
