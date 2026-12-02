---
name: redmine-session-close
description: Use at the close of a working session to report progress to Redmine - one comment per issue the session touched, plus % Done and status where the evidence supports it. Always shows a dry-run first and writes only after the person explicitly approves it.
---

# Redmine session close

Report what this session did to the Redmine issues it touched. You prepare the
update; the person approves it; only then is anything written.

## Before you start

- The CLI is `redmine-sync`, a script in this plugin's `scripts/` folder. In
  Claude Code run it as `${CLAUDE_PLUGIN_ROOT}/scripts/redmine-sync` (the plugin's
  folder, filled in when this skill loads; quote it, the path may contain
  spaces); where this repository's
  `scripts/` is on PATH (Codex, after the README's setup), plain `redmine-sync`
  works. Every command below is written as `redmine-sync`: use whichever of the
  two forms runs here. If it is not found, say so and stop - see the plugin
  README for setup.
- `.redmine.json` must exist in the repository (root or a parent directory). If
  it does not, stop and tell the person it needs `url` and `project`; see the
  plugin README. Do not guess either value.
- **Never read, print, echo or ask for the API key**, and never open
  `~/.config/redmine-sync/credentials`. If the CLI says there is no key, tell the
  person how to set one up (README, "Credentials") and stop.

## Steps

1. **Decide which issues this session touched.** Use the session's own work:
   commits made, files changed, and what was discussed. Map each to an issue key
   — a subject prefix or `#number`, as `.redmine.json`'s `issue_key` allows. Do
   not include issues the session did not work on. If a mapping is unclear, ask.

2. **Read their current state:** `redmine-sync status <key> <key> ...`. Base
   every change on what this prints, not on memory. Quote `#number` keys
   (`'#1042'`): unquoted, the shell reads `#` as the start of a comment and the
   key silently disappears.

3. **Write the update file** at `<updates_dir>/<session>.json`, where `<session>`
   is today's date plus a short topic, `YYYY-MM-DD-<topic>` (lowercase, hyphens,
   e.g. `2026-10-06-p2-diagnostics`). The session id is printed at the end of
   every comment as `_redmine-sync: <session>_`, and the comment already carries
   its own date, so a bare date tells the reader of the issue nothing; the topic
   says what the update was and names its file. Use a different topic for a second
   update on the same day, not `-2`. (A bare date still works; the dry-run only
   notes it.)

   ```json
   {"session": "YYYY-MM-DD-<topic>", "updates": [
     {"issue": "KEY", "note": "...", "done_ratio": 60, "status": "In Progress"}
   ]}
   ```

   - `note` (required): what changed this session, what remains, and the
     evidence — a commit, a file, a measured result. Do not restate the issue's
     description. Do not invent figures. Write in the language the issue's
     existing comments use, in `.redmine.json`'s `text_format`.
   - `done_ratio` and `status` (optional): only when the evidence supports a
     change; omit them otherwise. Use `Closed` (or the instance's equivalent)
     only when the work is finished and verified.
   - `custom_fields` (optional, an object): only for the fields declared in
     `.redmine.json`'s `required_fields_on_close`, keyed by their `key` there
     (never by the field's numeric id or its display name). If this instance
     declares any and the update closes an issue at 100% done, `redmine-sync
     apply` reports an error naming the missing field(s) and the values each
     accepts, rather than sending an incomplete write - fill them in and
     dry-run again. Ask the person for the values rather than guessing; the
     dry-run lists each field it will set, and its errors list what a field
     accepts.
   - `assignee` (optional): set it only when the person says who should own
     the issue - a project member's name exactly as Redmine shows it (case
     does not matter), or `"me"` for the person running the command (also when
     they say "eu"/"assign it to me"). Never guess an assignee, and
     never derive one from git authors or commit history; if the person asks to
     reassign but it is unclear to whom, ask who. Leave the key out to keep the current
     assignee. The dry-run shows `assignee <current> -> <new>` (no line when it
     is already that person). A name that is not a member of the project is an
     error that lists the members; a name two members share is ambiguous and is
     an error naming both ids; `"me"` when you are not a member is an error too.
     Nothing is written while any of these stands - ask the person, fix the
     file and dry-run again.

4. **Dry-run:** `redmine-sync apply <file>`. If it reports errors, fix the file
   and dry-run again. Then show the person the complete output, unedited.

5. **Stop and ask:** "Write these N updates to Redmine?" Only an unambiguous yes
   to the whole set counts. If the person changes or drops any row, edit the
   file, dry-run again, and ask again. Never run `--write` without this yes.

6. **Write:** `redmine-sync apply <file> --write`, and show the report
   unedited. If it stopped part-way, explain why from the report. If the file
   is unchanged and the cause is outside it (network, VPN), re-run the same
   command - finished issues are skipped automatically. If the file has to
   change, that is a new update: dry-run again, show it, and ask again before
   any `--write`.

7. **Offer to commit the update file** on its own, so the repository records
   what each session reported. Commit it only if the person agrees.
