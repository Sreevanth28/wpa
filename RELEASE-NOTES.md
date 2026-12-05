# Release Notes

## v0.13.0 — Output and Input Hygiene: Errors on stderr, More stdin (2026-12-05)

The four stdout/stdin follow-ups left over from v0.12.0 (PRD Phase 7.4).
Where v0.12.0 moved the informational diagnostics off stdout, this release
finishes the job: error messages and the interactive site menu now go to
stderr too, and every command that takes content can take it from a pipe.

**This is a minor release because error output moves.** A script that read
`Error:` lines from captured stdout must read stderr instead. Exit codes
are unchanged. See [Behaviour changes](#behaviour-changes) below.

On PyPI as [wpa 0.13.0](https://pypi.org/project/wpa/0.13.0/) —
`pip install --upgrade wpa`.

### Error messages go to stderr (#94)

```bash
ID=$(wpa post list --status draft --ids)      # $ID never holds error text
wpa post get 999 2>/dev/null                  # now silences the error
```

Every `Error: …` message, and its continuation lines (the API `Code:` /
`Message:` detail, the `Available sites:` hint after a missing site), is
printed to stderr, as wp-cli does. That covers API, connection and timeout
errors, argument validation, site configuration errors, and `publish`. The
`Warning: No --reassign specified…` line from `user delete` moves with
them. Success output and data stay on stdout. A test now fails on any new
`print("Error…")` or `print("Warning…")` without a `file=` argument, so the
rule holds for commands added later.

### The site-selection menu goes to stderr (#98)

```bash
wpa theme list --format json > themes.json   # with 2+ sites and no --site
```

With more than one site configured and `--site` omitted, the
`Available sites:` menu, the `Select site number:` prompt and the
out-of-range retry message were printed to stdout. Redirect stdout and the
menu vanished: the command looked hung, waiting for an answer to a prompt
nobody could see. All three now go to stderr, so the prompt stays on the
terminal and the redirected output is clean JSON. Piping a site number in
(`echo 1 | wpa …`) still works.

### `user create --password-stdin` with several sites (#92)

```bash
printf '%s\n' "$PW" | wpa user create --site mysite \
  --username jdoe --email jdoe@example.com --role author --password-stdin
```

The password is now read before the site is resolved. Previously, with
several sites and no `--site`, the site prompt consumed the piped password
as its answer and the command crashed with a traceback. Now `--site` works
as expected, and leaving it out gives a one-line error asking for it,
without the password ever being echoed or sent.

### More stdin content input (#95)

```bash
render-html | wpa post update 42 --site mysite --stdin
render-html | wpa page create --site mysite --title "About" --stdin
cat post.md | wpa post create --site mysite --file -
cat page.md | wpa page create --site mysite -
cat page.md | wpa publish --site mysite -
```

Two shapes, kept distinct:

- **`--stdin`** reads raw HTML content. New on `post update`, `page update`
  and `page create`, joining `post create --stdin` from v0.12.0. It is
  mutually exclusive with `--content` (and with a markdown file).
- **`-` as the markdown file** reads a full markdown document, YAML
  frontmatter included, from stdin: `post create --file -`, `page create -`
  (or `--file -`), and `publish -`. This matches wp-cli's `wp post create -`.

Same rules as `post create --stdin`: empty input is an error and nothing is
created or updated; stdin is read before the site is resolved; and with
several sites, pass `--site`, since stdin cannot also answer the site
prompt. Leaving it out gives a one-line error instead of a traceback.

### Behaviour changes

- **Every `Error:` message moves from stdout to stderr**, as does the
  `user delete` "No --reassign specified" warning. Scripts that captured
  errors from stdout must read stderr. Exit codes are unchanged.
- The multi-site menu, `Select site number:` prompt and
  `Please enter a number between 1 and N.` message move from stdout to
  stderr.
- `user create --password-stdin` with several sites and no `--site` exits 1
  with a one-line error instead of an `EOFError` traceback. `user create`
  also reports any other invalid input as `Error: …` with exit 1 instead of
  a traceback.
- `post create --file <path>` and `page create <file>` parse the markdown
  file before resolving the site, so a bad file is reported before a
  missing or invalid site config. Exit code unchanged (1).
- Reworded messages: the `post create --stdin` multi-site error now reads
  `Error: standard input carries the content, so a site cannot be chosen
  interactively. Pass --site <name>.`; the empty-stdin error says "Pipe
  the content in" instead of "Pipe the post content in"; `page create`'s
  mutual-exclusion error names the markdown file, `--content` and
  `--stdin`.

### Release audit and process

Found during this release and filed rather than folded in:
[#102](https://github.com/cadentdev/wpa/issues/102) (first-run site setup
and `.env` migration prompts still write to stdout),
[#104](https://github.com/cadentdev/wpa/issues/104) (`--debug` rejected by
`user list/create/update/delete` and `publish`),
[#106](https://github.com/cadentdev/wpa/issues/106) (empty list results
print prose even with `--format json` or `csv`),
[#107](https://github.com/cadentdev/wpa/issues/107) (delete commands
report an unexpected response on stdout and exit 0), and
[#108](https://github.com/cadentdev/wpa/issues/108) (`post update` /
`page update` cannot take a markdown file).

All four issues on the v0.13.0 milestone shipped.

`wpa user application-password` (#74) moves to v0.14.0 (PRD Phase 7.5),
its own small, sharply-audited release.

981 tests, 98% coverage.

## v0.12.0 — CLI Polish: Scriptable Output, `--raw`, and stdin (2026-11-17)

A scripting-reliability release. No new command groups: every change here
came out of the v0.11.0 release audit or its live smoke test, and each one
makes `wpa` behave better when another program — a shell pipeline, a CI
job, an agent — is on the other end.

On PyPI as [wpa 0.12.0](https://pypi.org/project/wpa/0.12.0/) —
`pip install --upgrade wpa`.

### Machine-readable output is clean (#81, #91)

```bash
wpa theme list --format json | jq '.[0].stylesheet'   # works on LAN/HTTP sites now
ID=$(wpa post list --status draft --ids)              # and with --site omitted
```

Two diagnostics were being printed to **stdout**, ahead of the payload:
the `Warning: Using HTTP on a private/LAN address…` line on `http://`
sites, and the `Using site: <name>` notice when exactly one site is
configured and `--site` is omitted. Either one made `--format json`
invalid JSON and put a stray first line in `--field`, `--ids`, `--count`,
and CSV/TSV output. Both now go to stderr: still visible to an operator,
out of the data.

### `--raw` on every `get` command (#79)

```bash
wpa block get core/paragraph --raw | jq '.attributes'
wpa taxonomy get category --raw | jq '.capabilities'
wpa post get 42 --embed --raw
```

`get` commands print a friendly subset of fields, including with
`--format json`. `--raw` prints the complete, unflattened API response as
JSON instead — block `attributes`/`supports`, taxonomy
`labels`/`capabilities`, post-type `supports`, a widget's full instance.
It is available on all 14 `get` commands (and the `category`/`tag`
aliases), sends the same request, and overrides `--format`. On
`option get`, whose value is never flattened, it equals `--format json`.
Output without `--raw` is unchanged.

### Bare group commands print help (#75)

```bash
wpa plugin          # was: AttributeError traceback
wpa menu item       # now: that group's own usage
```

`wpa plugin`, `menu`, `widget`, `option`, and `sidebar` — and the nested
`menu item` / `menu location` — crashed when run without a subcommand.
The per-group guard list in `main()` is replaced by one generic dispatch
that prints the help of the deepest group named, so groups added later
are covered automatically.

### `menu item list` / `menu item add` agree on the menu argument (#82)

```bash
wpa menu item list 3
wpa menu item add 3 --title "Docs" --url "https://example.com/docs"
wpa menu item list --menu 3            # still works
wpa menu item add --menu 3 --title …   # now works too
```

`add` took the menu only as a positional and `list` only as `--menu`.
Both accept either form; the positional matches wp-cli and the rest of
the CLI. Giving both with different values is an error rather than a
silent pick.

### `post create --stdin` (#57)

```bash
generate-html | wpa post create --site mysite --title "My Post" --stdin
```

A third content source alongside `--content` and `--file` (the three are
mutually exclusive). Content is HTML and is sent as received. Empty input
is an error and creates nothing — in a pipeline it almost always means
the upstream command failed. Pass `--site`: stdin carries the content, so
it cannot also answer a site-selection prompt, and the command says so
instead of consuming the content as an answer.

### Behaviour changes

Nothing is removed and no default changes, but scripts may notice:

- The HTTP-on-LAN warning and the `Using site:` notice are on stderr, not
  stdout. Anything that stripped or matched those lines in captured
  stdout no longer finds them there.
- `wpa menu item add` with no menu ID exits **1** with a wpa error naming
  both forms; it used to exit 2 with an argparse usage error.
- `post create --file X --content Y` reports
  `--content, --file and --stdin are mutually exclusive; choose one content source.`
  (was `--file and --content are mutually exclusive.`).
- Bare `wpa plugin` / `menu` / `widget` / `option` / `sidebar` exit 1
  after printing help, like the other groups, instead of crashing.

### Release audit and process

Found while doing this work and filed rather than folded in:
[#92](https://github.com/cadentdev/wpa/issues/92) (`user create
--password-stdin` loses the piped password to the site prompt),
[#94](https://github.com/cadentdev/wpa/issues/94) (`Error:` messages go
to stdout), [#95](https://github.com/cadentdev/wpa/issues/95) (stdin
content for `page create`, `post update`, and `--file -`), and
[#98](https://github.com/cadentdev/wpa/issues/98) (the interactive site
menu and prompt go to stdout).

The release workflow changed in three ways this cycle: agent sessions may
merge a milestone PR once the full CI matrix is green on an up-to-date
branch (the release PR, tags, and releases stay human); out-of-scope
findings must be filed as issues before a PR opens; and all of a
release's branches are test-merged together before the first merge,
after two individually green PRs in this release turned out to conflict.

`wpa user application-password` (#74), previously pencilled in as
v0.12.0, moves to v0.13.0 and keeps its own small, sharply-audited
release.

892 tests, 98% coverage.

## v0.11.0 — Phase 7: Introspection and Discovery (2026-08-10)

Four read-only command groups plus API surface discovery — PRD Phase 7.
Where earlier releases managed a site's content and structure, this one
lets you *ask a site what it is*: which taxonomies, post types, and
blocks it registers, which themes are installed, and which REST routes
it actually exposes.

On PyPI as [wpa 0.11.0](https://pypi.org/project/wpa/0.11.0/) —
`pip install --upgrade wpa`.

### `wpa taxonomy` / `wpa post-type` (#69, #70)

```bash
wpa taxonomy list                 # which slugs does `term --taxonomy` accept here?
wpa taxonomy get category
wpa post-type list
wpa post-type get post --format json
```

Both REST endpoints return slug-keyed objects (not arrays, not
paginated); rows are synthesized and sorted by slug.

### `wpa block` (#71)

```bash
wpa block list --namespace core   # sites register hundreds — scope the listing
wpa block get core/paragraph
```

Block names are namespaced; `get` validates each path segment
independently.

### `wpa theme` (#73)

```bash
wpa theme list --status active    # listing ALL themes requires switch_themes
wpa theme get twentytwentyfive
```

Read-only by REST API design — activation and installation are not
exposed. Subdirectory stylesheets (`parent/child`) are supported, capped
at two segments.

### `wpa api discover` (#72)

```bash
wpa api discover                  # namespaces: core, plugins, ...
wpa api discover --routes --namespace wp/v2
```

Enumerates what a site's REST API actually exposes — the fastest way to
diagnose disabled endpoints, WAF filtering, or which wpa commands a
given site can support. Backed by the new `WPApiClient.get_root()`, the
release's only shared-client change: a fixed-URL GET of `/wp-json/`
that keeps every client guard (auth, response-size cap, TLS-downgrade
check, WAF detection) and uses `_fields` narrowing to keep the large
root index response small.

### Release audit and process

The three-lens release audit (new in the workflow this release) caught
one hardening gap fixed here — theme stylesheet paths accepted unbounded
segments; now capped at two — and filed #79 (full-object JSON output for
`get` commands) and #75 (bare group commands crash instead of printing
help; the two new groups in this release ship with guards).

`wpa user application-password` (#74), the remaining Phase 7
deliverable, is deliberately deferred to its own small release so the
credential-bearing flow gets an undiluted security audit.

697 tests, 98% coverage. All new commands are read-only.

### Live smoke test — PASSED 2026-08-12

`examples/bootstrap-site.sh` ran clean end-to-end (exit 0) against **CT 118
(`wp-stage-18`, 192.168.52.18)** on pve-terrace, rolled back to the
`wpa_baseline` snapshot first. Target: WordPress on **Twenty Twenty-Five**
(a block theme), exercised with **wpa 0.11.0**.

The script was extended for this run from the v0.8.0 surface to the full
v0.11.0 surface — five new sections covering markdown-file input and
authored publishing, site settings, nav menus, sidebars and widgets, and
the introspection group, plus `comment count`. All twelve sections passed,
and no environment limits were hit: nav menus create fine under a block
theme because `nav_menu` is a core taxonomy, and only menu *locations*
(theme-declared) came back empty, which is the correct answer there.

Two findings, neither of which blocks the release:

- **[#81](https://github.com/cadentdev/wpa/issues/81) (bug)** — the
  LAN-HTTP warning is printed to *stdout*, so `--format json` emits invalid
  JSON and `--field` output carries a leading warning line. Machine-readable
  output is unusable on `http://` private-address sites without filtering.
  Two `print()` calls in `config.py` are missing `file=sys.stderr`. Invisible
  over HTTPS, which is how it survived to v0.11.0.
- **[#82](https://github.com/cadentdev/wpa/issues/82) (enhancement)** —
  `menu item add` takes the menu as a positional while `menu item list`
  takes `--menu`.

Two things about the run itself are worth recording, because either would
have produced a **false pass**:

- The `wpa` on the runner's PATH was **0.6.0** while the repo venv held
  0.11.0. Invoking the script as its own usage line documented would have
  gated v0.11.0 against a five-release-old CLI and reported it as green.
  The script now asserts `wpa --version` before doing anything and prints
  the resolved binary; the old comment explaining why no version check was
  needed has been removed, with the reasoning that replaced it.
- The first run failed on the script's own `awk '$3 == "active"'` theme
  parsing — `Twenty Twenty-Five` contains a space, so every later column
  shifts. Table output is for humans; the script now uses
  `--status active --field stylesheet`. Reaching for `--format json`
  instead is what surfaced #81.

## v0.10.0 — Phase 6: Plugins, Menus, Widgets, Settings (2026-08-09)

Five new command groups covering PRD Phase 6 — the site-structure tier of
the REST API. All privilege checks stay server-side per WPA's design:
these commands require `activate_plugins`, `edit_theme_options`, or
`manage_options` capabilities (administrator, typically).

On PyPI as [wpa 0.10.0](https://pypi.org/project/wpa/0.10.0/) —
`pip install --upgrade wpa`.

### `wpa plugin` (#41)

```bash
wpa plugin list --status active          # not paginated — WP returns all
wpa plugin get akismet/akismet           # folder/file, .php suffix accepted
wpa plugin activate wordfence/wordfence
wpa plugin deactivate wordfence/wordfence
```

Identifiers are validated per segment (traversal-proof); the wp-cli
`folder/file.php` convention is accepted and normalized. Install and
delete are deliberately deferred (distinct error surfaces — #41's
follow-ups); version updates are a REST API impossibility.

### `wpa menu` (#61)

Menus, items, and locations for classic themes:

```bash
wpa menu create --name "Primary"
wpa menu item add 3 --title "Docs" --url https://example.com/docs
wpa menu item add 3 --object page --object-id 12   # type inferred
wpa menu item update 71 --position 1
wpa menu location list                             # read-only
```

Item types are inferred (`custom` from `--url`; `post_type` or
`taxonomy` from `--object`) with `--type` as the override. Menu and item
deletes are force-only — the REST API cannot trash them — and the CLI
says so. Location *assignment* is theme-dependent and not exposed.

### `wpa widget` (#62)

```bash
wpa widget list --sidebar sidebar-1
wpa widget get recent-posts-3            # includes instance settings
wpa widget update recent-posts-3 --sidebar sidebar-2
wpa widget update recent-posts-3 --instance-json '{"title": "Latest"}'
wpa widget deactivate recent-posts-3     # inactive sidebar, settings kept
wpa widget delete recent-posts-3 --force
```

Status is synthesized from the sidebar (the API has no status field).
`widget add` is deliberately unsupported: every widget type has its own
instance schema, so a generic create would be guesswork.

### `wpa option` + `wpa sidebar` (#60)

```bash
wpa option list
wpa option get posts_per_page            # bare value for scripting
wpa option update posts_per_page 20     # JSON-typed: arrives as an integer
wpa sidebar list
```

Honest boundaries: only options registered with `show_in_rest=true` are
reachable (unlike `wp option`, which reads the whole `wp_options` table).
Unknown names fail with that explanation and the list of available
settings — checked *before* the write, not after WordPress's opaque 400.

### Block themes

All three theme-structure groups (menus, widgets, sidebars) are
classic-theme constructs. Empty listings on block themes print an
explanation instead of a bare "No results".

### Quality

- **Tests:** 626 total, +106 from v0.9.0 — every module written
  test-first per the CLAUDE.md workflow.
- The release-diff security audit found no injection surface (all
  dynamic endpoints route through `build_endpoint`; `--instance-json`
  is parsed, never evaluated) and one completeness gap, fixed in-release:
  `widget get` now shows instance settings, without which
  `update --instance-json` would have been blind.
- ruff, bandit, and pip-audit clean; the bootstrap smoke script gained
  an idempotent plugin round-trip section.

## v0.9.0 — Housekeeping: Python 3.10 Floor + Author Attribution (2026-08-09)

A hardening and infrastructure release. The minor-version bump signals one
compatibility change: **Python 3.9 is no longer supported.**

On PyPI as [wpa 0.9.0](https://pypi.org/project/wpa/0.9.0/) —
`pip install --upgrade wpa`.

### BREAKING: Python 3.10+ required (#49)

Python 3.9 reached end-of-life in October 2025, the ecosystem had moved on
(`python-frontmatter` 1.2+ requires 3.10), and PyPI download stats showed
zero wpa installs on 3.9. `requires-python = ">=3.10"` means pip on 3.9
simply keeps offering v0.8.2 and earlier — nothing breaks in place. The
frontmatter version cap that protected 3.9 installs is gone, and ruff now
targets `py310`.

### `--author` for markdown publishing (#26)

`wpa publish` gains `--author`, and the `author:` frontmatter field now
applies everywhere markdown input is accepted — `publish`,
`post create --file`, and `page create --file` — with the CLI flag winning
over frontmatter, same as title/status/slug:

```bash
wpa publish page.md --site mysite --author 15
```

Author values are validated strictly: non-numeric, boolean (`author: true`
is YAML for the literal *true*, not a user), and fractional values are
rejected with a clear error instead of being silently coerced — the
boolean/float cases were caught by this release's security audit before
they could misattribute content to user ID 1.

### Configurable safety caps (#37, audit follow-up M2)

The v0.8.0 hardening caps are now tunable per environment:

| Variable | Default |
|---|---|
| `WPA_MAX_RESPONSE_BYTES` | 50 MB per REST response |
| `WPA_MAX_TOTAL_PAGES` | 1000 pages per list command |

Parsing is fail-safe: invalid values (non-integer, zero, negative) warn on
stderr and keep the default, so a misconfigured environment can resize the
caps but never disable them.

### Infrastructure (#48)

- **Version single-sourced:** `pyproject.toml` now reads the version from
  `wpa/__init__.py` via `dynamic = ["version"]`, ending the dual-bump
  gotcha that caused the 0.8.0/0.8.1 drift.
- **Pinned tooling:** ruff, bandit, and pip-audit are pinned exactly in the
  `dev` extra so CI and contributors run identical versions; bumps are
  deliberate, with new findings fixed in the bumping PR. Runtime deps stay
  unpinned so users get patched versions.
- **Security audits in CI:** bandit + pip-audit now run on the required CI
  job for every PR, plus a weekly scheduled run on `main` catches
  dependency drift by cron instead of by the next feature PR.
- **Release workflow codified:** the 12-step release arc (issue collection
  → semver gate → per-PR TDD → security audit → docs → tag → verify/retro)
  is recorded in CLAUDE.md.

### Documentation

- PRD refreshed to v1.3: implemented-commands section now covers everything
  through v0.9.0 (it had stalled at v0.7.0 and still documented the removed
  `--password` flag), roadmap renumbered (Phase 5 = this release; plugins/
  menus/widgets move to v0.10.0), output-flag docs aligned with the shipped
  `--format` interface, and a new §5.5 Engineering Standards section.
- The March sprint document `wpa-development-recommendations.md` was folded
  into the PRD and archived; its one unshipped idea became #57
  (`post create --stdin`).
- README gains a "What is WPA?" positioning section.

### Quality

- **Tests:** 520 total, +17 from v0.8.2 (author resolution/validation,
  env-cap overrides and fail-safe fallback, functional cap enforcement).
- 98% coverage; ruff, bandit, and pip-audit clean.

## v0.8.2 — Quick Wins: Comment Counts + Markdown Input (2026-08-08)

Two quality-of-life features rolled up from the issue backlog.

On PyPI as [wpa 0.8.2](https://pypi.org/project/wpa/0.8.2/) —
`pip install --upgrade wpa`.

### `wpa comment count` (#34)

Moderation-queue monitoring in one command instead of four:

```bash
wpa comment count                      # approved/hold/spam/trash summary
wpa comment count --status hold        # bare number for scripting
wpa comment count --format json        # {"approved": 1423, "hold": 7, ...}
```

Implementation: one lightweight request per status, reading the `X-WP-Total`
header from a `per_page=1` fetch via the new `WPApiClient.get_total()` —
counting never paginates through comment bodies. The `approved`→`approve`
REST-API status asymmetry from v0.8.0 is normalized here too.

### `--file` markdown input for `post create` and `page create` (#27)

Both commands now accept a markdown file with YAML frontmatter, reusing the
same conversion pipeline as `wpa publish`:

```bash
wpa post create --file article.md --author 15 --categories 3,7
wpa page create --file about.md --parent 12 --status draft
```

- Frontmatter supplies `title`, `status`, `slug`; the body converts to HTML.
- Explicit CLI flags override frontmatter (`--status draft` beats
  `status: publish` in the file).
- `--file` and `--content` are mutually exclusive; `--title` is only
  required when no file supplies one.

**Behavior change:** `wpa page create <file.md>` (the positional form) now
routes through the same path as `--file`, so metadata flags (`--author`,
`--parent`, `--menu-order`, `--status`, `--slug`) finally apply when creating
from a file. Previously the positional form silently ignored them by
delegating to the legacy publish path. `wpa publish` itself is unchanged.

### Quality

- **Tests:** 503 total, +15 from v0.8.1 (`get_total`, `count_comments`,
  `resolve_file_fields`).
- `ruff check` / `ruff format --check` clean.

### Distribution

Starting with this release, WPA publishes to PyPI automatically via GitHub
Actions [trusted publishing](https://docs.pypi.org/trusted-publishers/)
(OIDC — no API tokens stored anywhere). Publishing a GitHub Release triggers
the build and upload; `.github/workflows/publish.yml` has the details.
v0.8.1 and v0.8.2 are the first releases shipped through this pipeline.

## v0.8.1 — User Notifications + WAF Detection (2026-08-08)

Bug-fix and hardening release addressing the v0.8.0 security-audit follow-ups
and the `user create` silent-failure near-miss from
[#45](https://github.com/cadentdev/wpa/issues/45).

On PyPI as [wpa 0.8.1](https://pypi.org/project/wpa/0.8.1/) —
`pip install --upgrade wpa`.

### `wpa user create` overhaul (#45, #36)

The headline problem: `wpa user create` created the account and **emailed
nobody** — the REST users endpoint never sends the new-user notification, and
nothing in the output said so. Six accounts created for a client review would
have been six accounts nobody could log into.

- **`--send-email` (new)** — after creating the user, WPA triggers WordPress
  core's lost-password flow (`wp-login.php?action=lostpassword`), which emails
  a genuine one-time set-password link. No plugin needed, and the operator
  never handles the credential. WPA verifies WordPress *accepted* the request
  (redirect to `checkemail=confirm`) and exits non-zero with a loud warning if
  it didn't (e.g. blocked or rate-limited by a security plugin). Caveat: the
  subject line reads "Password Reset", and a send is not a delivery — confirm
  against the recipient or the site's mail log for anything important.
- **Generated passwords by default** — when no password flag is given, WPA
  generates a strong random 24-character password (guaranteed upper/lower/
  digit/symbol, satisfying Wordfence's policy) and never displays it. The
  operator handling a credential over chat or email was the anti-pattern;
  the blessed flow is now generate + `--send-email`.
- **The silence is loud** — every create without `--send-email` prints a note
  to stderr that **no notification email was sent** and the new user has not
  been told the account exists.
- **BREAKING: `--password` removed** (deprecated in v0.8.0, M1 sunset per
  #36). It leaked via `ps(1)`, shell history, and CI logs. The interactive
  prompt is gone too. Use `--password-stdin`
  (`printf '%s\n' "$PW" | wpa user create ... --password-stdin`) or omit for
  a generated password. `examples/bootstrap-site.sh` migrated accordingly.

### WAF block detection (#40, first slice of #25)

Wordfence and similar WAFs reject some REST requests (DELETE methods, the
`?author=` query param) before WordPress sees them, answering with an HTML
error page that WPA previously dumped raw ("Message: `<!DOCTYPE html>...`").

- `api._handle_response` now recognizes the signature — HTML body plus HTTP
  403/404/406/429/503 from a REST endpoint — and raises a structured
  `possible_waf_block` error.
- The CLI maps it to a plain-language explanation naming the likely cause and
  known triggers, pointing at the new **`docs/waf-compatibility.md`** symptom
  matrix.
- WPA deliberately ships no WAF *bypasses* — fixes are site-admin
  configuration changes; the constraint discussion lives in #40/#25. The
  client-side `--author` fallback remains open in #25.

### Friendlier `tls_downgrade` error (#38)

The v0.8.0 MITM guard (refusing https→http downgrades) kept its teeth but
lost its terseness: the CLI now explains what happened, the likely causes
(canonical-host redirect, misconfigured LB/CDN, MITM), and what to check,
with a new **TLS troubleshooting** section in GETTING-STARTED.md.

### Shared endpoint sanitizer (#39)

New `api.build_endpoint(*segments)` validates each path segment individually
(slug or positive int, no slashes) before joining, then re-runs the v0.8.0
`_validate_endpoint` gate on the result. All six resource modules (`post`,
`page`, `user`, `comment`, `media`, `term`) now use it for every dynamic
path (`posts/{id}`, `{taxonomy}/{id}`, …) instead of raw f-strings. No
behavior change on the happy path.

### Housekeeping

- Fixed 22 lint findings surfaced by ruff 0.16 (CI installs latest ruff, so
  these were about to fail every PR): import sorting, unused unpacked
  variables in tests, and two literally-identical `if`/`else` branches in
  `cli.py`.
- **Packaging fix:** capped `python-frontmatter<1.2` on Python 3.9.
  frontmatter 1.2.0 imports `typing.TypeGuard` (a 3.10+ feature) without
  declaring `requires-python`, so a fresh `pip install wpa` on 3.9 crashed on
  import. Python 3.10+ installs are unaffected and keep getting the latest
  frontmatter. (Both drift incidents fed
  [#48](https://github.com/cadentdev/wpa/issues/48), the dependency-pinning
  follow-up.)

### Quality

- **Tests:** 488 total, +51 from v0.8.0 (`build_endpoint`, WAF detection,
  `request_password_reset`, `generate_password`, CLI error formatting in the
  new `tests/test_cli.py`).
- `ruff check` / `ruff format --check` clean on ruff 0.16.2.

## v0.8.0 — Comments + Taxonomy Terms (2026-04-15)

### What's New

- **`wpa comment` subcommand** — Full CRUD plus moderation shortcuts for WordPress comments via `/wp/v2/comments`:
  - `wpa comment list` — List comments with `--post`, `--status` (approved/hold/spam/trash), `--parent`, `--author-email`, `--search`, `--per-page`, `--orderby`, `--order`. Supports all standard output modifiers (`--format`, `--fields`, `--ids`, `--count`, `--field`).
  - `wpa comment get <id>` — Fetch a single comment. `--format json` for scripted access.
  - `wpa comment create --post <id> --content <body>` — Create a comment. Optional `--author-name`, `--author-email`, `--parent` (for threaded replies), `--status`.
  - `wpa comment update <id>` — Update `--content`, `--status`, `--author-name`, `--author-email`.
  - `wpa comment delete <id>` — Trash by default; `--force` permanently deletes.
  - **Moderation shortcuts** (wp-cli parity): `wpa comment approve <id>`, `unapprove <id>`, `spam <id>`, `unspam <id>`, `trash <id>`. Each is a thin, self-documenting wrapper over the underlying status update (or the soft-delete for `trash`).

- **`wpa term` subcommand** — CRUD for any taxonomy — built-in or custom — via a single module:
  - `wpa term list --taxonomy <slug>` — Default taxonomy is `category`. Filtering: `--search`, `--parent`, `--hide-empty`, `--per-page`, `--orderby`, `--order`.
  - `wpa term get <id> --taxonomy <slug>` — Fetch a single term. `--format json` supported.
  - `wpa term create --name <n>` — Optional `--slug`, `--description`, `--parent` for hierarchical taxonomies.
  - `wpa term update <id>` — Update `--name`, `--slug`, `--description`, `--parent`.
  - `wpa term delete <id>` — **Always permanent.** The WordPress REST API does not support trashing terms, so `delete_term` always sends `force=true`.

- **`wpa category` and `wpa tag` aliases** — Thin convenience wrappers that pre-set the taxonomy and reuse the same handlers:
  - `wpa category ...` == `wpa term --taxonomy=category ...` (no `--taxonomy` flag is exposed on the alias)
  - `wpa tag ...` == `wpa term --taxonomy=post_tag ...`
  - Custom taxonomies remain accessible via the generic `wpa term --taxonomy=<slug>` form.

- **Module additions**
  - `wpa/comment.py` — `list_comments`, `get_comment`, `create_comment`, `update_comment`, `delete_comment`, `approve_comment`, `unapprove_comment`, `spam_comment`, `unspam_comment`, `trash_comment`, `validate_fields`. Field extractor flattens the `content.rendered` shape the REST API returns.
  - `wpa/term.py` — `list_terms`, `get_term`, `create_term`, `update_term`, `delete_term`, `validate_fields`, plus `_resolve_endpoint` which maps taxonomy slugs to their REST endpoint base (`category` → `categories`, `post_tag` → `tags`, everything else passes through as its own slug). Taxonomy slugs are validated against `^[a-z0-9_-]+$` to prevent path traversal.
  - `wpa/cli.py` — New subparsers for `comment`, `term`, `category`, `tag`. All handlers are wired to `WPApiClient`, use the shared `_shared_parser`/`_list_parser`/`_format_list_output` plumbing, and follow the same error-handling pattern as `post`/`page`/`media`.

### Design Notes

- **Taxonomy endpoint resolution.** WordPress exposes the built-in `category` and `post_tag` taxonomies under the paths `/wp/v2/categories` and `/wp/v2/tags` rather than their slugs. Custom taxonomies are typically addressed by their own slug (`/wp/v2/<slug>`). A single `_resolve_endpoint` function centralizes this quirk so callers can pass the taxonomy slug they already know (`category`, `post_tag`, or a custom one) without having to learn the REST-API-specific path.
- **Term delete is always forced.** The REST API refuses a term `DELETE` unless `force=true` is supplied (terms have no trash state). Instead of exposing a `--force` flag that would be required in every invocation, `delete_term` always sends `force=true`. This is surfaced in `--help` and the release notes.
- **Moderation shortcuts over general `update`.** We ship dedicated subcommands (`approve`, `unapprove`, `spam`, `unspam`, `trash`) rather than forcing callers to learn the underlying status values. This matches wp-cli's surface area (`wp comment approve 42`), makes agent usage more discoverable, and keeps `wpa comment update` available for arbitrary field edits.
- **Trash vs. delete for comments.** `wpa comment trash <id>` performs a soft delete (`DELETE /comments/<id>` without `force`), matching the WordPress REST API's behavior where a trashing `DELETE` transitions the comment to `status=trash`. `wpa comment delete <id>` continues to default to trash, with `--force` for permanent removal, matching the `post`/`page`/`media` conventions.

### Scope — Deferred

Phase 4 in the roadmap also called for a **reusable meta handler** (shared logic for `meta add/get/update/delete/list` across post/page/comment/term/user). This has been **deferred to a follow-up sprint** pending a closer look at how REST-exposed meta varies across sites and plugins. Tracked as [#33](https://github.com/cadentdev/wpa/issues/33). Two other follow-ups were also filed during the v0.8.0 FeatureDev cycle: [#34 `wpa comment count`](https://github.com/cadentdev/wpa/issues/34) and [#35 `wpa term merge`](https://github.com/cadentdev/wpa/issues/35). No meta, count, or merge commands ship in v0.8.0.

### Bug fixes

- **`term._resolve_endpoint` case normalization.** The taxonomy slug regex used `re.IGNORECASE`, so mixed-case input (`POST_TAG`, `Category`, `Genre`) passed validation — but the `_TAXONOMY_ENDPOINTS` lookup was case-sensitive, so those inputs fell through to `/wp/v2/POST_TAG` (404) instead of `/wp/v2/tags`. Now normalizes to lowercase before lookup. Three regression tests cover the fix. Caught during the Phase 4 refactor pass.

### Security hardening (pre-release audit)

FeatureRelease Step 1 ran a Pentester sub-agent plus a STRIDE threat model against the v0.8.0 branch. No blockers, no highs. Four medium-severity findings were fixed in commit `f7aec26` before shipping:

- **M1 — CLI credential exposure.** `wpa user create --password` now emits a deprecation warning; new `--password-stdin` reads from stdin safely without leaking via `ps(1)` / shell history / CI logs.
- **M2 — Unbounded response ingestion.** Added `MAX_RESPONSE_BYTES = 50 MB` hard cap and `MAX_TOTAL_PAGES = 1000` clamp on `X-WP-TotalPages` to defend against OOM from a hostile or buggy upstream.
- **M3 — Redirect handling.** `POST`/`PUT`/`PATCH`/`DELETE` now pass `allow_redirects=False`; any response whose final URL downgraded from `https://` to `http://` is rejected with `tls_downgrade`.
- **M4 — Endpoint traversal defense-in-depth.** New `api._validate_endpoint()` rejects `..`, CRLF, `%2f`/`%2F`/`%5c`/`%5C`, backslashes, and anything outside `[A-Za-z0-9_-/]`. Complements existing per-module validators.

29 new tests cover the hardening. All pre-existing 408 tests continue to pass.

### Quality

- **Tests:** 437 total, **+126 from v0.7.0** (44 in `test_comment.py`, 50 in `test_term.py`, 3 taxonomy-case regressions, 3 comment-status regressions, 29 security-hardening tests in `test_api.py`). All TDD-first for the feature work; security tests added alongside the M1–M4 fixes.
- **Coverage:** `wpa/comment.py` and `wpa/term.py` at **100% line coverage**; overall package at **99%**.
- **Lint:** `ruff check .` clean, `ruff format --check .` clean.
- **Security:** `bandit -r wpa/` clean (0 findings across 3100 LOC). `pip-audit` clean after upgrading dev venv to `requests 2.33.1`, `cryptography 46.0.7`, `pygments 2.20.0`, `pytest 9.0.3`. Runtime deps in `pyproject.toml` remain unpinned so end-users on fresh install always pull the patched versions.
- **No regressions:** Full suite (`test_api`, `test_post`, `test_page`, `test_user`, `test_media`, `test_formatter`, `test_wp_publish`, `test_comment`, `test_term`) passes after CLI rewiring.
- **No new runtime dependencies.**

### Files Changed

- `wpa/comment.py` (new)
- `wpa/term.py` (new)
- `tests/test_comment.py` (new)
- `tests/test_term.py` (new)
- `wpa/cli.py` — imports, 14 new handler functions, 4 new top-level subparsers (`comment`, `term`, `category`, `tag`); the three taxonomy-oriented parsers share a `_add_term_subparsers` factory
- `CLAUDE.md` — module list and test count updated
- `README.md` — usage sections for comments and terms, coverage badge refreshed
- `examples/bootstrap-site.sh` — v0.8.0 smoke test sections 5 (comments) and 6 (terms/categories/tags)

### Closes

- Phase 4 (comment + term + category/tag aliases) from `wpa-prd.md`
- Meta handler portion of Phase 4 → tracked as [#33](https://github.com/cadentdev/wpa/issues/33)

### Retrospective

v0.8.0 was a two-session FeatureDev cycle: a Claude Code Web session built the initial TDD implementation on branch `claude/phase-4-tdd-implementation-vJMmZ` (commits `d36b146` + `b88b057` — comment and term modules with 91 TDD tests and a draft of these release notes), and a local flicky session resumed the branch at Phase 4 and took it through Phases 4–9 of the FeatureDev workflow. The local resume caught two real bugs, filed three follow-up issues, wrote an ad-hoc ansible rollback playbook that became its own PR in a sister repo, and propagated five lessons back to the master FeatureDev checklist.

### Bugs caught after CCW's initial implementation

Both of these were on the happy path of "the unit tests are green, 99% coverage, let's go" — neither was visible from the TDD harness CCW built, and both shipped silently in v0.8.0-draft until a later phase caught them.

**1. `term._resolve_endpoint` — taxonomy slug case-sensitivity (caught in Phase 4 refactor).** The slug validation regex used `re.IGNORECASE`, so mixed-case input (`POST_TAG`, `Category`, `Genre`) passed validation. But the `_TAXONOMY_ENDPOINTS` lookup that maps built-in slugs to REST API paths was case-sensitive, so those inputs fell through to `/wp/v2/POST_TAG` instead of `/wp/v2/tags` and came back 404. Fix: lowercase the slug after validation, before lookup. Three TDD tests added (red → green confirmed). Would have shipped to any user passing mixed-case taxonomy slugs.

**2. `list_comments` — WordPress REST API `status` asymmetry (caught in Phase 8c live smoke test).** Much more interesting. The `/wp/v2/comments` endpoint accepts `status=approve|hold|spam|trash` (imperative verbs) as a query-string filter, but serializes responses with `status=approved|hold|spam|trash` (past tense). Only three of the four values round-trip; the fourth (`approve`/`approved`) is asymmetric. Passing `?status=approved` silently returns zero rows even when approved comments exist. Our smoke test's "list approved comments on Featured post" step came back empty immediately after a successful `wpa comment approve` — which is how we noticed. Direct curl confirmed: `?status=approved → []`, `?status=approve → [comment]`. Fix: normalize `approved → approve` at the boundary in `list_comments`, accept both forms from the caller. Three TDD tests added.

The critical observation: **this bug was literally undetectable by the unit tests CCW wrote.** Every existing test mocked `client.get_list` and asserted on the params dict the module passed — which is the right thing to test for the module's own logic, but doesn't know anything about what the upstream API actually accepts. The bug only surfaced when the test harness hit a real WordPress instance. This is the primary motivation for treating Phase 8c (live smoke test against a realistic target) as a hard gate in the updated FeatureDev checklist.

### Follow-up issues filed

Three enhancement issues were opened during Phase 7 team review for post-v0.8.0 work:

- [#33](https://github.com/cadentdev/wpa/issues/33) — Meta handler (`wpa <entity> meta list/get/add/update/delete`). Originally in PRD Phase 4, deferred here pending a closer look at how REST-exposed meta varies across vanilla WP vs plugins like ACF and Meta Box.
- [#34](https://github.com/cadentdev/wpa/issues/34) — `wpa comment count`. Low-priority quality-of-life: single command that returns counts across all moderation states (`approved`, `hold`, `spam`, `trash`) instead of requiring three separate list calls. Aligns with the `wp comment list --format=count --status=hold` wp-cli pattern.
- [#35](https://github.com/cadentdev/wpa/issues/35) — `wpa term merge`. Medium priority, real user demand: consolidate duplicate categories or tags by reassigning all posts from a source term to a target term and then deleting the source. Needs a dry-run mode and explicit children-handling flag for hierarchical taxonomies.

One cross-repo follow-up was opened in `cadentdev/ansible`: [#8](https://github.com/cadentdev/ansible/issues/8) / [PR #9](https://github.com/cadentdev/ansible/pull/9) adds `playbooks/on_demand/pve_ct_rollback.yml`, a minimal rollback playbook extracted from the ad-hoc `pct rollback 118 wpa_baseline` work that made Phase 8c repeatable. The playbook runs idempotently, asserts the snapshot exists before touching disk state, and optionally probes a verify URL after starting the container. It was used for the final three smoke-test runs of this cycle.

### Lessons propagated to FeatureDev workflow

Five load-bearing lessons were propagated from this cycle's `.dev/checklist-phase-4-comments-terms.md` retrospective back to the master `FeatureDevelopmentChecklist.md` (v2.3 → v2.4):

1. **Agent handoff protocol** (new Progress Tracking Rule 4). If you're resuming a branch from a previous session — including Claude Code Web → local, or any prior-agent work — and the branch has feature commits but no `.dev/checklist-*.md` file, creating one is Phase-0 of the resume. Reconstruct state from git log, release notes drafts, and the PRD. Mark phases `[x]` based on **verified artifacts**, not presence in commit messages. CCW's v0.8.0 work would have been faster to resume if the checklist had been there.

2. **Mocked-client unit tests vs upstream-API quirks** (new Phase 5 lesson callout). Unit tests that mock `client.get/post/delete` verify what params the module passes, not what the upstream API accepts. API asymmetries like WP's comment `status=approve`/`status=approved` are undetectable at the unit-test layer no matter how good the coverage is. Phase 5 now explicitly flags this class of bug and points at Phase 8c as the catching mechanism.

3. **Phase 8 split into 8a / 8b / 8c** (structural change). Previously Phase 8 was "Update Docs and Help" as a single monolithic phase. Now:
   - **8a** — Update smoke-test / example scripts. Must run before 8b so 8c has something to execute.
   - **8b** — Update user-facing docs (README, RELEASE-NOTES, CLAUDE.md, etc.).
   - **8c** — Live smoke test against a realistic target. **Hard gate** for any feature that talks to a remote API. Roll target to baseline, run script, observe in a browser, isolate any bugs with direct API probes, TDD fix, re-run end-to-end, capture output for the PR body.

4. **Fixture visibility rule** (new Phase 8a guidance). A 1×1 red PNG is a valid bit-level fixture — it uploads, it serves at 200 OK with the correct MIME type, `file` identifies it as a valid PNG — but it's invisible to a human browsing the rendered site. "Fit for purpose" for a smoke test that includes browser validation must include "visible to a human at a glance." The updated `bootstrap-site.sh` uses a 256×256 red block with a white X across both diagonals, clearly a placeholder, hand-rolled with stdlib PNG writer so there are still zero external fixture dependencies.

5. **Persistent + transient pattern for state-machine smoke tests** (new Phase 8a guidance). For any feature with a state machine (comment moderation, publish workflow, user roles), the smoke test should create **two** artifacts: one persistent that's approved immediately and left in place as a rendered-site artifact, and one transient that walks the full state machine and gets cleaned up at the end. The mid-run list exercises multi-result handling; the post-exit state proves the rendered-site integration works without accumulating cruft across runs.

### Cycle shape — by the numbers

- **Branch commits:** 11 total (2 from CCW + 9 from local resume)
- **Tests:** 311 at start → 405 after CCW's Phase 3 → 408 after local resume's Phase 4 refactor (3 taxonomy-case tests) and Phase 8c fix (3 comment-status tests). Net: +97 from v0.7.0.
- **Coverage:** 99% overall package, 100% on `wpa/comment.py` and `wpa/term.py`.
- **CI runs:** ~5 on the branch across all phases, every one of them green on all 6 jobs (ubuntu 3.9/3.11/3.12/3.13, macos 3.12, windows 3.12).
- **Live smoke-test runs:** 5 full end-to-end runs against CT 118, each preceded by a `pct rollback 118 wpa_baseline`. First caught the `status=approved` bug, second reproduced it, third verified the fix, fourth verified the new 256×256 fixture, fifth verified the persistent+transient comment pattern.
- **Follow-up issues:** 3 in this repo + 1 cross-repo issue + 1 cross-repo PR.
- **Master workflow updates:** FeatureDevelopmentChecklist v2.3 → v2.4, 5 lessons propagated.

### Release Checklist (pre-tag, archived)

- [ ] Bump `wpa/__init__.py` version to `0.8.0`
- [ ] Move this file's contents into `RELEASE-NOTES.md` as the new top entry
- [ ] Update `wpa-prd.md` Phase 4 row to **COMPLETE** (with a note that meta is deferred)
- [x] Run `bandit` and `pip-audit` and record results in the "Quality" section
- [x] Live-test `examples/bootstrap-site.sh` against CT 118 (wp-stage-18 @ 192.168.52.18) after rollback to the `wpa_baseline` snapshot, exercising the full v0.8.0 surface (user/media/page/post/comment/term/category/tag). Final run: clean end-to-end with visible red-X fixture image and persistent approved comment on Featured post.
- [ ] Tag `v0.8.0` and publish to PyPI

## v0.7.0 — Media CRUD + User Role Management (2026-04-14)

### What's New

- **`wpa media` subcommand** — Full CRUD for WordPress media via the REST API:
  - `wpa media list` — List media items with `--media-type` (image/video/audio/application), `--mime-type`, `--search`, `--per-page`. Supports all standard output formats and field selection.
  - `wpa media get <id>` — Fetch a single media item.
  - `wpa media import <file>` — Upload a local file as a WordPress media item (multipart upload) with optional `--title`, `--alt-text`, `--caption`, `--description`, and `--post` (parent post ID).
  - `wpa media delete <id>` — Trash a media item; `--force` permanently deletes.
- **`wpa user get <id>`** — Retrieve a single WordPress user, complementing the existing `list` / `create` / `update` / `delete` commands.
- **`wpa user set-role <id> <role>`** — Shortcut for changing a user's role without going through `wpa user update`. Follows the wp-cli `wp user set-role` convention.
- **Module additions** — New `wpa/media.py` module (`list_media`, `get_media`, `import_media`, `delete_media`, `validate_fields`). `wpa/user.py` extended with `get_user` and role management. CLI wired via argparse subparsers following the existing `post`/`page`/`user` patterns.

### Quality

- 311 tests (+39 from v0.6.0), 98% coverage | bandit clean | pip-audit: 5 pre-existing transitive CVEs noted (unpinned deps, unrelated to release scope)
- Media upload uses multipart form data via `WPApiClient` — no new dependencies

### Closes

- #23 — Media CRUD + user enhancements

---

## v0.6.0 — API Client Layer + Post/Page CRUD (2026-03-23)

### What's New

- **Shared API client** (`WPApiClient`) — All HTTP requests now go through a single, centralized REST client in `api.py`. Only `api.py` imports `requests`. Custom exceptions (`WPApiError`, `WPConnectionError`, `WPTimeoutError`) replace the old `sys.exit(1)` error pattern.
- **`wpa post` subcommand** — Full CRUD for WordPress posts: `list`, `get`, `create`, `update`, `delete`. Rich filtering with `--status`, `--author`, `--category`, `--tag`, `--search`, `--orderby`, `--order`, `--per-page`.
- **`wpa page` expansion** — Full CRUD for pages: `list`, `get`, `create`, `update`, `delete`. Filtering with `--status`, `--search`, `--parent`, `--orderby`, `--order`. Page create accepts markdown files or `--title`/`--content` flags.
- **Formatter extensions** — New output modifiers across all list commands: `--ids` (output only IDs), `--count` (output only count), `--field` (output a single field per result).
- **`--debug` flag** — Available on all commands, prints HTTP request/response details for troubleshooting.
- **Module refactor** — `publish.py` and `user.py` refactored to use `WPApiClient`. Dead code removed, double config load fixed.

### Quality

- 272 tests (+120 from v0.5.1) | 75% coverage | ruff clean | bandit clean | pip-audit clean
- Coverage note: `cli.py` argparse wiring is 44% covered — business logic modules are 91-100%

### Closes

- #21 — API client layer + post/page CRUD

---

## v0.5.1 — Security Hardening & Refactor (2026-03-21)

### What's New

- **User ID validation** — `update` and `delete` now validate that `user_id` is a positive integer before interpolating into the API URL, preventing path injection via the library interface
- **Invalid JSON handling** — API responses with valid status codes but malformed JSON now produce a clean error message instead of an unhandled traceback
- **Response body sanitization** — Non-JSON error responses are stripped of newlines before display
- **Empty update guard** — `wpa user update` with no field flags now exits with a helpful message instead of sending an empty payload
- **Internal refactor** — Consolidated duplicated request/error handling into shared `_request()` helper; extracted `_users_endpoint()` to eliminate 4x URL construction

### Quality

- 152 tests (+7 security tests) | ruff clean | bandit clean | pip-audit clean

### Tools Used

- `bandit` — static security analysis (0 findings)
- `pip-audit` — dependency vulnerability scan (0 findings)

---

## v0.5.0 — User Management (2026-03-21)

### What's New

- **`wpa user` subcommand** — Full CRUD for WordPress users via the REST API, following wp-cli conventions: `list`, `create`, `update`, `delete`
- **Shared output formatter** — `--format` flag supports `table` (default), `json`, `csv`, `tsv` output. Reusable across future list commands.
- **Field selection** — `--fields id,username,email,roles` to control which columns appear in output
- **List filtering** — `--role editor` and `--search "jane"` narrow results server-side
- **Private TLD recognition** — `.lan`, `.local`, `.test`, `.internal` hostnames now recognized as private addresses (HTTP allowed with warning)
- **GETTING-STARTED.md** — Setup guide covering REST API configuration, Application Passwords, Wordfence compatibility, and HTTP staging sites

### Known Limitations

- **Wordfence WAF blocks DELETE** — Sites running Wordfence may return 403 on `wpa user delete`. See [GETTING-STARTED.md](GETTING-STARTED.md#wordfence-waf-blocks-delete-requests) for workarounds.

### Quality

- 145 tests | 99% coverage
- Live-tested against WordPress 6.x staging site (list, create, update verified; delete blocked by Wordfence WAF)

### Closes

- #16 — User management subcommand

---

## v0.4.0 — Python Package with Subcommand CLI (2026-03-01)

### What's New

- **Proper Python package** — Restructured from single-file script (`wp-publish.py`) to `wpa/` package directory with `config.py`, `publish.py`, and `cli.py` modules
- **Subcommand CLI** — New command structure: `wpa publish`, `wpa page create`, `wpa site add`, `wpa site list`
- **PyPI-ready** — `pyproject.toml` with console script entry point, installable via `pip install wpa`
- **Python 3.9+ support** — Expanded compatibility from 3.11+ to 3.9+, CI matrix now includes 3.9

### Breaking Changes

- The old `python3 wp-publish.py` invocation is replaced by `wpa` commands
- `--new-site` flag replaced by `wpa site add` subcommand
- `--site` flag now used with subcommands: `wpa publish --site mysite file.md`
- `requirements.txt` and `requirements-dev.txt` replaced by `pyproject.toml`

### Quality

- 97 tests | 99% coverage
- CI matrix: 6 jobs across 3 OS × 4 Python versions (3.9, 3.11, 3.12, 3.13)

### Closes

- #13 — Refactor for PyPI package distribution

---

## v0.3.0 — HTTP for Private/LAN Addresses + Multi-Platform CI (2026-02-25)

### What's New

- **HTTP allowed for private/LAN addresses** — `http://` URLs accepted for RFC 1918 private IPs (10.x, 172.16-31.x, 192.168.x), loopback (127.x), and `localhost`. HTTPS still required for all public addresses.
- **Credential warning** — Prints a warning when HTTP is used on a private address: credentials are not encrypted in transit.
- **Multi-platform CI** — Test matrix expanded to Linux (Python 3.11/3.12/3.13), macOS (3.12), and Windows (3.12) — 5 jobs total.

### Security

- HTTPS enforcement unchanged for public addresses — no regression
- HTTP on private addresses prints explicit warning about unencrypted credentials
- Uses Python's `ipaddress` module for reliable RFC 1918/loopback detection
- `localhost` hostname special-cased as private

### Quality

- 97 tests | 99% coverage
- CI matrix: 5 jobs across 3 OS × 3 Python versions

### Closes

- #7 — Allow HTTP for private/LAN addresses
- #9 — Multi-platform CI test matrix

---

## v0.2.1 — CI Pipeline and Improved CLI Help (2026-02-25)

### What's New

- **GitHub Actions CI** — Automated testing on push and PR: pytest with coverage, ruff lint, ruff format
- **Improved CLI help** — `--help` now shows usage examples, config file location, and first-run guidance
- **3 new tests** for CLI help output validation

### Quality

- 72 tests | 99% coverage
- CI pipeline: pytest + ruff check + ruff format on Ubuntu / Python 3.12

### Closes

- #2 — CI pipeline
- #5 — Improved CLI help

---

## v0.2.0 — Interactive Site Config with XDG Storage (2026-02-25)

### What's New

- **Multi-site support** — Store configs for multiple WordPress sites at `~/.config/wpa/<site-name>/.env`
- **`--site` flag** — Select a named config non-interactively (`--site mysite`)
- **`--new-site` flag** — Interactive config creation with password masking via `getpass`
- **`WP_ADMIN_PATH`** — Configurable admin path per site (defaults to `wp-admin`)
- **Auto-selection** — Single config used automatically; multiple configs prompt for selection
- **Migration** — Offers to migrate existing repo-root `.env` to XDG location
- **`--version` flag** — Display current version

### Security

- Credentials stored outside repo at `~/.config/wpa/` with `600` permissions
- Password input hidden during interactive setup
- HTTPS enforced during config creation and loading
- Site names validated (alphanumeric + hyphens only — prevents path traversal)
- Overwrite protection for existing configs

### Quality

- 69 tests | 99% coverage
- All 20 original v0.1.0 tests still passing

### Closes

- #1 — Multi-site support
- #3 — Configurable wp-admin path
- #4 — Interactive site config management with XDG storage

---

## v0.1.0 — WordPress Page Publisher (2026-02-25)

### Features

- Parse markdown files with YAML frontmatter (title, slug, status)
- Convert markdown to HTML and POST to WordPress REST API `/wp-json/wp/v2/pages`
- WordPress Application Password authentication (WP 5.6+)
- Default status is always `draft` — never publishes unless explicitly set

### Security

- HTTPS enforced for site URL — rejects HTTP to protect credentials in transit
- Status validation — only accepts `draft`, `publish`, `pending`, `private`
- Connection error handling — timeouts and network failures produce clear messages
- Credentials stored in `.env` only, excluded from git

### Quality

- 20 tests | 99% coverage
- All HTTP calls mocked — no real API calls in tests
- pytest + pytest-cov test infrastructure

### Stack

- Python 3.12, requests, python-frontmatter, markdown, python-dotenv
- Zero server-side dependencies — pure REST API client
