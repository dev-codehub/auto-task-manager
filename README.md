# auto-task-manager (redmine-sync, jira-sync)

Redmine and Jira Cloud task management from Claude Code: two skills for each
tracker, all dry-run first, written only after you say yes.

**`redmine-session-close`** — at the end of a working session, writes one
update per issue the session touched: a comment, and optionally `% Done` and
status.

**`redmine-backlog`** — creates features, user stories and tasks from a JSON
plan file, relates issues to each other, repairs parents, and updates
descriptions on request.

**`jira-session-close`** and **`jira-backlog`** — the same two jobs for Jira
Cloud (see [Jira](#jira)): one comment per issue the session touched plus an
optional status move and story points, and epics, stories and sub-tasks
created from a plan file.

Every write, in any of the skills, is read back, because the tracker can
accept a change and silently ignore a field your role may not set.

Which tracker a skill uses is decided by the repository: `.redmine.json` for
the Redmine skills, `.jira.json` for the Jira skills. If a repository has both,
the skills stop and ask which tracker you mean.

Jira support is for **Jira Cloud** (`https://<site>.atlassian.net`) only; Jira
Data Center and Server are not supported. Release notes: [CHANGELOG.md](CHANGELOG.md).

**Where to start:** [Install](#install) (Claude Code or Codex), then
[Redmine](#redmine) or [Jira](#jira) for credentials, the per-project config
file and the commands. [Redmine and Jira side by side](#redmine-and-jira-side-by-side)
compares them. First time on a real tracker: [TESTING.md](TESTING.md) (in
Portuguese). Problems: the troubleshooting table of your tracker.

## Install

Setup has three parts, whichever tool you use: **(1)** install the plugin (this
section), **(2)** give it your credentials, once per person, and **(3)** put a
config file in each project. Parts 2 and 3 depend on the tracker:
[Redmine](#redmine) or [Jira](#jira).

Requires **Python 3.9+** (standard library only, nothing to install). Run
`python3 --version` to check. The commands are Python scripts with a `python3`
shebang: developed and used on macOS, and the same on Linux. Native Windows is
not tested (the scripts are not `.exe`/`.cmd`); use WSL there.

### Claude Code

Pick one:

- **Your organization's plugin library.** If your organization published the
  plugin on claude.ai, install it from the library; its page shows the exact
  steps for your organization. This is how most people get it. (Publishing it
  is described in [Publishing to an organization](#publishing-to-an-organization).)
- **The marketplace in this repository:**

  ```
  /plugin marketplace add dev-codehub/auto-task-manager
  /plugin install auto-task-manager@auto-task-manager
  ```

- **A local copy**, for testing: `claude --plugin-dir path/to/auto-task-manager`.

While the plugin is enabled the four skills load by themselves, and they run
the CLIs (`redmine-sync`, `redmine-backlog`, `jira-sync`, `jira-backlog`) from
the plugin's `scripts/` folder by full path, so there is nothing to put on PATH.
To run a CLI yourself, use its path inside the plugin folder, or add `scripts/`
to PATH as described for Codex below.

### Codex (ChatGPT Codex CLI)

Codex reads the same `SKILL.md` files through the open
[Agent Skills](https://agentskills.io) format, but it does not install plugins,
so two things are done by hand, once.
Get the plugin by cloning this repository or unzipping a release, then:

1. **Put `scripts/` on PATH** (add the line to your shell profile to keep it):

   ```bash
   export PATH="$PATH:/path/to/auto-task-manager/scripts"
   redmine-sync --version     # also: redmine-backlog, jira-sync, jira-backlog
   ```

2. **Make the skills visible to Codex.** Codex scans `.agents/skills` from the
   folder you run it in up to the repository root, and `$HOME/.agents/skills`
   for every project. Choose either:

   ```bash
   # for every project (without a .redmine.json / .jira.json the skills stop)
   mkdir -p ~/.agents/skills
   for s in redmine-session-close redmine-backlog jira-session-close jira-backlog; do
     ln -s /path/to/auto-task-manager/skills/$s ~/.agents/skills/$s
   done

   # or for one project only
   mkdir -p path/to/project/.agents
   ln -s /path/to/auto-task-manager/.agents/skills path/to/project/.agents/skills
   ```

   Restart Codex if it was already open. Inside this repository's own folder
   the skills are found with no step 2, because `.agents/skills` is here.

[AGENTS.md](AGENTS.md) is the same instructions in the form Codex reads when
it works on this repository itself.

### What differs between the two tools

| | Claude Code | Codex |
|---|---|---|
| The four skills | Loaded with the plugin | Linked into `.agents/skills` (step 2) |
| How the skills run the CLIs | By full path in the plugin's `scripts/` folder | By name, after you add `scripts/` to PATH (step 1) |
| Install and update | `/plugin ...` or the organization library | Clone, or unzip a release, and update by hand |
| Credentials and `.redmine.json` / `.jira.json` | Identical | Identical |
| Dry run, your yes, read-back after every write | Identical | Identical |
| Where to run it | The project folder you open Claude Code in | The project folder you run `codex` in |

## Redmine

The Redmine skills are `redmine-session-close` (CLI `redmine-sync`) and
`redmine-backlog` (CLI `redmine-backlog`). Redmine credentials and the
per-repository file follow; the Jira equivalents are under [Jira](#jira).

### Redmine credentials

Once per person. Either export `REDMINE_API_KEY`, or store the
key (from *My account* → *API access key* in Redmine) alone in a file:

```bash
mkdir -p ~/.config/redmine-sync
printf '%s\n' 'YOUR-KEY' > ~/.config/redmine-sync/credentials
chmod 600 ~/.config/redmine-sync/credentials
```

The CLI refuses to read that file if others can read it. If `REDMINE_API_KEY`
is set it is used; otherwise the file is. Skills never read this file or ask for
its contents, and never print the key. The REST API must be enabled by your
Redmine administrator (*Administration → Settings → API*), or the key is
rejected.

### `.redmine.json` (configuration)

Per repository, commit one at its root (`redmine.example.json` is a
copy-and-fill template: replace every value that starts with `PREENCHE:`, and
delete the `required_fields_on_close` block unless your instance needs it):

```json
{
  "url": "https://redmine.example.org",
  "project": "your-project-identifier",
  "text_format": "textile",
  "issue_key": "subject_prefix",
  "updates_dir": "redmine/session-updates",
  "required_fields_on_close": [
    {"id": 1, "key": "reviewed", "name": "Reviewed", "values": ["Yes", "No"]}
  ]
}
```

`project` is the identifier in the project's URL. `text_format` is `textile` or
`markdown`, matching your instance. `issue_key` is `subject_prefix` (issues are
named by the first word of their subject, e.g. `EX-01.2`) or `id_only`
(`#1042` only). `#number` always works.

| Key | Required | Default | Meaning |
|---|---|---|---|
| `url` | yes | - | Your Redmine root, e.g. `https://redmine.example.org`. A trailing slash is ignored. Plain `http` works but is warned about, because the API key then travels in cleartext. |
| `project` | yes | - | The project identifier, the part after `/projects/` in its URL. |
| `text_format` | no | `textile` | `textile` or `markdown`, matching the instance's *Text formatting* setting (*Administration → Settings → General*). Comments and descriptions are written in this syntax. |
| `issue_key` | no | `subject_prefix` | How issues are named: `subject_prefix` (first word of the subject, `EX-01.2`) or `id_only` (`#1042`). |
| `updates_dir` | no | `redmine/session-updates` | Where session-update files are written. |
| `required_fields_on_close` | no | none | Custom fields the instance makes mandatory when an issue closes at 100% done. Described next. |

Unknown keys are rejected, so a typo is caught rather than ignored.

`required_fields_on_close` is optional - leave it out unless your instance makes
a custom field mandatory when an issue closes at 100% done; without it nothing
changes. `id` is the field's numeric id (find it from a live issue that already
has the field set - there is usually no non-admin API for the definition list),
`name` is how Redmine labels it, `key` is what an update file's own
`custom_fields` object calls it, and `values` is every value the field accepts,
so a typo is caught before the write rather than as a live rejection.

`redmine-backlog` always matches a plan file's node ids against existing
issues by subject prefix (see below), so it refuses to run at all in a
repository configured with `issue_key: "id_only"`.

### Where `.redmine.json` and `.jira.json` go

Put the file in the **root of the project you work on**: the folder you open
Claude Code or Codex in, normally the one holding `.git`. One file per project.

- The tools look in the current folder, then in each parent folder, and use the
  **first one they find**. A file in a folder above your projects (your home
  folder, `~/Documents`) would therefore apply to every project below it: do
  not put it there.
- Several projects, or several trackers: give each project folder its own file,
  with that project's `url` and `project`. For a monorepo with several Jira or
  Redmine projects, put one file in each subfolder and work from inside it; the
  nearest file wins over one further up.
- Never put `.redmine.json` and `.jira.json` in the same folder (or have one
  above the other): the skills then stop and ask which tracker you mean.
- The file holds no secret (a URL and a project key), so it is safe to commit.
  Credentials live outside the repository, once per person.
- `--config path/to/file` makes a CLI use a specific file instead of searching.

### Commands: redmine-sync (session close)

```bash
redmine-sync status EX-01.2 '#1042'            # read-only
redmine-sync apply redmine/session-updates/2026-01-15-onboarding-flow.json          # dry run
redmine-sync apply redmine/session-updates/2026-01-15-onboarding-flow.json --write  # write
```

Re-running `--write` is safe: each comment carries a
`_redmine-sync: <session>_` line, and issues that already have it are skipped,
so an interrupted run resumes where it stopped.

Name the session `YYYY-MM-DD-<topic>` (e.g. `2026-01-15-onboarding-flow`): the
id is the only part of the marker a reader of the issue sees, and the comment
already carries its date. A bare date still works; the dry-run notes it.

An update file may set `custom_fields` on a row: `{"issue": "EX-01.2", "note":
"...", "status": "Closed", "done_ratio": 100, "custom_fields": {"reviewed":
"Yes"}}`, keyed by the `key` that `.redmine.json`'s `required_fields_on_close`
declares (never the numeric id or the display name). If a row closes an issue at
100% done and that config declares any such fields, `apply` - dry run or
`--write` - reports an error naming each missing field and the values it
accepts, and sends nothing. A value outside the declared list is also an error,
with the accepted ones listed. When the fields are complete they are sent in the
same request that closes the issue and checked on the read-back, like status and
% Done.

An update file looks like this (`redmine.update.example.json` is a starting
point); `issue` and `note` are required, `status`, `done_ratio`,
`custom_fields` and `assignee` optional and changed only when given. `status`
is the status *name* as Redmine shows it, in your instance's language, and
`done_ratio` is 0 to 100:

```json
{"session": "2026-01-15-onboarding-flow", "updates": [
  {"issue": "EX-01.2", "note": "...", "done_ratio": 60, "status": "In Progress"}
]}
```

A row may also set `assignee`: `{"issue": "EX-01.2", "note": "...", "assignee":
"Maria Silva"}`. See [Assignee](#assignee-redmine-and-jira) below. It is sent
in the request that carries the comment, and checked on the read-back. If
Redmine refuses it after the status already changed (for example because the
member's role cannot be assigned issues), the error says what was applied and
what was not, and asks you to remove `assignee` from that row and re-run.

### Commands: redmine-backlog (create, relate, repair)

A plan file describes what should exist — features, stories, tasks and the
relations between them:

```json
{
  "project": "your-project-identifier",
  "nodes": [
    {
      "id": "US-01",
      "subject": "US-01 A user story",
      "description": "...",
      "tracker": "User Story",
      "priority": "Normal",
      "parent": null,
      "target_version": "P1",
      "category": "SUPPORT",
      "estimated_hours": 3
    },
    {
      "id": "US-01.1",
      "subject": "US-01.1 A task under it",
      "description": "...",
      "tracker": "Task",
      "priority": "Normal",
      "parent": "US-01"
    }
  ],
  "relations": [
    {"type": "blocks", "from": "US-01.1", "to": "US-01.2"}
  ]
}
```

Required on every node: `id`, `subject`, `description`, `tracker`, `priority`
and `parent` (`null` for a top-level issue). Optional: `target_version`,
`category`, `estimated_hours` and `assignee`. `tracker`, `priority`,
`target_version` and `category` are names that must exist in the project; `plan`
reports an unknown one before anything is created. A relation may carry an
integer `delay` (days), meaningful for `precedes`. `redmine.plan.example.json`
is a starting point.

`id` is never sent to Redmine — there is no portable custom field for it. It
is matched against issues by requiring `subject` to start with that same
`id`; a plan re-applied later finds and skips what it already created. When the
subjects have no code of their own (for example only an emoji up front, so the
first word names many issues), make the `id` the **whole subject**
(`"id": "📗 Login do utilizador"`, `"subject": "📗 Login do utilizador"`):
it is then matched against the whole subject, with runs of spaces collapsed.
Two issues with the same whole subject are still reported as ambiguous. `parent`
and a relation's `from`/`to` are either another node's `id` in the same file,
or `"#1234"` for an issue that already exists. `type` is one of `relates`,
`duplicates`, `blocks`, `precedes`.

```bash
redmine-backlog plan <file>                            # read-only, validate
redmine-backlog apply <file>                            # dry run
redmine-backlog apply <file> --write                     # create
redmine-backlog fix-parents <file>                        # report only
redmine-backlog fix-parents <file> --write                 # fix
redmine-backlog update-descriptions <file> --only=ID,ID          # dry run
redmine-backlog update-descriptions <file> --only=ID,ID --write   # apply
```

`update-descriptions --write` refuses to run without `--only` — unlike
`apply`, it has no other safety net once it writes, so there is no default of
"every node in the file."

A node may set `assignee` (a member's name, or `"me"`); it is applied when the
issue is **created**, and ignored for a node whose issue already exists. See
[Assignee](#assignee-redmine-and-jira) below.

### Redmine troubleshooting

| Message contains | What to do |
|---|---|
| `no .redmine.json found` | You are not inside the project folder: `cd` into it, or pass `--config`. Create the file as described above. |
| `no API key` / `is readable by other users` | Set `REDMINE_API_KEY`, or create the credentials file and `chmod 600` it (see Redmine credentials). |
| `the API key was rejected` | Wrong or revoked key, or the REST API is disabled on the instance (*Administration → Settings → API*). |
| `project '...' does not exist or is not visible to you` | `project` must be the identifier from the project's URL, and your account must be a member. |
| `your role is not allowed to do this` | Your role in the project cannot do that action (set a status, assign, edit descriptions). Ask a project manager, or drop that field from the file. |
| `is plain http` (warning) | The key is sent in cleartext. Use `https` in `url` if the instance offers it. |
| `tracker '...' does not exist` / `priority '...' does not exist` | Use one of the names the message lists. |
| `custom field` errors naming a field | The instance requires it to close an issue: add it to `required_fields_on_close` and to the row's `custom_fields` (see above). |
| `cannot reach ...` | Network or VPN: re-run the same command; finished issues are skipped. |

### How far the Redmine side has been verified

The Redmine CLIs are developed against an in-memory fake of the REST API
(`tests/fake_redmine.py`) and every write is read back from the instance, so a
field Redmine silently ignored is reported as a failure. Instances differ in
workflows, roles, required custom fields and text format, so treat your first
run on your own instance as supervised: start read-only (`redmine-sync status`,
`redmine-backlog plan`) and check the result in the Redmine UI.
[TESTING.md](TESTING.md) has a checklist.

## Jira

The Jira skills are `jira-session-close` (CLI `jira-sync`) and `jira-backlog`
(CLI `jira-backlog`). They target Jira Cloud (REST API v3), authenticate with
your Atlassian account email and an API token, and work like their Redmine
counterparts: dry run first, `--write` only after your yes, every write read
back.

### Jira credentials

Once per person. Create an API token at
https://id.atlassian.com/manage-profile/security/api-tokens, then either export
`JIRA_EMAIL` and `JIRA_API_TOKEN`, or put both as `KEY=VALUE` lines in a file
only you can read:

```bash
mkdir -p ~/.config/jira-sync
printf '%s\n' 'JIRA_EMAIL=you@example.com' 'JIRA_API_TOKEN=YOUR-API-TOKEN' > ~/.config/jira-sync/credentials
chmod 600 ~/.config/jira-sync/credentials
```

The CLI refuses to read that file if others can read it. If both
`JIRA_EMAIL` and `JIRA_API_TOKEN` are set in the environment they are used;
otherwise the file is. A value that still starts with `PREENCHE:` is the
unfilled template and is reported as "not filled in", never sent. Skills never
read this file or ask for its contents, and never print the token.

### `.jira.json` (configuration)

Commit one at the repository root. The CLIs find the nearest one by walking up
from the current directory, or take a path with `--config path/to/.jira.json`.
`jira.example.json` is a copy-and-fill template whose unfilled values start
with `PREENCHE:`.

```json
{
  "url": "https://your-site.atlassian.net",
  "project": "PROJ",
  "updates_dir": "jira/session-updates",
  "story_points_field": "customfield_10016"
}
```

| Key | Required | Default | Meaning |
|---|---|---|---|
| `url` | yes | - | Your Jira Cloud site root, `https://<site>.atlassian.net`. A trailing slash is ignored. It must be `https` (plain `http` is accepted only for `localhost`, for tests), and the token is only ever sent to this host: a redirect is refused. |
| `project` | yes | - | The project key, the prefix of its issues (`PROJ` in `PROJ-123`). Also under *Project settings → Details*. |
| `updates_dir` | no | `jira/session-updates` | Where session-update files are written. |
| `story_points_field` | no | looked up by name | The id of the story points field, `customfield_` plus digits (usually `customfield_10016`). Without it the field is found by exact name (`Story Points` or `Story point estimate`); if the site has none, or several, anything that sets story points reports it and asks for the id. To find it: *Settings → Issues → Custom fields*, or open `https://<site>.atlassian.net/rest/api/3/field` while signed in. |

Unknown keys are rejected. A `url`, `project` or `story_points_field` that still
starts with `PREENCHE:` is reported as "not filled in".

### Commands: jira-sync (session close)

```bash
jira-sync status PROJ-12 PROJ-13             # read-only
jira-sync apply jira/session-updates/2026-10-06-onboarding-flow.json          # dry run
jira-sync apply jira/session-updates/2026-10-06-onboarding-flow.json --write  # write
```

`status` prints each issue's status, story points and the transitions
available from where it stands. Re-running `--write` is safe: each comment ends
with a `_jira-sync: <session>_` line, and issues that already have it are
skipped, so an interrupted run resumes where it stopped. Name the session
`YYYY-MM-DD-<topic>`, as for Redmine.

An update file:

```json
{"session": "2026-10-06-onboarding-flow", "updates": [
  {"issue": "PROJ-12", "note": "...", "status": "Done", "story_points": 3,
   "transition_fields": {"Resolution": "Done"}}
]}
```

- `issue` (required): a Jira issue key.
- `note` (required): the comment.
- `status` (optional): the target status *name*, as Jira shows it. The tool
  finds the transition that leads there; if there is none it reports an error
  listing the statuses reachable from where the issue is now.
- `story_points` (optional): a number of 0 or more. Jira has no `% Done`;
  story points take its place, and they change only when given - an issue's
  points are never inferred or touched otherwise.
- `assignee` (optional): a person's name, their email if Jira shows it, or
  `"me"`. See [Assignee](#assignee-redmine-and-jira) below. It is sent in the
  same request as the story points, before the comment.
- `transition_fields` (optional): values for fields the chosen transition asks
  for, keyed by the field's name as Jira shows it. A missing required field is
  an error naming it (and the accepted options, where the field has a fixed
  list) - on the dry run, before anything is sent. Supported types are text,
  number and single-option fields; a field of any other type (user,
  multi-select, version, rich text and the like) is reported as unsupported
  and must be set in Jira.

`jira.update.example.json` is a starting point. Status names are the ones your
workflow shows, in your site's language (for example `Concluído`), and a
workflow may offer several transitions to different statuses from anywhere.

### Commands: jira-backlog (create, link, repair)

```bash
jira-backlog plan <file>                            # read-only, validate
jira-backlog apply <file>                            # dry run
jira-backlog apply <file> --write                     # create
jira-backlog fix-parents <file>                        # report only
jira-backlog fix-parents <file> --write                 # fix
jira-backlog update-descriptions <file> --only=ID,ID          # dry run
jira-backlog update-descriptions <file> --only=ID,ID --write   # apply
```

The plan file has the same shape as Redmine's, with Jira's vocabulary:

```json
{
  "project": "PROJ",
  "nodes": [
    {"id": "EP-01", "subject": "EP-01 An epic", "description": "...",
     "type": "Epic", "parent": null},
    {"id": "US-01", "subject": "US-01 A story", "description": "...",
     "type": "Story", "priority": "Medium", "story_points": 5,
     "parent": "EP-01"},
    {"id": "US-01.1", "subject": "US-01.1 A sub-task", "description": "...",
     "type": "Sub-task", "parent": "US-01"}
  ],
  "relations": [
    {"type": "blocks", "from": "US-01.1", "to": "#PROJ-42"}
  ]
}
```

- A node's `id` is never sent to Jira; it is matched against existing issues by
  requiring the summary (`subject`) to start with it, so a plan re-applied later
  skips what it already created. When the summaries have no code of their own
  (for example only an emoji up front, so the first word names many issues),
  make the `id` the **whole summary**: it is then matched against the whole
  summary, in any case and with runs of spaces collapsed. `priority`, `story_points` and `assignee` are
  optional - left out, the project's default priority applies, no points are
  set and nobody is assigned.
- `type` is an issue type that exists in the project, and **type names differ
  per project and language** (one project has `Epic`, `Task` and `Subtask`,
  another `Story` and `Sub-task`). Run `jira-backlog plan <file>` with any name:
  an unknown type is reported together with the types the project has. A
  child's type must sit exactly one hierarchy level below its parent's (Epic >
  Task/Story > Subtask), and a Subtask needs a parent; both are plan errors, found
  before anything is created.
- `parent` and a relation's `from`/`to` are another node's `id` in the same
  file, or `#PROJ-123` (the `#` and the key) for an issue that already exists.
- A relation `type` is `relates`, `duplicates` or `blocks`; `from` blocks `to`.
  Jira has no `precedes`; a plan that uses it is rejected. The site's own link
  type names are used (`Blocks`, `Duplicate`, `Relates`); a site that renamed or
  removed one gets a plan error listing the types it has.
- Descriptions are written and read back only to check that one is present, not
  compared character by character; the report says so. `update-descriptions
  --write` refuses to run without `--only`, as in Redmine.
- `fix-parents --write` exits 1 when a fix did not land (usually the account may
  not change that issue's parent), unlike its Redmine counterpart.

`jira.plan.example.json` is a starting point for a plan file.

### How far the Jira side has been verified

Jira support was developed against an in-memory fake of the API
(`tests/fake_jira.py`) and then run against one Jira Cloud test site (issue
types Epic, Task and Subtask; a priority field with default Medium; a workflow
with the global transitions Backlog, In-progress, QA and Concluído, none of
them requiring fields). Confirmed on that site:

- creating an Epic, a Task and a Subtask with their parents, including an
  existing parent referenced as `#KEY`; priority; story points;
- all three link types (`blocks`, `relates`, `duplicates`), in the right
  orientation;
- descriptions as ADF (heading, ordered list, link, inline code, code block,
  bold);
- `update-descriptions` (dry run, `--write` requires `--only`, write);
- `fix-parents` (it reported a wrong parent, `--write` fixed it, and a repeat
  reported all correct);
- a session close of 3 rows with transitions forward and back (Backlog to
  In-progress and QA, Concluído back to In-progress) plus story points;
- re-running both CLIs straight away, which did nothing;
- the dry run catching an unknown type, a Subtask without a parent, a
  self-link, an unreachable status, `transition_fields` without a status, a
  missing issue, negative story points, a bad `url` and an unfilled
  `PREENCHE:` value.

Not yet seen on a live site: a transition that requires fields (for example
`Resolution`), clearing a field with `null`, team-managed versus
company-managed differences, workflows with required fields, and Jira's error
bodies beyond the cases above. Treat your first run on your own site as
supervised: start read-only and check the result in the Jira UI.
[TESTING.md](TESTING.md) has a checklist.

### Jira troubleshooting

| Message contains | What to do |
|---|---|
| `is not filled in` | A `PREENCHE:` placeholder is still in `.jira.json` or in the credentials; replace it. |
| `no Jira credentials` / `is readable by other users` | Set `JIRA_EMAIL` and `JIRA_API_TOKEN`, or create the credentials file and `chmod 600` it (see Jira credentials). |
| `is not a site address` / `is plain http` | Fix `url` in `.jira.json`: `https://<site>.atlassian.net`. |
| `the API token was rejected` | Wrong email or token, a revoked token, or an email that does not match the token (a wrong email shows it too): create a new token. |
| `type '...' does not exist in '...'; available: ...` | Use one of the listed type names. |
| `transition '...' requires '...'` / `field not supported, set it in Jira` | The transition needs a field: add it to `transition_fields` (the message lists the accepted options), or set it in Jira if its type is unsupported. |
| `no field named ... on this site` / `several story points fields` | Set `story_points_field` in `.jira.json` to the field's `customfield_` id. |
| `the issue may have been created` | A create ended in a network or server error: check Jira for the issue before re-running, and dry-run again first. |

## Redmine and Jira side by side

| | Redmine | Jira Cloud |
|---|---|---|
| Skills | `redmine-session-close`, `redmine-backlog` | `jira-session-close`, `jira-backlog` |
| CLIs | `redmine-sync`, `redmine-backlog` | `jira-sync`, `jira-backlog` |
| Config file | `.redmine.json` (`url`, `project`, ...) | `.jira.json` (`url`, `project`, ...) |
| Credentials | API key: `REDMINE_API_KEY` or `~/.config/redmine-sync/credentials` | Email + API token: `JIRA_EMAIL` / `JIRA_API_TOKEN` or `~/.config/jira-sync/credentials` |
| Instance | Any Redmine with the REST API enabled | Jira Cloud (`*.atlassian.net`) only |
| Session close | comment, `% Done`, status | comment, status, story points |
| Progress measure | `done_ratio` 0-100 | `story_points` (Jira has no `% Done`) |
| Status change | status name | status name; the tool finds the transition and asks for `transition_fields` when one needs a field |
| Issue kinds in a plan | `tracker` (Feature, User Story, Task...) | `type` (Epic, Story/Task, Sub-task...), exactly one hierarchy level below the parent |
| Plan-node fields | `priority` (required), `target_version`, `category`, `estimated_hours`, `assignee` | `priority`, `story_points`, `assignee` (all optional) |
| Relations | `relates`, `duplicates`, `blocks`, `precedes` (with `delay`) | `relates`, `duplicates`, `blocks` (no `precedes`) |
| Text format | `textile` or `markdown` per `.redmine.json` | Markdown-like text converted to Atlassian Document Format |
| Description read-back | Compared | Checked only for presence |
| `fix-parents --write` when a fix fails | exits 0 | exits 1 |
| Re-run marker | `_redmine-sync: <session>_` | `_jira-sync: <session>_` |
| Required custom fields on close | `required_fields_on_close` | `transition_fields` |

Everything else is shared: dry run first, `--write` only after your yes, every
write read back, re-runs never duplicate, and a repository with both config
files makes the skills stop and ask which tracker you mean.

## Assignee (Redmine and Jira)

`assignee` is an optional key on an update-file row (an existing issue) and on a
plan-file node (applied only when the issue is created). It works the same way
in both trackers:

- **Only when you ask.** The skills set it only when you name the person (or say
  "me"); they never guess it, and never take it from git authors or commit
  history. A row or node without `assignee` leaves the assignment alone.
- **The value** is the person's name exactly as the tracker shows it (case does
  not matter), or `"me"` for your own account. Jira also accepts an email, but
  only when Jira shows it (it is often hidden).
- **Who can be chosen.** In Redmine, the members of the project (the tool does
  not use the admin-only user list). In Jira, the users who can be assigned
  issues in that project. Groups, apps and inactive accounts are not offered.
- **Never picks for you.** A name with no match, or with more than one, is an
  error that lists the candidates, and nothing is written. Fix the name and run
  again.
- **Dry run and read-back.** The dry run shows `assignee <current> -> <new>`
  (nothing when the issue already has that person). After the write the tool
  reads the issue back; if the tracker silently ignored the assignee, that is
  reported as a failure.
- **Creating issues.** In Jira, the project's create screen must offer the
  assignee field; if it does not, a node that sets `assignee` is a plan error
  naming the node.

No dates are ever sent: neither start dates, due dates nor creation dates, in
either tracker. (Redmine may fill the start date itself, depending on the
instance's settings; Jira sets the creation date itself.)

## What it will not do

Change anything you did not ask for. Assignees change only when a row or node
names one; start, due and creation dates are never sent; time entries are not
touched; custom fields only where described above (the Redmine `custom_fields`
when closing, the Jira story points and transition fields). None of the skills
ever edits a description as a side effect of something else — the session-close CLIs only
ever post a comment, and the backlog CLIs only touch a description when asked
for by name with `--only`.

## Publishing to an organization

For maintainers. On a Team or Enterprise plan an organization owner decides
whether members may publish plugins and whether a submission is reviewed first;
once approved, the plugin appears in the organization's plugin library on
claude.ai, where an owner sets who can install it.

1. Bump the version in `.claude-plugin/plugin.json`,
   `.claude-plugin/marketplace.json` and `redmine_sync/__init__.py` (a test
   keeps the three equal), and move the `Unreleased` notes in
   [CHANGELOG.md](CHANGELOG.md) under the new version.
2. Run the tests (see Development) and `claude plugin validate .`.
3. Publish the plugin folder (the one holding `.claude-plugin/plugin.json`).
   What is sent is every file `.gitignore` does not exclude; symbolic links stay
   on your machine, so the `.agents/skills` links (used by Codex) are not part
   of the upload.
4. An update reaches the organization only when you publish again.

Codex users do not get the plugin from the library; they clone the repository
or unzip a release (see [Codex](#codex-chatgpt-codex-cli)).

## Development

```bash
python3 -m unittest discover -s tests -v
```

Python 3.9+, standard library only. The tests run against in-memory fakes of
Redmine (`tests/fake_redmine.py`) and Jira (`tests/fake_jira.py`). See
[CONTRIBUTING.md](CONTRIBUTING.md). Security issues: [SECURITY.md](SECURITY.md).
