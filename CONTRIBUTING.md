# Contributing

Thanks for helping. The plugin is small and deliberately conservative: it
writes to a tracker, so changes are judged first on whether they keep that safe.

## Ground rules

- **Dry run first, `--write` only after approval, every write read back.** A
  change must not weaken any of the three, in the CLIs or in the skills'
  instructions.
- **Python 3.9+, standard library only.** No third-party dependencies.
- **Redmine and Jira stay in step.** A feature that exists in one tracker should
  exist in the other, or the README's side-by-side table says why not.
- **No secret in the repository, the tests or the examples.** Use
  `PREENCHE:` placeholders and `example.com`-style hosts.
- **The skills are instructions, so their safety rules are tested**
  (`tests/test_skill.py`, `tests/test_jira_skill.py`, `tests/test_backlog_skill.py`).
  Changing a rule in a `SKILL.md` means changing its test.
- **Documentation moves with the code.** A new key, flag or message goes into the
  README (and its tables), the example files and the CHANGELOG in the same
  change. `tests/test_examples.py` keeps the example files parseable.

## Layout

| Path | What it is |
|---|---|
| `skills/<name>/SKILL.md` | The four skills (one copy, read by Claude Code and Codex) |
| `.agents/skills/` | Symbolic links to `skills/`, for Codex |
| `scripts/` | The four CLI entry points (not `bin/`: claude.ai rejects a top-level `bin/` in an organization plugin) |
| `redmine_sync/`, `jira_sync/` | The CLIs' code |
| `tests/` | Unit tests, against in-memory fakes of both trackers |
| `*.example.json` | Templates the README points to |
| `.claude-plugin/` | Claude Code plugin and marketplace manifests |

## Running the tests

```bash
python3 -m unittest discover -s tests -v
claude plugin validate .
```

## Versions

`plugin.json`, `marketplace.json` and `redmine_sync/__init__.py` carry the same
version (a test checks it). Note changes under `Unreleased` in
[CHANGELOG.md](CHANGELOG.md) as you make them.

## Live trackers

The tests never need a real tracker. To try a change on a real one, use a test
project, start read-only, and follow [TESTING.md](TESTING.md). Never paste a key
or token into an issue, a pull request or a chat.
