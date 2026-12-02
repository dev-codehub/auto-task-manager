# Security

## What this plugin handles

The plugin sends requests to your Redmine instance or Jira Cloud site with
your own credentials. It has no server of its own and sends nothing anywhere
else.

- **Credentials** live outside the repository: an environment variable, or a
  file in `~/.config/redmine-sync/` or `~/.config/jira-sync/` that the CLI
  refuses to read unless only you can read it (mode 600). The skills never read
  these files, never ask for their contents and never print a key or token.
- **Where they are sent.** The key or token goes only to the `url` in the
  project's `.redmine.json` / `.jira.json`. Both CLIs refuse redirects, so a
  key cannot be forwarded to another host. Jira requires `https`; Redmine
  accepts plain `http` but warns, because the key then travels in cleartext.
- **Writes.** Every command is a dry run unless `--write` is given, the skills
  run `--write` only after the person says yes to the dry-run output, and each
  write is read back and checked. Nothing is deleted.
- **Config files hold no secret** (a URL and a project key) and are meant to be
  committed.
- **Dependencies.** None: the CLIs use the Python 3 standard library only.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Report it privately
through the repository's *Security → Report a vulnerability* page on GitHub
(https://github.com/dev-codehub/auto-task-manager/security/advisories/new),
with what you found, how to reproduce it and the version
(`jira-sync --version`). You will get an answer and, if it is confirmed, a fix
and a note in [CHANGELOG.md](CHANGELOG.md).

If a key or token may have leaked (pasted in a chat, committed, printed in a
log), revoke it in Redmine or at
https://id.atlassian.com/manage-profile/security/api-tokens and create a new
one.
