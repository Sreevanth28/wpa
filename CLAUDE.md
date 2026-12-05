# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What This Is

WPA is a Python CLI tool for WordPress automation via the REST API. It manages posts, pages, users, and media. Distributed on PyPI as `wpa`.

WPA is a client-side automation tool (not a wp-cli replacement). It covers the subset of WordPress management exposed by the REST API — primarily content and user management. Command names follow wp-cli conventions where possible (`wp post list` → `wpa post list`).

## Commands

```bash
# Install for development
pip install -e '.[dev]'

# Run all tests with coverage
pytest --cov=wpa --cov-report=term-missing --cov-fail-under=98

# Run a single test file
pytest tests/test_user.py

# Run a single test
pytest tests/test_user.py::TestUserList::test_user_list_success

# Lint
ruff check .
ruff format --check .
```

CI runs on ubuntu/macos/windows across Python 3.10, 3.11, 3.12, 3.13, plus a weekly scheduled run on `main` to catch dependency drift. The required status check is `test (ubuntu-latest, 3.12)`, which also runs the bandit/pip-audit security step.

## Architecture

**Entry point**: `wpa/cli.py` — argparse-based CLI with subcommands (`publish`, `post list/get/create/update/delete`, `page list/get/create/update/delete`, `site add/list`, `user list/get/create/update/delete/set-role`, `media list/get/import/delete`, `comment list/get/create/update/delete/approve/unapprove/spam/unspam/trash/count`, `term list/get/create/update/delete` plus `category`/`tag` aliases, `plugin list/get/activate/deactivate`, `menu list/get/create/delete` with `item` and `location` sub-groups, `widget list/get/update/deactivate/delete`, `option list/get/update`, `sidebar list`, `taxonomy list/get`, `post-type list/get`, `block list/get`, `theme list/get`, `api discover`).

