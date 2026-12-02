---
name: jira-session-close
description: Use at the close of a working session, in a repository with a `.jira.json`, to report progress to Jira - one comment per issue the session touched, plus a status move and story points where the person asks for them. Always shows a dry-run first and writes only after the person explicitly approves it.
---

# Jira session close

Report what this session did to the Jira issues it touched. You prepare the
update; the person approves it; only then is anything written.

## Before you start

- The CLI is `jira-sync`, a script in this plugin's `scripts/` folder. In
  Claude Code run it as `${CLAUDE_PLUGIN_ROOT}/scripts/jira-sync` (the plugin's
  folder, filled in when this skill loads; quote it, the path may contain
  spaces); where this repository's
  `scripts/` is on PATH (Codex, after the README's setup), plain `jira-sync`
  works. Every command below is written as `jira-sync`: use whichever of the
  two forms runs here. If it is not found, say so and stop - see the plugin
  README for setup.
- `.jira.json` must exist in the repository (root or a parent directory). If
  it does not, do nothing in Jira: this skill is for Jira repositories only.
  If it exists but is wrong, stop and tell the person it needs `url` and
  `project`; see the plugin README. Do not guess either value.
- **If `.redmine.json` is also present, stop and ask which tracker the person
  means** - Jira or Redmine - and wait for the answer. Never pick one yourself.
- **Never read, print, echo or ask for the Jira email or API token**, and
  never open `~/.config/jira-sync/credentials`. If the CLI says there are no
  credentials, or that they are "not filled in", tell the person how to set
  them up (plugin README, Jira credentials) and stop.

## Steps

1. **Decide which issues this session touched.** Use the session's own work:
   commits made, files changed, and what was discussed. Map each to a Jira
   issue key such as `SCRUM-12` (in a commit message, a branch name, or what
   the person said). Do not include issues the session did not work on. If a
   mapping is unclear, ask.

2. **Read their current state:** `jira-sync status <key> <key> ...`. It prints
   each issue's status, story points and the transitions available from where
   it stands. Base every change on what this prints, not on memory. Quote the
   keys if the shell could misread them; a plain key like `SCRUM-12` needs no
   quotes.

3. **Write the update file** at `<updates_dir>/<session>.json`, where
   `<updates_dir>` is `.jira.json`'s `updates_dir` (default
   `jira/session-updates`) and `<session>` is today's date plus a short topic,
   `YYYY-MM-DD-<topic>` (lowercase, hyphens, e.g. `2026-10-06-onboarding-flow`).
   The session id is printed at the end of every comment as
   `_jira-sync: <session>_`, and the comment already carries its own date, so a
   bare date tells the reader of the issue nothing; the topic says what the
   update was and names its file. Use a different topic for a second update on
   the same day, not `-2`. (A bare date still works; the dry-run only notes it.)

   ```json
   {"session": "YYYY-MM-DD-<topic>", "updates": [
     {"issue": "SCRUM-12", "note": "...", "status": "In Progress"}
   ]}
   ```

   Jira has no `% Done`. Progress on an issue is its status plus the comment.

   - `note` (required): what changed this session, what remains, and the
     evidence - a commit, a file, a measured result. Do not restate the issue's
     description. Do not invent figures. Write in the language the issue's
     existing comments use.
   - `status` (optional): the target status name, as Jira shows it (for
     example `In Progress` or `Done`). Give only the name; the tool finds the
     transition that leads there and reports an error, listing the statuses
     reachable from where the issue is now, if there is none. Set it only when the evidence
     supports a move; omit it otherwise. Move to a finished status (`Done` or
     the instance's equivalent) only when the work is finished and verified.
   - `story_points` (optional, a number of 0 or more): set only when the person
     gives a value, and never inferred from the work done. A story point is an
     estimate, not progress. Without a value from the person, leave it out and
     the issue's points stay as they are.
   - `transition_fields` (optional, an object): values for the fields the chosen
     transition asks for, keyed by the field's name as Jira shows it. A
     transition can require fields (for example a resolution); `jira-sync
     apply` reports an error naming each missing field and, where the field has
     a fixed list, the options it accepts, rather than sending an incomplete
     write. Ask the person for these values rather than guessing; the dry-run
     lists each field it will set, and its errors list what is missing and the
     accepted options. Values are text or numbers. A field of a type the tool
     cannot set (user, multi-select, version, rich text and the like) is
     reported as "field not supported, set it in Jira": tell the person, and
     they set it in Jira themselves.
   - `assignee` (optional): set it only when the person says who should own
     the issue - the person's display name exactly as Jira shows it (case does
     not matter), their email if Jira shows it, or `"me"` for the account
     running the command (also when they say "eu"/"assign it to me"). Never
     guess an assignee, and never derive one from git authors or commit
     history; if the person asks to reassign but it is unclear to whom, ask
     who. Leave the key out to keep the current assignee. The dry-run shows
     `assignee <current> -> <new>` (no line when it is already that person).
     A name that matches no user who can be assigned issues in the project is
     an error (not assignable) listing the users the search found; a name two
     users share is ambiguous and is an error naming both, with their
     accountIds. Nothing is written while any of these stands - ask the
     person, fix the file and dry-run again.

4. **Dry-run:** `jira-sync apply <file>`. If it reports errors, fix the file
   (asking the person for any missing value) and dry-run again. Then show the
   person the complete output, unedited.

5. **Stop and ask:** "Write these N updates to Jira?" Only an unambiguous yes
   to the whole set counts. If the person changes or drops any row, edit the
   file, dry-run again, and ask again. Never run `--write` without this yes.

6. **Write:** `jira-sync apply <file> --write`, and show the report unedited.
   If it stopped part-way, explain why from the report. Resume after a stop
   only by re-running the dry-run and asking again before writing - never by
   re-running `--write` straight away. If the file is unchanged and the cause
   is outside it (network, VPN), the dry-run will show the same plan, and once
   the person says yes, `--write` skips the issues already finished. If the
   file has to change, that is a new update: dry-run again, show it, and ask
   again before any `--write`. An `assignee was sent as ... but reads back
   as ...` error means Jira dropped the assignee (usually the field is not on
   the issue's edit screen); an error saying Jira refused the assignee names
   what was applied and what was not. Either way the comment was not written:
   tell the person, and with their agreement remove `assignee` from that row
   (they assign the issue in Jira), then dry-run again and ask again.

7. **Offer to commit the update file** on its own, so the repository records
   what each session reported. Commit it only if the person agrees.