**Modules**:
- `cli.py` — Command parsing, dispatches to other modules. Leaf commands bind a handler via `set_defaults(func=...)`; a bare group (`wpa plugin`, `wpa menu item`) has none, and `main()` prints that group's help via `_group_parser()` — new groups need no guard. Every `get` parser takes the `_get_parser()` parent (`--raw`) and renders through `_format_get_output()`. Commands that read content or a password from stdin read it **before** resolving the site, then call `_client_after_stdin()`, which turns the `EOFError` from an unanswerable site prompt into a one-line "Pass --site" error
- `api.py` — Shared REST client (`WPApiClient`). All HTTP requests go through this module — only module that imports `requests`
- `config.py` — Site credential management using XDG_CONFIG_HOME (`~/.config/wpa/<site>/.env`). Enforces HTTPS for public IPs, allows HTTP for private networks and local TLDs (`.lan`, `.local`, `.test`, `.internal`)
- `exceptions.py` — Custom exceptions (`WPApiError`, `WPConnectionError`, `WPTimeoutError`) replacing `sys.exit(1)` pattern
- `post.py` — Post CRUD operations against `/wp-json/wp/v2/posts`. Supports filtering by status, author, category, tag, search. `read_stdin_content()` backs every `--stdin` content flag (`post`/`page` `create`/`update`; HTML from stdin; empty input rejected)
- `page.py` — Page CRUD operations against `/wp-json/wp/v2/pages`. Supports filtering by status, search, parent
- `publish.py` — Parses YAML frontmatter from markdown files, converts to HTML, creates pages via `WPApiClient`. Default status is `draft`. `parse_markdown("-")` reads the document from stdin, which backs `publish -`, `page create -` and `post create --file -`
- `user.py` — User CRUD operations against `/wp-json/wp/v2/users`. Uses `WPApiClient` for all requests. Supports `list`, `get`, `create`, `update`, `delete`, and `set-role` (shortcut for changing a user's role). `read_password_stdin()` backs `user create --password-stdin` (first line; read before site selection)
- `media.py` — Media CRUD operations against `/wp-json/wp/v2/media`. Uses `WPApiClient` for all requests. Supports `list` (with `--media-type`/`--mime-type` filters), `get`, `import` (multipart upload from a local file with optional title/alt-text/caption/description/post), and `delete` (trash-aware, `--force` to permanently delete)
- `comment.py` — Comment CRUD and moderation against `/wp-json/wp/v2/comments`. Supports `list` (filter by post, status, parent, author email, search), `get`, `create`, `update`, `delete` (trash-aware, `--force` to permanently delete), plus moderation shortcuts `approve`, `unapprove`, `spam`, `unspam`, `trash`, and `count` (per-status totals via the `X-WP-Total` header)
- `term.py` — Taxonomy term CRUD against `/wp-json/wp/v2/{categories,tags,<custom>}`. One module handles built-in taxonomies (`category` → `categories`, `post_tag` → `tags`) and custom taxonomies (passed through by slug). The CLI exposes `wpa term --taxonomy <slug>` plus thin `wpa category` / `wpa tag` aliases that pre-set the taxonomy. Term `delete` is always permanent (the REST API does not support trashing terms).
- `plugin.py` — Plugin management against `/wp-json/wp/v2/plugins`. `list` (`--status`/`--search`; the collection is not paginated), `get`, `activate`, `deactivate`. Identifiers accept `folder/file`, `folder/file.php`, or bare slugs; segments validated via `build_endpoint`. Install/delete deliberately unimplemented (#41 follow-ups)
- `menu.py` — Nav menu management against `/wp-json/wp/v2/{menus,menu-items,menu-locations}` (classic menus). Menu CRUD (delete force-only), item CRUD (`add` infers `custom`/`post_type`/`taxonomy` type from flags), read-only location listing. Menu items publish immediately (structure, not content). `resolve_menu_arg()` merges the positional menu ID and `--menu` for `item list`/`item add`
- `widget.py` — Classic widget management against `/wp-json/wp/v2/widgets`. `list`/`get` (status synthesized from sidebar; `get` flattens instance settings), `update` (move and/or `--instance-json`), `deactivate` (move to `wp_inactive_widgets`), `delete` (default parks inactive, `--force` removes). No `widget add` — per-type instance schemas
- `option.py` — Registered-settings management against `/wp-json/wp/v2/settings` (single object, not a collection). `list`/`get`/`update` with JSON-typed value parsing; existence-checked before writes so unknown names get the `show_in_rest` explanation
- `sidebar.py` — Read-only sidebar listing against `/wp-json/wp/v2/sidebars`
- `taxonomy.py` / `post_type.py` — Read-only introspection of `/wp-json/wp/v2/{taxonomies,types}`. Both endpoints return slug-keyed objects (not arrays, not paginated); rows synthesized and sorted by slug
- `block.py` — Read-only block-type introspection against `/wp-json/wp/v2/block-types`. `list --namespace` scopes; `get` takes namespaced names (`core/paragraph`) split into two `build_endpoint`-validated segments
- `theme.py` — Read-only theme info against `/wp-json/wp/v2/themes`. `--status` filter; stylesheets capped at two segments (`parent/child`). Listing all themes requires `switch_themes`
- `discover.py` — REST surface discovery via the `/wp-json/` root index (`api discover`). Uses `WPApiClient.get_root()` — the one fixed-URL request outside the wp/v2 prefix, still flowing through `_request()` so all client guards apply; `_fields` narrowing keeps responses small
- `formatter.py` — Shared output formatting (table, json, csv, tsv) with column selection via `--fields`, plus `--ids`, `--count`, `--field` output modifiers

**Global flags**: `--debug` (HTTP request/response details) available on all commands. `--site` selects a named site config. `--raw` on every `get` command prints the unflattened API response as JSON (each module's `get_x(..., raw=True)`).

**Output streams**: stdout carries data only. Diagnostics (`--debug`, the HTTP-on-LAN warning, the `Using site:` notice, the multi-site selection menu and prompt, and every `Error:`/`Warning:` message) go to stderr so machine-readable output stays parseable. In `cli.py` print errors with `_error()`; `tests/test_error_stream.py` fails on any `print("Error...")` or `print("Warning...")` without `file=` (#94, #98).

**Tests**: All in `tests/`, use `unittest.mock` to mock HTTP requests. No live WordPress connection needed.

## Key Conventions

- Python 3.10 minimum — ruff targets `py310`
- Version string lives in `wpa/__init__.py` only — `pyproject.toml` reads it via `dynamic = ["version"]`
- Lint/audit tools (ruff, bandit, pip-audit) are pinned exactly in the `dev` extra; bump deliberately and fix new findings in the same PR. Runtime deps stay unpinned (upper-bound only known-broken releases)
- Branch protection on `main` — use feature branches + PRs
- Command names follow wp-cli conventions (see design principle 4.1 in the PRD)
- Default status for content creation is always `draft`
- HTTPS enforced for public addresses; HTTP allowed only for private/LAN
- Security audits: `bandit` (static analysis) and `pip-audit` (dependency vulnerabilities) run in CI on every PR
- Agent sessions (local or cloud): `.claude/settings.json` denies publishing releases, running workflows (via `gh` or the GitHub MCP tools), admin-override merges, force pushes, pushes to `main` or tags, and reading `.env`. An agent may merge a feature PR only under the conditions in Release Workflow step 6; the release PR, tags, and releases are human steps. A Stop hook (`.claude/hooks/check-before-stop.sh`) runs ruff, the format check, and the full suite with the 98% coverage floor before a session ends

## Release Workflow

Every release follows this arc. Steps 1–3 are planning, 4–6 repeat per PR, 7–13 close the release.

1. **Collect** — capture bug reports, feature requests, and audit findings as GitHub issues as they arise.
2. **Select** — group issues into a release using the PRD roadmap as the guide. Create a GitHub
   milestone `vX.Y.Z` and attach the selected issues, so release scope is visible on GitHub and the
   retro can check shipped-vs-selected from the record. Apply the semver gate: any compatibility
   break (interpreter floor, removed flag, changed default) makes it a minor release. Each selected
   issue that adds or changes a command, flag, or argument states the wp-cli equivalent (or "none")
   and the shape wpa will use, so a departure from wp-cli is decided here, not argued in the PR.
3. **Plan** — organize the work into distinct, reviewable PRs. Prefer independent PRs merged in
   sequence over stacked PRs — stacked PRs get no CI until rebased onto main, so a stack flies
   blind until its base merges. Size gate: if a release exceeds ~4 PRs that touch the request path,
   credentials, or input validation, consider splitting it into two releases — audit quality
   dilutes with diff size, and security-sensitive work deserves undivided audit attention. Small
   fixes outside those areas do not count toward the gate. Get the plan approved before
   implementation starts.
4. **TDD loop (per PR)** — write failing tests for the new behavior first, implement until GREEN,
   refactor. Coverage stays ≥98%; only thin CLI adapter functions may use `# pragma: no cover`.
   **Out-of-scope findings become issues before the PR is opened.** Anything noticed and
   deliberately left out — a neighbouring bug, a gap the issue did not cover, a follow-up
   enhancement — is filed as a GitHub issue: reproduced against `main` first, with the
   reproduction in the issue. The PR body lists each one by issue number under "Not in this PR";
   describing a finding there without an issue number is not enough, because PR prose is not
   tracked. Do not attach these issues to the milestone — release scope is a human decision
   (step 2).
5. **CI green (per PR)** — full matrix passes, including ruff, bandit, and pip-audit. Timing notes:
   `gh pr checks <n> --watch` reports "no checks" if run within seconds of PR creation — wait ~30s
   first. Stacked PRs (base ≠ main) get no CI runs at all until rebased onto main after their base
   merges; ci.yml only triggers on PRs targeting main.
   **Combined-state check** — once every PR for the release is open, and before the first merge,
   merge all the release's branches into a scratch copy of `main` and run lint, bandit, and the
   full suite there. PRs that are each green can still conflict or break together; fix what this
   finds on the branches, not at merge time.
6. **Merge (per PR)** — merge-commit strategy (not squash). Surface discovered smells as new issues
   rather than widening the PR. An agent session may merge a PR itself when every condition below
   holds; if one does not, it stops and says which:
   - the PR closes an issue attached to the release milestone (a human selected that scope in
     step 2), and it is not the release PR (step 11);
   - the branch is up to date with `main` and the **full** CI matrix is green on that head commit —
     all six jobs, not only the required check;
   - there are no unresolved review threads and no requested changes;
   - the diff does not touch `.github/workflows/`, `.claude/`, `CLAUDE.md`, or `pyproject.toml`.
     Changes to CI, agent guardrails, this workflow, or dependencies need a human merge.

   Merge one PR at a time: merge, update the next branch from `main`, wait for CI on the new head,
   then merge that one. Two PRs can each be green alone and still break together, so a green run
   from before the last merge does not count. Stop at the first red check or merge conflict and
   report it. Never bypass branch protection, skip or weaken a test, or re-run CI to get green.
   Enabling GitHub auto-merge on a PR is equivalent, provided the same conditions hold.
7. **Security audit** — human review of the full release diff (not just tool output), through three
   lenses: (a) round-trip symmetry — everything writable must be readable (a `get` that hides what
   `update` replaces is a bug); (b) input-type validation wherever user-supplied data crosses a
   type boundary (YAML/JSON → API payload); (c) the classic pass — injection, authz, secrets,
   error-message leakage. File findings as issues; fix release-blockers now, schedule the rest.
8. **Regression** — full suite + lint + audit tools on the final merged state. When the release
   touches the request path and a staging site is available, also run
   `examples/bootstrap-site.sh` against it as a live smoke test.
9. **Docs** — update README, wpa-prd.md (Current release, §6.1 implemented commands, roadmap),
   CLAUDE.md (architecture notes for new modules and commands), then RELEASE-NOTES.md last, when
   scope is final.
10. **Version bump** — `wpa/__init__.py` (single source; `pyproject.toml` reads it dynamically).
11. **Ship (human only)** — merge the release PR, tag the merge commit `vX.Y.Z`, create the GitHub Release
    (title `vX.Y.Z — Short Name`, body = that version's RELEASE-NOTES.md section). Trusted
    publishing pushes to PyPI automatically.
12. **Verify & retro** — `pip install --upgrade wpa` in a clean venv, check `wpa --version` and
    PyPI. Gotchas: installing seconds after publish can fail on CDN propagation — retry after
    ~1 min before diagnosing; and verify from a neutral cwd, since importing `wpa` from the repo
    root picks up the local package and masks a failed install. Hold a short retrospective; file
    follow-up issues, and check that every "Not in this PR" entry in the release's PRs carries an
    issue number. Close the milestone. Announce (GitHub feed, LinkedIn, Cadent blog — outside
    this repo's scope).
13. **Workflow review** — retro the workflow itself, not just the release: which steps produced
    value, which were friction, what got discovered ad hoc that a step should have caught? Apply
    accepted improvements to this section before starting the next release.

### PR conventions

These apply to every PR in the per-PR steps (4–6).

- **Branches** — one branch per PR, off `main`. Agent sessions name them
  `<session-branch>-<issue>-<slug>` (e.g. `claude/<session>-81-http-warning-stderr`), so a session
  pinned to one branch name has an unambiguous prefix for the others.
- **Staging** — stage files by path (`git add <file> ...`), never `git add -A` or `git add .`.
  Tools run during development leave files behind; a stray file removed in a follow-up commit
  still stays in history under the merge-commit strategy.
- **Docs placement** — a feature PR updates the docs for the command it changes: that command's
  README section and its `wpa-prd.md` §6.1 row. Release-level docs stay in the release PR:
  RELEASE-NOTES.md, the PRD "Current release" and roadmap, and the version bump (steps 9–10).
- **PR body** — include a **Behaviour changes** heading listing anything an existing user or
  script could notice: changed exit codes, changed or moved messages, changed defaults, renamed
  flags. Write "None" if there are none. Step 9 collects these for RELEASE-NOTES.md, and they
  feed the semver gate in step 2.

## Key Documents

- `wpa-prd.md` — Product Requirements Document: vision, design principles, full command structure, and implementation roadmap (Phases 1–8 toward v1.0)
- `docs/wp-cli-command-inventory.md` — Complete catalog of all WP-CLI 2.12.0 commands (~280+ subcommands across 46 groups), used as the template for WPA command planning
- `docs/wp-cli-rest-api-mapping-matrix.md` — Classification of every WP-CLI command against REST API feasibility (FULL / PARTIAL / NOT POSSIBLE / N/A), drives the implementation roadmap
