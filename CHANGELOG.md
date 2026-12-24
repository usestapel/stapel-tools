# Changelog

## [Unreleased]

## [0.92.5] — 2026-12-24

### Upgrade — generated projects

- **The release-age exemption** is added by hand to an existing project: put
  these two lines into `frontend/pnpm-workspace.yaml` and commit them. If the
  file already has a `minimumReleaseAgeExclude` list, add only the second line.

  ```yaml
  minimumReleaseAgeExclude:
    - '@stapel/*'
  ```

- **The new pins reach an existing project only when its pins are moved.** When
  moving them:
  - stapel-chat 0.20.0 (`>=0.20.0,<0.21`): read its Upgrade section first. It
    adds the workspace boundary (`WORKSPACE_BOUNDARY`, on by itself where
    stapel-workspaces is installed) and migrations 0014 and 0015, and its
    rollout has a required order.
  - `@stapel/core` 0.39.0 is the floor of several of the new pair releases, so
    the frontend pins move together.
  - `@stapel/billing-react` 0.16.0 types `checkout_url` and `portal_url` as
    `string | null`; `@stapel/notifications-react` 0.17.0 passes on only web,
    `mailto:`, `tel:` and path push links.
- A project generated with `tasks` before this version has the backend only.
  Its frontend does not gain the screens by itself.

### Added

- The `tasks` brick in the composition registry, delivered by
  `@stapel/tasks-react` 0.4.0: `tasks.boards` (the board list, `tasks`) and
  `tasks.board` (one board, `tasks/:boardId`). A generated project that selects
  `tasks` mounts both; the list is a container page that opens a board at its
  address.

### Changed

- Backend pins follow PyPI: stapel-core 0.107.0 → 0.107.6, stapel-auth 0.57.1 →
  0.57.3, stapel-cdn 0.35.1 → 0.35.2, stapel-profiles 0.24.0 → 0.24.1,
  stapel-workspaces 0.44.0 → 0.44.1, stapel-chat 0.19.1 → 0.20.0, stapel-docs
  0.11.1 → 0.12.0, stapel-tasks 0.5.0 → 0.5.1, stapel-video 0.16.0 → 0.16.1,
  stapel-search 0.18.5 → 0.18.6, stapel-moderation 0.10.1 → 0.10.3.
- Frontend pins follow npm: `@stapel/core` 0.38.1 → 0.39.0,
  `@stapel/shell-react` 0.22.0 → 0.22.1, `@stapel/auth-react` 0.34.0 → 0.35.0,
  `@stapel/billing-react` 0.15.0 → 0.16.0, `@stapel/categories-react` 0.36.1 →
  0.37.0, `@stapel/cdn-react` 0.11.0 → 0.11.1, `@stapel/chat-react` 0.28.0 →
  0.30.0, `@stapel/gdpr-react` 0.4.2 → 0.4.3, `@stapel/listings-react` 0.43.2 →
  0.43.3, `@stapel/moderation-react` 0.5.0 → 0.5.2,
  `@stapel/notifications-react` 0.16.0 → 0.17.0, `@stapel/orders-react` 0.3.1 →
  0.3.3, `@stapel/profiles-react` 0.27.2 → 0.27.3, `@stapel/recordings-react`
  0.13.1 → 0.13.2, `@stapel/search-react` 0.52.3 → 0.52.4.

### Fixed

- Generated projects install on the day of a `@stapel/*` release. pnpm 11
  refuses, under `--frozen-lockfile`, a lockfile entry published less than a
  day ago (`ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION`), so an image build could
  fail for 24 hours after each release of ours. `frontend/pnpm-workspace.yaml`
  now exempts the `@stapel/*` scope through `minimumReleaseAgeExclude`; the
  age rule is unchanged for every other dependency.

## [0.92.4] — 2026-12-23

### Upgrade — `stapel-exposure-lint`

- **What changes for hooks and workflows.** Every command line in use is still
  accepted and the exit codes mean the same (0 clean, 1 findings, 2 no verdict),
  but some runs that passed now fail:
  - a repository with any remote that fetches from or pushes to the `usestapel`
    organisation is checked as a public one, whatever its manifest or
    `.stapel-visibility` says. For a private repository mirrored into the
    organisation run `git config --local stapel.visibility private` in each clone:
    its files decide again (CI ignores the key);
  - a public or unrecognised project without a list fails `--pushed` and
    `--commits` (EXP000); a private one with no remote of the organisation
    still passes them with a banner, unless `--strict`, `--require-names` or CI
    asks for the list, as before;
  - a file or directory that cannot be read is exit 2 with `--strict`,
    `--require-names`, `--commits` and in CI. In a public project `--pushed` and
    `--commits` are exit 2 when git is missing, refuses the repository or cannot
    read an object, and so is `--commits` outside a repository; in any other
    repository those modes are exit 2 when git cannot say where it pushes;
  - a new branch or tag whose name holds a private name fails `--pushed`
    (EXP004);
  - `--pushed ""` is a usage error; it used to scan the working tree;
  - `make release-check` of this repository needs npm and the network.
- **A finding no longer shows the name or the line.** It gives the file and
  line, the kind of object, and the hash of the list entry; a path that itself
  holds a name is printed as a hash. `--local-detail` shows the matched line at
  a terminal and is refused when `CI` is set. In CI the output is one verdict
  line with counts, and `--json` has no locations there. Anything that parsed
  the messages must read `rule`, `kind`, `path`, `line` and `entry` instead.
- `--allow-empty` does not excuse a missing list in a public project's `--pushed`
  or `--commits`. A contributor without the list sets
  `STAPEL_EXPOSURE_LINT_NO_LIST=contributor`; it is ignored when any remote
  pushes to the `usestapel` organisation, and README lists where else. In a
  fork's clone that also fetches from the organisation, run
  `git remote set-url --push upstream no-push`.
- **An exception excuses its own token only.** `!acme-widget` no longer covers
  `acme widget` or `acme. Widget`; list the spelling with a space if it is meant.
- **It finds more**, so a tree that was green can turn red. For a real word add
  a `!token` exception to the list. `.lock` files are now read.

### Changed — `stapel-exposure-lint` matches a name however it is spelled

- Names are found regardless of full-width letters, accents, zero-width
  characters, separators or a line break inside the name, look-alike Latin,
  Cyrillic and Greek letters, and `\uXXXX`, URL and HTML escapes. It was a
  lower-cased substring test. README says what is still not caught.
- File names and paths are checked, those of binary files included; with
  `--pushed` also the message of an annotated tag and, for a new ref, branch and
  tag names (EXP004; `--ref NAME` names them explicitly).
- Text that is not valid UTF-8 is read instead of skipped; skipped binary and
  vendored files are counted in the summary line. A tree git cannot read is
  exit 2, where it used to pass.
- Symbolic links in the working tree are checked by name and target instead of
  being followed. Objects replaced with `git replace` are read as they are pushed.
- An unexpected error prints its type only, never a traceback.
- New: `--selftest FILE` fails unless the list and the engine flag every place
  known to hold a private name, so an incomplete list cannot look green.
- New: `STAPEL_PRIVATE_NAMES_EXTRA_FILE`, a second list for spelling variants.

### Changed — the generated pre-push hook

- It refuses the push when `stapel-exposure-lint` is not on `PATH`, where it
  skipped the check, and for a new ref passes `--ref` with the name the remote will
  show, so it needs stapel-tools 0.92.4. The hook's version marker is still v3 and existing
  hooks are not touched: copy the stage from the template to get it.

### Changed — registry pins

- stapel-chat 0.18.0 → 0.19.1 (renders `>=0.19.1,<0.20`)
- stapel-notifications 0.36.0 → 0.37.0 (renders `>=0.37.0,<0.38`): a type in
  `STAPEL_NOTIFICATIONS["TYPES"]` without a `channels` list refuses startup
  (`stapel_notifications.E016`), and there is one migration. The scaffold declares
  no types of its own.
- stapel-video 0.15.0 → 0.16.0 (renders `>=0.16.0,<0.17`): migrate before the new
  code serves requests. `MEDIA_BOUNDARY` is left undeclared, which keeps the old
  behaviour and warns at boot (`stapel_video.W011`); its changelog has the rollout.
- Frontend pins raised to the packages npm serves: `@stapel/auth-react` 0.34.0, `@stapel/notifications-react` 0.16.0, `@stapel/search-react` 0.52.3, `@stapel/video-react` 0.5.0, `@stapel/core` 0.38.1, `@stapel/tokens-antd` 0.24.0, `@stapel/shell-react` 0.22.0, `@stapel/eslint-plugin` 0.22.1, `@stapel/tokens` 0.10.0.

### Added — `make index-check`

- Every PyPI pin and every npm pin of the registry must exist on its index
  (`scripts/check_registry_index.py`). It needs the network and npm, so it is
  not in `make check`; it fails when an index gives no answer, after three tries
  for npm, and names a yanked pin as yanked. CI's e2e job and
  `make release-check` run it.

### Fixed

- The bootstrap admin's e-mail is written together with its verified flag
  (`bootstrap_lib.sh` and the `moderation_lead` command), where the user model
  has that field.

### Note for integrators

Projects generated earlier carry the old bootstrap e-mail write: in
`bootstrap_lib.sh` and `moderation_lead`, save `is_email_verified` in the same
`save()` as `email`.

## [0.92.3] — 2026-12-23

Patch: registry pins, the renamed workspace bootstrap command, and a refusal of
`gdpr` without `auth`.

### Changed — registry pins

- stapel-billing 0.29.1 → 0.29.2 (renders `>=0.29.2,<0.30`)
- stapel-notifications 0.35.2 → 0.36.0 (renders `>=0.36.0,<0.37`)
- `@stapel/core` 0.37.0 → 0.38.0
- `@stapel/image` 0.6.2 → 0.6.3
- `@stapel/workspaces-react` 0.25.0 → 0.25.1

stapel-billing 0.29.1 is skipped: projects generated by 0.92.2 should move to 0.29.2.

### Fixed

- The generated bootstrap (and the minimal preset's `make run` and README) calls
  `manage.py workspaces_provision_space`. `provision_space` is a deprecated
  alias since stapel-workspaces 0.44.0 and warned on every boot.
- `gdpr` without `auth` is refused for monolith and minimal projects
  ("gdpr requires auth: add auth or drop gdpr"). Such a project failed
  `manage.py check` with `gdpr.E021` on stapel-gdpr 0.10.0.
- The pin gate (`scripts/check_pypi_pins.py`) names a yanked pin as yanked,
  with the yank reason, and no longer lets `ahead_of_pypi` excuse it.

### Note for integrators

Generated compose files require `STAPEL_ENV_FILE` (since 0.88); callers that
invoke docker compose directly must set it, as `deploy/deploy.sh` and the
generated `.env.local` do.

## [0.92.2] — 2026-12-23

Patch: new `stapel-command-lint` (CMD001/CMD002, warnings only) and registry
and frontend pins brought up to PyPI and npm.

### Added — `stapel-command-lint`: CMD001/CMD002, one command name shipped by two apps

Django runs the command of whichever app is listed first in `INSTALLED_APPS`
and drops the other silently, so a library release that adds a command can
switch off a consumer's command of the same name with no consumer edit.
CMD001 reports two `stapel_*` packages sharing a command name, CMD002 a
`stapel_*` package and a host app. Both are **warnings**: `stapel-verify`
prints them and stays green; `stapel-command-lint --strict` exits 1. A library
alias that hands over to another app's command declares it with
`__stapel_defers_to_host__ = "<canonical command>"`. Composed into
`stapel-verify` on the `python` surface; static, boots no Django. Every run
states what it compared (`compared N commands from M stapel packages and K
host commands`), and says "nothing to compare against" instead of reporting a
clean result when it found no package.

### Changed — registry and frontend pins follow PyPI and npm

PyPI: stapel-notifications 0.35.2 (renders `>=0.35.2,<0.36`), stapel-agent
0.42.2 (`>=0.42.2,<0.43`), stapel-classified 0.12.0 (`>=0.12.0,<0.13`),
stapel-billing 0.29.1 and stapel-realtime 0.3.1 (patch floors). npm: `@stapel/core` 0.37.0,
`@stapel/chat-react` 0.28.0, `@stapel/notifications-react` 0.15.0,
`@stapel/listings-react` 0.43.2. Also stapel-workspaces 0.44.0
(`>=0.44.0,<0.45`), stapel-gdpr 0.10.0 (`>=0.10.0,<0.11`) and stapel-cdn 0.35.1
(patch floor), stapel-tasks 0.5.0 (`>=0.5.0,<0.6`) and stapel-video 0.15.0
(`>=0.15.0,<0.16`). Generated projects move accordingly.

### Fixed — `stapel-cdn-lint` flagged its own vocabulary

`stapel-cdn-lint .` in this repository reported two CDN002 errors on the
constant that defines the names the rule looks for. That one file of this
distribution is now read as the definition; a `sync_cdn_refs` call there, or
the names anywhere else, are still reported. `make cdn-inversion` compares
courses, cms and moderation with their released fixes (v0.2.0, v0.2.0,
v0.10.1) instead of listing them as pending.

## [0.92.1] — 2026-12-22

Patch: a project whose CONFIG.MD was regenerated by 0.10.0–0.92.0 fails
`stapel-config-manifest --check` until it is regenerated once; rows under
`## project` that lost a backtick are repaired by hand first (see below).

### Fixed — `stapel-config-manifest` no longer eats backticks from CONFIG.MD cells

The cell parser stripped backticks from both ends of every cell and the
renderer never put them back. A Purpose that opens with a code span
(`` `STAPEL_COMM["ACTION_TRANSPORT"]` — where ... ``, `` `prod.py` — ... ``)
was rewritten without its opening backtick, so `--check` demanded the damaged
text. A Purpose that ends with a span lost its closing one; a Default written
as a code span (`` `4096` ``) or as a placeholder (`—`), and a Key, Source or
Required cell written as `` `env` `` or `true`, were rewritten in a different
spelling. Purpose is now kept as written; a Key, Source, Required or Default
cell is unwrapped only when it is exactly one code span, and its written form
is rendered back for as long as it still means what the entry says.

Upgrade: the damage dates from the first release that parsed CONFIG.MD
(v0.10.0, `stapel_tools.config_manifest`); every project generated or
regenerated since carries damaged rows. One regeneration with the fixed
version (`stapel-config-manifest <project>`) restores every row that comes
from a library's own CONFIG.MD (`## stapel-<lib>` sections), because those
are re-read from the library, not from the damaged file. Rows under
`## project` are preserved verbatim from the existing file, so the tool
cannot restore them: put the missing backtick back by hand once, then
regenerate (the output is then stable).

### Changed — registry and frontend pins follow PyPI and npm, again (2026-12-17)

PIN002 and the `--registry` stale-pin gate refused the rows after the first
bump of the day. PyPI (`pip index versions`): stapel-core 0.107.0 (the
scaffold now renders `>=0.107.0,<0.108`). npm (`npm view`): `@stapel/core`
0.36.1, `@stapel/eslint-plugin` ^0.22.0, `@stapel/image` 0.6.2.
stapel-realtime stays at 0.3.0 (the newest on PyPI) and stapel-analytics has
no registry row. Goldens move only in the frontend `package.json` hashes.

Upgrade note for generated projects: stapel-core 0.107 ships the event-store
migration `stapel_eventstore.0002_eventidclaim` and the checks
`stapel_eventstore.W001`-`W003` (W003 warns when event-id claims older than
twice the retention exist). A scaffolded monolith (auth, notifications,
billing, chat, realtime) passes `manage.py check` with the same findings as on
0.106.0 and migrates on sqlite through 0002; its beat schedule carries no
event-store maintenance entry.

### Changed — registry and frontend pins follow PyPI and npm (2026-12-17)

PIN002 and the `--registry` stale-pin gate refused the previous rows, so main
was red. PyPI (`pip index versions`): stapel-core 0.106.0, stapel-billing
0.29.0, stapel-cdn 0.35.0, stapel-realtime 0.3.0, stapel-auth 0.57.1,
stapel-notifications 0.34.3, stapel-attributes 0.9.6, stapel-mailtrap 0.2.2,
stapel-video 0.14.2, stapel-search 0.18.5, stapel-moderation 0.10.1. npm
(`npm view`): `@stapel/core` 0.35.0, `@stapel/eslint-plugin` ^0.21.0,
`@stapel/cdn-react` 0.11.0, `@stapel/auth-react` 0.33.0,
`@stapel/billing-react` 0.15.0, `@stapel/chat-react` 0.27.0. Goldens move only
in the frontend `package.json`, `nav.generated.ts` and `stapel.composition.json`
version stamps; the Python pins render into the requirements files, which no
golden covers.

Upgrade notes the new floors carry into generated projects: stapel-core 0.106
reads bool settings strictly (`conf.E005`; a non-boolean string fails
`manage.py check`), stapel-realtime 0.3 sends no journal frame on a resumable
socket before the client's `hello`, stapel-cdn 0.35 downscales stored originals
to 24 MP by default (`MAX_STORED_PIXELS`) and adds migration 0012.

### Fixed — frontend delivery diagnostics

- FED001, FED005 and FED006 findings tied to a volume mount now point to the Compose
  declaration instead of the nginx config. Update path:line baselines for
  these findings. Both the Compose mount and the nginx root or alias remain
  valid suppression sites without a spurious ESC002 warning.

## [0.92.0] — 2026-12-16

Minor: `stapel-verify` composes `stapel-cdn-lint`, whose CDN001-CDN004 are
errors — a tree that stores a CDN ref outside a `CdnRef*` field, or claims by
hand, turns red on upgrade. Holder releases that pass: posts 0.3.0, feed
0.2.0, profiles 0.24.0, listings 0.31.0, chat 0.18.0, orders 0.3.0,
reservations 0.2.0, categories 0.26.1, mailtrap 0.2.2, search 0.18.5.

### Added — `stapel-cdn-lint`: a CDN ref is stored in a `CdnRef*` field, nowhere else

stapel-cdn reaps every upload nobody claims 48 hours after upload. Before
stapel-core 0.105.0 each module registered its claims by hand, in four
dialects, and forgot it elsewhere: a host project lost every post photo two
days after upload because the posts library never claimed. Core 0.105.0 made
the field type own the claim (`CdnRefField` / `CdnRefListField` +
`cdn_claim = CdnClaim(...)`); this release adds the static guard, composed
into `stapel-verify` (and so into every generated project's and library's
pre-commit and CI).

* **`stapel_tools/cdn_lint.py`** (`stapel-cdn-lint`, AST only, `--json`,
  `--strict`):
  * **CDN001** (error) a plain `CharField` / `TextField` / `JSONField` /
    `ArrayField` named in core's `MEDIA_FIELD_NAMES` (read from the installed
    core's source, no Django import; a fallback copy is held equal by a test),
    or hinted as CDN by `help_text`, comment or a CDN-ref validator. Waiver:
    `CDN_EXEMPT_FIELDS = {"field": "reason"}` (the attribute boot check
    `stapel_core.cdn.E003` reads); an empty reason is itself CDN001.
  * **CDN002** (error) `sync_cdn_refs(...)`, or the comm name
    `"cdn.refs_sync"` / `"cdn.ref.sync"`, outside stapel-core and stapel-cdn.
  * **CDN003** (error) `.update()` / `.bulk_update()` / `._raw_delete()` of a
    claim model writing a ref, `watch` or `entity_id` field (with `F()` named),
    and raw SQL writing a claim model's table, outside `claims.update` /
    `claims.bulk_update` or before a `claims.resync`. Reads migrations newer
    than the app's adoption of the type.
  * **CDN004** (error) a claim model whose `cdn_claim` has no `proof=`, or
    whose proof does not resolve to a test using
    `stapel_cdn.testing.sweep_survival`.
  * **CDN005** (warning) a library claim on the derived identity, or a stated
    identity no test pins.
  Every message names the fix. No `# noqa`: the exemption with a reason is
  the only waiver.
* **Inversion run** — `scripts/cdn_lint_inversion.py` (`make cdn-inversion`)
  lints `git archive` of each holder's pre-fix tag and fixed tag:
  posts v0.2.3 CDN001x2 → v0.3.0 clean; feed v0.1.0 CDN001x1 → v0.2.0 clean;
  profiles v0.23.4 CDN001x1 CDN002x1 → v0.24.0 clean; listings v0.30.3
  CDN001x1 CDN002x2 → v0.31.0 clean; chat v0.17.0 CDN001x1 CDN002x2 →
  v0.18.0 clean; orders v0.2.2 CDN001x2 → v0.3.0 clean; reservations v0.1.0
  CDN001x1 → v0.2.0 clean; categories v0.25.3 CDN001x3 → v0.26.1 clean;
  mailtrap v0.2.1 CDN001x1 → v0.2.2 clean (exemption); courses v0.1.0
  CDN001x1 and cms v0.1.0 CDN001x3 CDN002x1 with their fixes pending.
  moderation (`evidence`) and search (`card`) hold refs under neutral names
  that no AST rule sees; `manage.py cdn_claims_audit` walks the rows for
  that class.
* **Scaffold.** A service whose selection holds a claim module gets
  `optional "cdn-claims" python manage.py cdn_claims_sync` and
  `optional "cdn-claims-audit" python manage.py cdn_claims_audit` in
  `bootstrap.sh`, and `**get_cdn_claims_beat_schedule()` (daily `--since 72h`
  plus the weekly full scan, `stapel_core.cdn.W001`) in its beat schedule.
  Generated `models.py` files carry a commented `CdnRefField` /
  `CdnRefListField` + `cdn_claim` example with its proof-test stub, and
  `AGENTS.md` states the rule in one line.
* The `stapel-core` floor of the `test` extra is 0.105.0.

### Changed — registry pins follow PyPI and npm

CI's strict pin gate (PIN002) and the `--registry` stale-pin gate refused the
old rows. PyPI: stapel-core 0.105.1, stapel-cdn 0.33.0, stapel-profiles
0.24.0, stapel-categories 0.26.1, stapel-chat 0.18.0, stapel-listings 0.31.0,
stapel-moderation 0.10.0, stapel-orders 0.3.0 (the CDN-claims wave: ref
fields become `CdnRef*`, `AlterField` migrations with no DDL, no new
setting). npm: `@stapel/cdn-react` 0.10.0, `@stapel/chat-react` 0.26.1,
`@stapel/image` 0.6.1 (every pair's peer range admits it). Goldens move only
in the frontend version stamps.

## [0.91.0] — 2026-12-12

Minor: MIG004 refuses a NOT NULL column with only a Python default, which
0.90.0 accepted.

### Changed — MIG004: a NOT NULL column passes only when the database can fill it

A Python-level `default=` no longer satisfies MIG004. Django uses that
default to backfill the rows already in the table and then drops it from
the column, so the database has no default. Until the swap, and after any
rollback, the previous release's code INSERTs rows without the new column,
and every one of them fails with NotNullViolation.

- **AddField** NOT NULL on an existing model passes only with `db_default=`
  (Django ≥ 5.0; JSONField takes `db_default={}`/`[]`) or `null=True`.
  `db_default=None` counts as no default.
- **AlterField** that turns a nullable column NOT NULL is now also MIG004
  unless it has `default=`/`db_default=` (Django fills the existing NULLs
  from it before adding the constraint) or a data-carrying `RunPython`
  earlier in the same `operations` list. Any existing NULL row would
  otherwise abort the migration. MIG001 still reports the tightening
  separately when the file has no phase marker.
- **Fixing forward:** a later `AlterField` of the same field that adds
  `db_default=` (or `null=True`) clears the AddField's finding.
- **Exempt:** a table created in the same file, or, with `--base-sha`, in
  any migration file new since the base. ManyToManyField, GeneratedField
  and auto fields are also exempt.
- **Escape:** put `# noqa: MIG004` on the line where the
  `AddField(`/`AlterField(` call opens.

### Added — MIG004 grades new migrations only; history needs no change

A library that upgrades stays green with no configuration, and every
migration it writes from now on is graded in full. Nothing here reads git,
so a shallow CI clone with no tags gets the same answer as a laptop.

- **Published fleet migrations** whose Python-only default predates this
  rule are listed in `stapel_tools/_mig004_published.py`. The list has 160
  (app label, migration, model.field) entries. 159 are the findings on each
  library's newest published tag. The 160th is notifications 0015
  `notificationlog.reason`, already fixed forward in 0.34.1. MIG004 does
  not report listed entries. The list names fields, not apps or number
  ranges, so a new migration (or a new field added to an old one) is never
  covered. Nothing is added to it.
- **Not reported does not mean safe.** The 159 listed columns still have
  no database default. A process running a release older than the column
  (a rollback, or a laggard during a deploy) fails every INSERT into that
  table. Each library fixes this forward with an `AlterField` that adds
  `db_default` (same value). That migration also stops the entry from
  mattering.
- **Projects and repos outside that list** record their history in
  pyproject.toml. Migrations numbered at or below the app's entry are not
  graded by MIG004:

  ```toml
  [tool.stapel.migration_lint]
  mig004_baseline = { "billing" = "0009", "orders" = "0004" }
  ```

  `stapel-migration-lint . --write-baseline` writes it: for every app that
  still has a MIG004 finding it records the app's newest migration number
  in the nearest pyproject.toml (the file and table are created when
  absent). An entry never moves down, and other keys and trailing comments
  are kept. The new text is read back with tomllib before the file is
  written. A layout it cannot place the line in safely is refused with
  exit 2, and the file is left untouched. Run it once on upgrade, **on the
  published main** (on a feature branch it would record your own
  unreleased defect as history), review the diff, and commit it.
- **Configuration errors exit 2:**
  - a malformed baseline (not a table, a non-integer, a negative number,
    or a float such as `1.9`);
  - `tool.stapel.migration_lint` or `tool.stapel` that is not a table;
  - unreadable TOML;
  - a path that does not exist.
- **Where the baseline is read from:** the nearest pyproject.toml within
  the enclosing git checkout. Outside any checkout, only the linted
  directory's own pyproject.toml is read; an ancestor directory's file
  never configures the lint.
- **`CreateModelIfAbsent`** and similar `CreateModel` subclasses count as
  creating the table.

### Changed — registry pins follow PyPI and npm

- **Pins:** stapel-core 0.103.0 → 0.104.0 (`gated_urls(outside_canon=…)`
  and the INFO check `stapel_core.mounts.I001`; additive, no migration).
  stapel-auth 0.55.2 → 0.57.0 (0.56 adds the OAuth 2.1 authorization
  server behind `AUTH_OAUTH_SERVER`, off and not turned on by the
  scaffold, plus one additive migration; 0.57 reads the lockout tiers from
  `LOCKOUT_THRESHOLDS` / `LOCKOUT_WINDOW`, defaults unchanged).
  stapel-billing 0.26.0 → 0.28.0 (recipient and desk frozen on the
  payment, migration `0012` with database defaults; payment calls refuse
  to run inside a caller's transaction). stapel-cdn 0.31.4 → 0.32.0 (a
  private document downloads under its original name; no migration).
  stapel-notifications 0.33.0 → 0.34.1 (route axes: feed and push devices,
  which the bell and the push pane call, stay on; inbox and preferences
  are off by default; 0.34.1 gives `notificationlog.reason` a database
  default). stapel-workspaces 0.42.1 → 0.43.1 (route axes: email
  invitations stay on, phone invitations, my invitations and join codes
  are off by default; 0.43.1 gives the invitation columns database
  defaults). stapel-chat 0.15.4 → 0.17.0 (the location attachment, off;
  `reply_preview`, a message by id and `GET capabilities`; no migration).
- **Frontend pins follow npm:** `@stapel/chat-react` 0.25.0 → 0.26.0,
  `@stapel/cdn-react` 0.9.0 → 0.9.1 and `@stapel/image` 0.4.2 → 0.5.0
  (chat-react 0.26.0 peers `@stapel/image >=0.5.0`). The generated
  frontends change only in the pair version stamps.

## [0.90.0] — 2026-12-09

Minor, for two behaviour changes a caller can trip on: `--auth-kinds`
refuses a set that cannot start a first session (an argument 0.89.4
accepted), and a generated project's sign-in doors follow stapel-auth
0.55's new library defaults (below).

- **Pins:** stapel-core 0.99.5 → 0.103.0 (renders `>=0.103.0,<0.104`;
  delegated tokens stay off unless a service sets `STAPEL_DELEGATION`,
  shadow-row conflicts default to `keep_both`; 0.101 adds the config-gated
  URL surface, 0.102 marks only broker-accepted outbox events and gives a
  Task one terminal outcome, 0.103 the request-scoped delegation context;
  no migration, the scaffold sets no new key). stapel-workspaces 0.41.0 →
  0.42.1 (batch membership answers, per-workspace connectors switch; 0.42.1
  re-checks the actor's mandate under the workspace lock; no migration).
  stapel-docs 0.10.2 → 0.11.1 (paging on the document and folder listings;
  every delegation guard reads core's context; one additive migration;
  floors stapel-core 0.103.0). stapel-chat 0.15.0 → 0.15.4 (opt-in scoped
  subject cards, closed value sets declared as enums; the attachment link
  opens outside the active scope; an attachment described before the CDN
  measured it is not cached as final; no migration; floors stapel-realtime
  0.2.4). stapel-cdn 0.31.3 → 0.31.4 (a voice note is served with its
  audio Content-Type; no migration). stapel-realtime 0.2.3 → 0.2.4 (an accepted socket
  closes 4401 when its token expires). stapel-notifications 0.32.0 → 0.33.0
  (the code facade and erasure by address; additive, no migration; flash
  call stays off until a provider is set). stapel-recordings 0.48.0 →
  0.48.3 (a valid MP3 no longer fails `convert`; a run resumed weeks after
  it failed no longer overflows the latency column at finalize; no
  migration). stapel-gdpr 0.9.4 → 0.9.6
  (a failed archive deletion is retried instead of orphaned; one additive
  migration; a daily `reconcile_export_store` beat entry).
- **Frontend pins follow the stapel-react train on npm**: `@stapel/core`
  0.34.0 (`themeBootstrapScript` in `@stapel/core/dom` from 0.33; every
  pair's client refreshes the session on 401 from 0.34; additive),
  `@stapel/eslint-plugin` ^0.18.0 (`tailwind-token-classes` follows class
  maps; the antd preset the scaffold uses leaves that rule off), and the
  pairs chat-react 0.24.1 (rooms and moderation of stapel-chat 0.15),
  workspaces-react 0.25.0 (membership entry of stapel-workspaces 0.41, the
  connectors switch of 0.42), notifications-react 0.14.0 (inbox and quiet
  hours of stapel-notifications 0.32) and billing-react 0.14.0 (reference
  payments of stapel-billing 0.26); all additive. The generated frontends
  change only in the pair version stamps (`package.json`,
  `nav.generated.ts`, `stapel.composition.json`). chat-react 0.24.1 →
  0.25.0 (the notification ask moves onto `@stapel/permissions-react`, a
  new peer npm installs; the nav manifest is unchanged) and
  `@stapel/eslint-plugin` ^0.19.0 (`stapel/interaction-needs-event`
  extends the analytics-event rule from clicks to every interaction); CI's
  `--registry` stale-pin gate refuses either behind npm.
- **stapel-auth 0.54.1 → 0.55.2, and the scaffold opens the auth surface
  its own consumers call.** From 0.55 a route block whose axis is off is not
  mounted (404, absent from the schema), and the guest door
  (`AUTH_ANONYMOUS`), `AUTH_SERVICE_API_KEYS`, `AUTH_ADMIN_API`,
  `AUTH_TOKEN_INTROSPECTION` and `AUTH_OPENID_DISCOVERY` are off by
  default. A generated monolith whose SPA routes auth's admin screens
  renders `AUTH_SERVICE_API_KEYS` (service keys) and `AUTH_ADMIN_API`
  (staff roles, create account, auth audit) as `True`; a project where a
  selected module admits guest-keyed writes (orders' add to cart) renders
  `AUTH_ANONYMOUS: True`; `stapel-new-service --stapel-apps stapel_auth`
  renders the two admin axes for a split deployment's auth service.
  Introspection and OpenID discovery stay off: the generated services
  verify tokens locally and call neither. A project with none of these
  consumers (no routed admin screen, no guest-keyed write, not an auth
  service) renders no surface axis, and an explicit `--module-config` value
  wins. The sign-in doors keep coming from the posture and `--auth-kinds`.
- **Default sign-in doors change with stapel-auth 0.55.** A project made
  with `--modules auth` and no `--auth-kinds` states no login axis, so it
  gets the library defaults, and 0.55 turned most of them off (read from
  `docs/capabilities.json`, v0.54.1 against v0.55.2): `AUTH_PHONE_LOGIN`,
  `AUTH_OAUTH_LOGIN`, `AUTH_SSO_LOGIN`, `AUTH_QR_LOGIN`,
  `AUTH_PASSKEY_LOGIN`, `AUTH_MAGIC_LINK_LOGIN`, `AUTH_ANONYMOUS`,
  `AUTH_PHONE_REGISTRATION`, `AUTH_OAUTH_REGISTRATION` and
  `AUTH_SSO_REGISTRATION` went from `True` to `False`; e-mail sign-in and
  registration, TOTP and the step-up defaults stay on. On top of that the
  public posture (`public_space`) reopens phone and SSO registration, so a
  freshly generated default project signs in by e-mail only and registers
  by e-mail, phone or SSO; on 0.89.4 every door but password was open. A
  project that needs another door lists it with `--auth-kinds`.
  0.55.1 mounts the Security page's password routes (`password/methods/`,
  `password/change/*`) whatever the password doors
  (`AUTH_PASSWORD_MANAGEMENT`, on by default, never rendered), so an
  e-mail-code project (`--auth-model internal --auth-kinds email`) no
  longer answers its password panel with 404; forgot-password stays
  mounted only with a password door. `GET capabilities/` reports every
  axis (`password`, `admin`, `openid`, `step_up`, the new `login` and
  `registration` fields), and `@stapel/auth-react` 0.29.0 → 0.32.0 reads
  it: the Security page's password, two-factor, contact, QR and SSO
  widgets and the operator console render nothing (or say the console is
  off) where the deployment does not mount their routes, instead of a 404
  error. 0.55.2 mounts `me/`, `logout/` and `verify/` behind any sign-in
  door: on 0.55.0–0.55.1 a password-only project
  (`--auth-kinds password`) had no `me/` and no server-side sign-out. The
  test extra floors stapel-auth at 0.55.2, and
  `tests/test_auth_surface_axes.py` boots generated e-mail-only and
  password-only projects and checks that every Security widget whose
  capability is open finds its route mounted.
- **`--auth-kinds` refuses a set that cannot sign anybody in the first
  time**: only `qr` and/or `passkey` (QR needs a signed-in device, a
  passkey is registered from a session). `magic` starts a first session
  under `--auth-model internal`, whose accounts are created inside (a
  magic link signs an existing active account in), so a passwordless
  in-house tool is accepted; under `--auth-model public` a set without
  phone, email, password, oauth or sso is refused, because a magic link
  lets nobody register and a public project exists for that. Known
  product limits that stay allowed: `--auth-model anonymous` (guests only,
  by design) and a password-only project, whose Security page offers no
  e-mail or phone change because the account has no such channel.
- **Registry: `ahead_of_pypi` is `False` for promotions, delivery,
  inventory, cms, courses, referrals, feed and reservations** — each
  0.1.0 is on PyPI (pypi.org/simple). They stay `released: False` (refused
  without `--allow-unreleased`); with the flag a project now installs
  `stapel-<brick>>=0.1.0,<0.2` from PyPI instead of an editable or
  vendored workspace checkout.
- **`config/scopes.py` answers chat's fan-out in one query.** The generated
  chat provider maps `scope_members` → `members_among` and
  `capability_holders` → `holders_among` (stapel-workspaces 0.42), so a
  message fanning out to a room costs one membership query, not one per
  participant.

## [0.89.4] — 2026-12-02

- **Pins:** stapel-notifications 0.31.1 → 0.32.0 (categories and
  priorities, an inbox independent of push, quiet hours, SMS to a raw
  number; migration `0015` adds four tables and one defaulted column). Every
  new setting is off by default, so the generated settings do not change and
  a generated project behaves as on 0.31. A host that turns on quiet hours
  schedules `manage.py release_deferred_notifications` every minute; one
  that sets `INBOX_RETENTION_DAYS` schedules `manage.py
  prune_notification_inbox`. The scaffold does not schedule either yet.

## [0.89.3] — 2026-12-02

- **Pins:** stapel-chat 0.14.1 → 0.15.0 (access-restricted subject rooms,
  room topics, message moderation, notifications off by default; migrations
  `0010`–`0012` only add columns). stapel-recordings 0.48.0 is on PyPI: the
  scaffold renders `stapel-recordings>=0.48.0,<0.49` instead of an editable
  sibling install.
- **`config/scopes.py` answers chat's capability questions.** Chat 0.15
  asks `holds_capability` (a room's `read_capability` / `write_capability`)
  and `can_moderate` (hide, unhide, move); both are closed on chat's base
  class, so the generated provider admitted no capability holder and no
  moderator. It now answers both from the workspace role (`chat.moderate`
  for moderation). Membership fan-out still asks `is_scope_member` once per
  participant: stapel-workspaces has no batch membership query yet.

## [0.89.2] — 2026-12-02

Pins moved across three registry minors, so the strict pin gate (PIN002)
admits what PyPI serves again; one generated-file lint fix.

- **Pins:** stapel-billing 0.25.1 → 0.26.0 (reference payments, provider
  registry; every new setting defaults off), stapel-workspaces 0.40.0 →
  0.41.0 (phone invitations, join codes, join requests; additive, off by
  default), stapel-chat 0.13.0 → 0.14.1 (socket wire contract; REST
  unchanged). The generated settings do not change. stapel-recordings
  0.48.0 stays an editable sibling install until it is on PyPI.
- **`config/scopes.py` passes the service's own `ruff check .`**: its imports
  are one sorted block (workspaces + chat failed isort I001) and the tasks
  provider has no line over the service's 110 columns.
- **Frontend pins follow the stapel-react train on npm**: `@stapel/core`
  0.32.0, `@stapel/shell-react` 0.21.0, `@stapel/tokens-antd` 0.23.0 (both
  peer core `>=0.32.0`), `@stapel/tokens` ^0.9.0, `@stapel/eslint-plugin`
  ^0.17.0, and the pairs auth-react 0.29.0, billing-react 0.13.0, cdn-react
  0.9.0, moderation-react 0.5.0, chat-react 0.23.3, forms-react 0.4.4,
  orders-react 0.3.1, recordings-react 0.13.1, translate-react 0.3.2,
  vocabularies-react 0.5.2. All additive (root exports for any skin, the
  `@stapel/core/dom` entry). The generated default theme carries the new
  `scales.blur` of `@stapel/tokens` 0.9.0.
- **The generated ESLint config leaves another paradigm's rules off.** It
  raises every stapel rule outside the strict preset to error; eslint-plugin
  0.17.0's `stapel/tailwind-token-classes` belongs to the `tailwind` preset
  and failed every file of an antd project for want of a Tailwind token
  manifest. A rule only another paradigm's preset turns on is not raised.
- **A storefront with legal links renders without a `<SiteProvider/>`.** Its
  footer mounted `SiteLegalFooter`, which reads `useSite()` and throws when no
  provider answers, and the scaffold mounts none: `/` rendered the router's
  error page (the generated shell test said so). The footer is guarded by
  `useOptionalSite()` like the brand; the legal links render either way.

## [0.89.1] — 2026-12-01

Found on a scaffolded stand: the generated SPA never loaded its token CSS, so
there were no `--stapel-*` custom properties and every `cssVar()` (the app's
and the pairs') resolved to nothing — colours silently inherited.

- **Every generated `src/main.tsx` imports `./stapel-tokens/tokens.css`**
  (the clean shell, the routed shell and the public container). A missing
  file is now a build error, not a colourless page.
- **`dev` and `build` run the `stapel-tokens` generator first**, so a fresh
  checkout and the Docker build produce `src/stapel-tokens/tokens.css`
  without a manual step. `gen:tokens`/`gen:tokens:check` are unchanged.
- `frontend-repo-init` notes that a repo keeping its own `package.json` needs
  the `gen:tokens` script before `dev`/`build`.

## [0.89.0] — 2026-11-30

Found on a freshly scaffolded Russian product: it spoke English, its sign-in
sat inside the member area's chrome with the whole menu around it, a visitor
already signed in got the form again, and `/app` was an empty frame.

- **`--locale en|ru|es`.** The product speaks one language. The frontend runs
  in it and registers every pair's `<pkg>/i18n/<locale>` catalogue after its
  English floor (the shell's too); the container's own copy has a Russian
  edition (`STOREFRONT_I18N_RU`, the section labels); `index.html` carries
  the `lang`. The backend gets `LANGUAGE_CODE` and `LANGUAGES` with that
  language alone. The language picker stays routed but leaves the menu.
  Also a composition-file key (`locale`).
- **Sign-in on a page of its own** (`navigation.signInLayout`, `--nav-sign-in`):
  `standalone` by default under an app header, `shell` under a storefront.
  Standalone sign-in renders in `StandaloneFrame` (the shell's theme, ground
  and stored light/dark choice, no header or menu) and is listed in
  `resolved.bare`.
- **A signed-in visitor is not shown the form.** `/login` is wrapped in
  `SignedInRedirect`, which sends a session that is already signed in on to
  the safe `?next=` (or `/app`). The auth panel only left after a sign-in
  that happened while it was open.
- **`/app` opens the first member destination** instead of an empty frame.
- Pins: stapel-recordings 0.47.0 and @stapel/recordings-react 0.13.0
  (`GET recordings/capabilities`), released while this was in CI.

## [0.88.2] — 2026-11-30

0.88.1 was tagged but never published: `@stapel/orders-react` 0.3.0 reached
npm during its CI run and the unreleased-pairs gate called the binding stale.

- **orders installs.** The binding is `@stapel/orders-react` 0.3.0, released;
  a selection that names orders gets the cart, checkout and order history.
  The storefront presets stay cart-free (`--modules shop orders` adds it), so
  the shop preset's pending note is gone rather than turned into a member.
- **Pair pins follow npm.** A stapel-react train published patch releases of
  21 pairs (the workspaces 0.40.0 contract bump) while 0.88.2 was in CI; the
  bindings pin what npm serves.

## [0.88.1] — 2026-11-30

0.88.0 was tagged but never published: its CI ran the generated project's
stand compose without `STAPEL_ENV_FILE` and the new guard refused it, as
designed. 0.88.1 carries everything in 0.88.0 plus:

- **CI and the printed hints run a stand as `deploy.sh` does.** The stand
  `config` step exports `STAPEL_ENV_FILE`; `create-project` prints the local
  command and `deploy/deploy.sh .env` instead of a bare `docker compose up`;
  the microservices README and the monitoring overlay say the same.
- **A clean KMP checkout builds.** With `--mobile-maven-repo local` the mobile
  project's `make stapel-local` clones stapel-kmp at the vendored pin and runs
  `publishToMavenLocal` (`MAVEN_REPO_LOCAL=<dir>` for another directory); the
  README lists it first. stapel-kmp is not on Maven Central yet, and the build
  resolved it from whatever the author's `~/.m2` held.
- **`.pnpm-store/` in the frontend `.gitignore`.** The local stack's pnpm
  writes its store at the root of the bind mount.

## [0.88.0] — 2026-11-30

A scaffolded recordings project accepts an upload out of the box. Found on a
freshly generated internal stand (`--modules auth agent recordings
--auth-model internal`): five gaps on one path, each invisible alone.

- **recordings without workspaces belong to their owner.** stapel-recordings
  files a recording under a workspace by default and asks stapel-workspaces
  for membership, failing closed; without workspaces selected no upload was
  ever accepted. Such a selection now declares
  `STAPEL_RECORDINGS["OWNERSHIP"] = "user"` (stapel-recordings 0.46.0).
- **An internal deployment names its own workspace.** With workspaces under
  `--auth-model internal` the generated settings carry
  `STAPEL_WORKSPACES["DEFAULT_WORKSPACE_ID"]` (minted once per project) and
  bootstrap runs `manage.py provision_space --owner $DJANGO_SUPERUSER_USERNAME`
  after the superuser step, so the bootstrap admin owns the instance instead
  of being a guest with no workspace (`stapel_workspaces.W002`). The minimal
  preset lists the same command in its README and `make run`.
- **ffmpeg in the image** when recordings or video is selected
  (`stapel_recordings.E006`); every other Dockerfile is byte-identical.
- **The bootstrap admin has its email.** `createsuperuser --noinput` reads
  only `USERNAME_FIELD` and `REQUIRED_FIELDS`, so `DJANGO_SUPERUSER_EMAIL` was
  dropped and the SPA's email sign-in could not reach the admin. Bootstrap now
  sets it when the admin has none and no other account holds the address.
- **The recordings list is a container page** (`RecordingsPage`): the
  uploader above the list and rows that open the recording. With workspaces
  the upload is filed under the active workspace from
  `@stapel/workspaces-react`'s selection; without, it names none. Mounted bare,
  the list showed an unfilled `renderCreateAction` slot and static rows.
- **Chat, tasks and video boot beside workspaces.** Their shipped providers
  are single-scope and refuse to boot next to workspaces (`stapel_chat.E005`,
  `stapel_tasks.E007`, `stapel_video.E009`), so a project selecting chat and
  workspaces never started. Such a selection now gets `config/scopes.py`
  (project code, built on `stapel_workspaces.scope`) and the settings point
  `SCOPE_PROVIDER` at it. Room creation, support operation and task admin ask
  `chat.rooms.create`, `chat.support.operate` and `tasks.admin`; the owner
  holds them all.
- **The container reads the env file that was chosen.** Service files pinned
  `env_file: ".env"`, and `--env-file` only sets compose interpolation:
  `deploy/deploy.sh .env.stage` checked `.env.stage` and ran on `.env`, and a
  clean clone's local stack failed on a missing `.env` (extends merged it next
  to `.env.local`). Service files now read `${STAPEL_ENV_FILE:?}`; `.env.local`
  names itself, `deploy.sh` and `verify-stand-state.sh` export it, and
  `deploy.sh` refuses a service file that pins its own `env_file`.
- Pins: stapel-workspaces 0.40.0 (`provision_space`, `scope`),
  stapel-recordings 0.46.0 (`OWNERSHIP`), @stapel/recordings-react 0.12.0 (the
  uploader reads it), stapel-chat 0.13.0.

## [0.87.0] — 2026-11-20

The scaffold does itself what generated projects used to work around.

- **Own pages carry their labels.** `frontend/src/app.labels.json`
  (`{"en": {"<labelKey>": "Parts"}}`) is the project's, written once and never
  regenerated; the generated `src/app.labels.generated.ts` registers it and
  `modules.tsx` calls it, so nobody edits a GENERATED file to label a page. An
  own page without a label is NAV-E11 under `--strict` and shows
  `app.<id> (no label in src/app.labels.json)` otherwise
  (`resolved.labels.missing`).
- **`make nav-regenerate`** in the project's Makefile; the AGENTS template
  names it (declare, bind, label, regenerate).
- **Audiences.** Under the storefront chrome the admin section belongs to a
  `staff` audience (`resolved.audiences.staff`, `RESOLVED_NAV_STAFF`, chosen by
  the session's `is_staff`); a member no longer sees it. AppShell keeps its
  listed-and-switched-off admin section. A storefront archetype hides member
  destinations from a guest by default (the foreman's addendum to ruling 7);
  `navigation.guest.wall` / `guest.hide` are per-destination exceptions.
  `destinations.hidden` on a parent hides its subtree (hiding `admin.root`
  alone was NAV-E06 for every admin child under `--strict`).
- **The header search slot** takes an own component, `slots.search:
  "app.<id>"` bound in `app.pages.ts` (NAV-E09 under `--strict` when unbound),
  or the search pair's `search.box` embed once its mirror carries one; with a
  search control mounted `/s` is reached from it and leaves `pending`.
  `stapel-shell-lint` NAV003 accepts a slot component without an app-nav entry.
- **Every destination reachable at every size class** (new NAV-E10, the
  planner's invariant). `@stapel/shell-react` 0.20.1's dock has no "More": a
  default or preset `island` past five destinations becomes the drawer (the
  dock still floats under it) with a note naming the stranded destinations;
  an explicit `primary.compact=island` is refused instead.
- **A real home page.** `LandingPage`, `StorefrontHome`, the app-shape `Home`
  and the account/admin indexes are built from the resolved navigation: the
  product title, the composition's one-line `pitch` (`--pitch`, composition
  key `pitch`), the sign-in entry for a guest and a link to each top
  destination; nothing to link is an empty state. "This is a scaffolded
  landing page", "Compose it here" and the other instructions to a developer
  are gone from every generated page. `NavPlaceholder` carries
  `data-stapel-placeholder`.
- **Provenance.** The root `stapel.composition.json` carries `provenance`
  (`stapel.provenance/1`): tool, version, `recipe` (from the composition's
  `recipe` key), and the sha256 of every file under `frontend/` and `mobile/`,
  with the subset `stapel-nav-regenerate` owns (`regenerated`, restamped by a
  regenerate, `regeneratedBy`). Verifiable with sha256 alone; README documents
  the fields.
- `stapel-nav-plan --bound id,id | --assume-bound` plans, under `--strict`,
  own pages a change is about to add; `--app-labels` reads their labels.
- **KMP: analytics and push.** `--mobile-analytics [firebase,appmetrica]`,
  `--mobile-consent opt-in|opt-out` (default opt-in), `--mobile-push
  [firebase]`, `--mobile-push-ask on-demand|after-sign-in`,
  `--mobile-firebase-config android=PATH,ios=PATH` (the file's app id must
  equal `--mobile-id`). The emitter writes the stapel-analytics hub with the
  consent default and the bricks' event registries, the push controller with
  the notifications device registry, the vendored Swift bridges into the iOS
  shell, Info.plist consent/auto-init/proxy keys, the `aps-environment`
  entitlement, `POST_NOTIFICATIONS`, Swift package references and catalog
  aliases. Without a vendor config each provider is a no-op that logs a named
  marker; a release build refuses without it. Refused before anything is
  written: push without `notifications`, AppMetrica push (no backend
  addressing yet), push without a completable sign-in, a config of another
  app. The provider facts stapel-kmp's registry does not carry
  (`composition/kmp/providers.py`) are read from the vendored files. Echoed in
  `mobile/stapel.composition.json` (`analytics`, `push`, `providers`).
- **KMP: avatar upload wires `cdnModule()`** next to `ProfilesBrick()`.
- **KMP: re-vendored stapel-kmp f14da51** (Swift provider bridges, the
  reference Info.plist and androidApp build); `ios_parity` green. A new
  `kmp-proof` workflow builds the generated app (auth, profiles, avatar
  upload, notifications, analytics, push, no vendor config) through every
  mobile gate on macOS.
- An own child path given absolute under `account.root` (`/account/orders`)
  resolved to `/account//account/orders`; it is its address now.
- **ui-wiring protocol 3: routes are judged by the app's navigation plan.**
  `scripts/ui-wiring.mjs` reads `stapel.composition.json` (`resolved.react`,
  or the frontend copy's `navigation.resolved`), `stapel.app-nav.json` and
  `src/app.pages.ts`, and walks the generated route tree: the home index route
  inside the shell's pathless layout, pathless gates, relative children, a
  `section` root (`/account/orders` is the dashboard's `/app/account/orders`),
  `/parts/<id>` = `/parts/:id`, own pages mounted by id, bindings through a
  barrel. Protocol 2 was red on `/` of every generated app and green on an own
  page nobody bound. Reds name the fix: bind the page in `app.pages.ts`; add an
  own page to `stapel.app-nav.json` and bind it; regenerate. The page's first
  testid must be rendered by the mounted page or a module it imports. A project
  without a plan keeps the literal route check. The result carries `routes`
  (`plan` | `literal`) and, per criterion, `stale` (declared, bound own pages
  the routes were not regenerated from); `--project` names the root when the
  script runs from outside it. `parse_result` reads protocols 1–3 into one
  shape; a pristine protocol-2 script is upgraded.
- **Pins** to what PyPI serves: core 0.99.5, auth 0.54.1, cdn 0.31.3, gdpr
  0.9.4, agent 0.40.1, mailtrap 0.2.1. The unreleased `orders` pair is compared
  with the stapel-react commit its mirror came from (`source_commit`,
  6f7cd6c8), the moving head is a notice; an unreleased pair the checkout
  carries without a pinned commit fails the nav gate.

## [0.86.1] — 2026-11-20

- **`AuthStateReplay` drops every credential the document names.** Besides
  `Authorization`, `Cookie` and `X-API-KEY`, a replay now strips each header
  an `apiKey` security scheme of the first document carries (a single-purpose
  token, a service key under another name). The anonymous replay of an
  operation that accepts such a token used to keep it and be served, and the
  gate reported "served without a session" against a correct schema.

## [0.86.0] — 2026-11-20

- **Release gates no longer burn tags.** The registry-pin gate blocks on
  `main` before the tag (CI on every push and daily, `make release-check`):
  PIN001 not on PyPI, PIN002 a newer minor outside the ceiling, new PIN003 a
  pin that is not a final release inside its rendered range. The publish
  workflow runs `check_pypi_pins.py --publish`: PIN001/PIN003 still refuse,
  a newer upstream that appeared after the tag is a warning, a step summary
  and a follow-up issue. The nav-manifest mirror gate compares a released
  pair's mirror with the pair's version tag in stapel-react and the vendored
  stapel-kmp copy with the commit in `pin.json`; a sibling head that moved
  past the pin is a notice. CI fetches both siblings with history.
- **`make release-check`**: `release-check.sh`, `scripts/check_release_version.py`
  (clean tree, HEAD = `origin/main`, `v<version>` unused locally and on
  origin, a CHANGELOG section), the strict pin gate and `make check`, one exit
  status. CONTRIBUTING documents the release in five steps.
- **`stapel_tools.contract_gates`**: request examples are validated as
  requests (readOnly forbidden) and response examples as responses (writeOnly
  forbidden); `response_errors`, `operation_template`, `AuthStateReplay`
  (replays every wire-recipe request with no session, as a guest and as a
  stranger, and validates the real answers against the schema), `WireFinding`;
  undiscriminated `$ref` unions read as alternations. Bricks import these and
  drop their local `tests/_contract_gates_next.py`.
- **KMP profiles pair**: `profiles` on `--mobile kmp` without the auth brick
  (or with `--auth-model none`) is refused — `ProfilesBrick` owns no session;
  `ProfilesBrick()` is emitted with no picker and the composition echoes
  `avatarUpload`. `--mobile-avatar-upload` adds `cdn` (the uploader's
  backend). Re-vendored stapel-kmp 7756fb8; new golden case
  `mobile-minimal-profiles`; the opt-in generated-app proof runs auth +
  profiles + avatar upload.
- **Reference-data seeds**: the profiles row seeds the language catalogue
  (`sync_languages`) in a monolith's `bootstrap.sh`, and a minimal project
  runs the registry's seeds after `migrate` (README, `make run`, next steps).
- **`stapel-nav-plan --svg DIR`** writes wireframes per platform, audience and
  size class from the resolved plan; **`stapel-shell-lint`** (NAV001-NAV005)
  checks a scaffolded project's shell, pages, app-nav bindings, generated
  hashes and resolved navigation.
- Registry pins: stapel-core 0.99.4, notifications 0.31.1, profiles 0.23.3,
  categories 0.25.3, listings 0.30.3, search 0.18.4, cdn 0.31.2, billing
  0.25.1, workspaces 0.38.1, gdpr 0.9.3, vocabularies 0.4.5, calendar 0.8.1,
  chat 0.12.1, currencies 0.1.10, docs 0.10.2, forms 0.6.5, geo 0.4.2,
  recordings 0.44.1, reviews 0.8.1, tasks 0.4.1, translate 0.9.1, video
  0.14.1, moderation 0.9.1, orders 0.2.2 (auth 0.54.0, agent 0.40.0, mailtrap
  0.2.0 already current).
- **Library pre-push v3: a release tag's contract check runs on the project's
  interpreter.** v2 ran `make contract-check` with the Makefile's default
  `python3`, so a tag pushed from a shell without the brick's venv first on
  PATH was refused for an import error, not for drift. The stage now passes
  `PYTHON=` the first of `$STAPEL_PYTHON`, the active venv, `./.venv`,
  `./venv`, `python3` that imports the package named in `pyproject.toml`, and
  refuses with the fix spelled out when none does. `stapel-hooks doctor`
  reports v2 hooks as outdated.

## [0.85.3] — 2026-11-20

- The wheel ships `composition/kmp/vendored/sample-ios/` (the stapel-kmp
  reference app's iOS shell that `ios_parity` compares the templates with).
  0.85.0–0.85.2 pinned those four files in `vendored/pin.json` without
  packaging them, so `python -m stapel_tools.composition.kmp.vendor --check`
  and `ios_parity` failed in an installed wheel (scaffolding was unaffected: the
  emitter reads only the registry, shell templates and nav manifests). A test
  now fails when a vendored file falls outside the package data.

## [0.85.2] — 2026-11-20

- Registry pin: stapel-auth 0.54.0 (tokens carry their session as `sid`;
  `user.session_expired`; migration 0030).

## [0.85.1] — 2026-11-20

- Registry pins: stapel-notifications 0.31.0, stapel-agent 0.40.0,
  stapel-mailtrap 0.2.0 (published while 0.85.0's publish ran; its PIN002
  gate refused the tag, and a pushed tag is never moved).

## [0.85.0] — 2026-11-20

- **Navigation model** (navigation-templates spec, slice W0). One
  platform-neutral `navigation` block — preset, a header kind, a destination
  carrier per size class (`compact` / `medium` / `expanded` on the tokens'
  768 / 1200 rungs; carriers `bottom-tabs`, `island`, `drawer`, `rail`,
  `side-panel`, `top-tabs`, `stack`), destinations (pin, hide, order, groups),
  semantic slots and the guest's view of member destinations — resolved once
  per platform into `navigation.resolved` (`composition/navigation.py`, schema
  `data/navigation.schema.json`, presets `data/nav-presets.json`). Refusals
  before anything is written: NAV-E01 carrier outside its size class, E02 too
  many pinned, E03 `stack` with several destinations, E04 no account entry in
  a product with accounts, E05 header-less without rail/panel, E06 unknown or
  misplaced id, E07 two embeds for an exclusive slot, E08 queued on this
  platform, E09 an own page with no binding under `--strict`.
- **The shell always mounts, over every route.** One layout route
  (`stapel-shell`) carries the chrome over `/`, sign-in, every public screen
  and the member area. React draws the shipped `@stapel/shell-react` 0.20.1:
  presets `shop` (and `site`) through `PublicShell`, `dashboard` through
  `AppShell`; the others are NAV-E08 until `NavShell` ships. The chrome reads
  the session's three-state status: a guest (also one minted by an anonymous
  action) sees the sign-in entry whenever the product has accounts, a member
  the account menu; the brand falls back to the product title. The member
  gate (`ProtectedRoute`) reads the same three-state status. A monolith's
  storefront mounts its admin section at `/staff` (`/admin` is the backend's
  reserved prefix there).
- **Default by archetype, and the goldens that move with it:** storefront
  composites (`shop`, `classified`, `booking`, or two of categories/listings/
  search/orders) now default to `shop` — `--nav-preset dashboard` restores the
  old chrome. Every monolith golden moved (one layout, the chrome file, the
  gates); the four mobile goldens' `mobile/stapel.composition.json` echo the
  block (the KMP emission is unchanged).
- **Flags:** `--nav-preset`, `--nav CLASS=CARRIER`, `--nav-header`,
  `--nav-pin`, `--nav-hide`, `--nav-order`, `--nav-slot`, `--nav-guest`,
  `--mobile-nav-preset`, `--mobile-nav`, `--composition FILE` (the whole
  composition from JSON, flags on top) and `--strict`; `--shell` ids are
  aliases of presets (`topbar-only` is now rendered by the monolith).
  `stapel-frontend-repo-init --surface public` takes the `--nav*` flags too.
- **Project-root `stapel.composition.json`** (input and echo, every
  platform's `resolved`), **`stapel-nav-plan`** (dry run: prints `resolved`)
  and **`stapel-nav-regenerate`** (folds the project's own pages back in).
- **Own pages:** `stapel.app-nav.json` (project root) + `src/app.pages.ts`
  (written once, the project's): each entry is mounted inside the shell and
  placed in the navigation; an unbound one renders a named placeholder and is
  listed under `resolved.pending`.
- **Generated gates:** `nav.test.ts` (G2, both directions: every menu
  destination is a route, every route is reached from the shell or is a
  declared deep page — `resolved.reach`), `shell.test.tsx` (G1: every route
  under the layout; an anonymous `/` renders the shell and the sign-in entry),
  `shell-lint.test.ts` (no second router, no full-viewport page frame) and
  `generated.test.ts` (G4: generated nav files equal their recorded SHA-256).
  The generated `vite.config.ts` inlines `@stapel/*` and `react-router` under
  vitest so the app and the shell share one router instance.
- **`orders` → `@stapel/orders-react`**: brick, binding and mounts written and
  gated (the mirror equals orders-react 0.2.0's manifest); not on npm yet, so
  the binding is `released=False`, a selection names it pending, and the
  `shop` composite lists it under `pending`. `scripts/check_unreleased_pairs.py`
  (CI) fails the day npm serves it while the binding still says unreleased.
- KMP emitter: iOS 15.0 floor and parity with the stapel-kmp reference app
  (`ios_parity` gate). Vendored stapel-kmp data re-pinned to 5a9b3e7 (the
  profiles brick's nav manifest); the mobile goldens move with it.
- Registry pin: stapel-core 0.99.3 (examples on the paginator envelopes; the
  contract profile-1 golden is regenerated, its diff is only those examples).
- The test extra carries `celery>=5.3`, which a generated project that
  schedules beat jobs already requires: stapel-search 0.18.3's beat helper
  refuses without it, and the live-composite boot test imports that settings
  module in the test interpreter.

## [0.84.0] — 2026-11-20

- **`stapel_tools.contract_gates`**, the two contract gates a brick's test
  suite calls on itself: `invalid_examples(schema)` validates every example in
  an emitted OpenAPI document against the schema it illustrates (OpenAPI 3.0
  `nullable` read as a null branch; returns the findings and the count checked
  so a caller can assert the walk saw its subject), and
  `dead_action_declarations()` lists every `@action(permission_classes=…)`
  (authenticators, throttles) whose classes the mounted view never runs — a
  viewset mounted with `as_view({...})` ignores them. `viewset_routes()` is the
  roster both walk.
- Registry pin: stapel-core 0.99.0 (declared error params, `param_types` in
  `errors.json`; a key reworded by a package that does not own it fails the
  emission). `emit_errors` passes `param_types` through unchanged.
- Vendored stapel-kmp data re-pinned to 240953f (auth's `nav-manifest.json`
  no longer carries a version; the nav-sync gate refused the stale copy).

## [0.83.0] — 2026-11-20

- **`--mobile kmp`: the KMP emitter.** One scaffold invocation also writes
  `mobile/`, a Kotlin Multiplatform app (Android, iOS, desktop JVM) built from
  stapel-kmp by Maven coordinates, laid out like stapel-kmp's reference app:
  one `stapelApp { }` with the installed bricks, the web's
  `stapel.theme.json` byte for byte, `stapel.environments.json` (dev base URL
  per platform: `10.0.2.2` on the Android emulator, `127.0.0.1` on the iOS
  simulator and desktop; prod from `--url`), `stapel.composition.json`
  (installed / custom / pending / headless modules, sign-in methods, routes,
  slots), the Gradle wrapper (shipped as package data, its jar's sha256
  verified against Gradle's published checksum when vendored; nothing is
  downloaded at scaffold time), an Xcode project from the wizard template, and
  the project's own backend module wired to the codegen plugin
  (`make contracts` → `contracts/<module>/` → generated client bound in Koin).
  Minimal and monolith projects; a monolith's nginx serves the deep-link
  association files (`/.well-known/apple-app-site-association`,
  `assetlinks.json`) with placeholders for the owner's signing identities.
- `--mobile-offline` adds `stapel-cache-room` and its one `offline(...)` line
  (desktop gets a per-user data directory: it has no platform default).
  `--mobile-id`, `--mobile-name`, `--mobile-shell`, and `--mobile-maven-repo
  local|DIR` (required while the stapel-kmp train is not on Maven Central).
- **Refusals (ruling R14).** Sign-in kinds the mobile client cannot complete
  (oauth, magic, sso, passkey, qr) are left out of the app and named in the
  composition file and the CLI output; a selection with none it can complete
  refuses `--mobile kmp` before anything is written.
- **Proof gates in the generated app**: `mobile/scripts/mobile-check.sh`
  (`make check`, root `make mobile-check`): codegen + token drift, the nav gate
  on JVM and the iOS simulator, `assembleDebug`, a desktop launch smoke, an
  Xcode build + simulator launch and deep-link smoke, and with
  `WALK_BASE_URL` the sign-in walk against the running backend on desktop and
  iOS. PASS / FAIL / NOT RUN per gate; `STRICT=1` fails on NOT RUN. Opt-in
  test: `STAPEL_KMP_PROOF=1 STAPEL_KMP_MAVEN_REPO=… pytest -m slow
  tests/test_kmp_emitter.py`.
- **Vendored stapel-kmp data**, digest-pinned (`composition/kmp/vendored/`,
  `pin.json`): `kmp-registry.json`, stapel-shell's `shell-templates.json`
  (`SHELL_TEMPLATES_BY_PLATFORM["kmp"]` is filled from it), present bricks'
  `nav-manifest.json`, the Gradle wrapper. `make kmp-vendor` (in `make
  check` and CI) verifies the digests; re-vendor with
  `python -m stapel_tools.composition.kmp.vendor --from <stapel-kmp>`.
- **Nav gate KMP row ARMED**: every KMP binding id is declared by its neutral
  brick; a present descriptor's vendored nav manifest equals the neutral
  entries on the shared fields; with a stapel-kmp checkout (CI fetches one) its
  real manifests equal the vendored copies (auth compared at the vendored
  stapel-kmp commit). A brick whose descriptor is not present is printed on
  every run and scaffolded as `pending`, never with a stand-in descriptor.
- `composition-registry.json` gains a `kmp` row per brick with a KMP library.
- Golden gate: ten `mobile-*` cases (minimal+auth, shop, classified, booking,
  social; offline on and off) hash `mobile/` and the nginx config; every
  React golden is unchanged.

## [0.82.2] — 2026-11-19

- **`--image-base fleet` defaults to stapel-images `20261119-d6b695c0`**
  (`FLEET_IMAGE_TAG`): its stapel-runtime carries the closure of 0.82.1
  (stapel-core 0.98.1, stapel-auth 0.53.0), multi-arch amd64 + arm64. The
  catalog is 0.82.1's unchanged, so a scaffold's requirements install nothing
  on top of that runtime.

## [0.82.1] — 2026-11-19

- **Pin: stapel-auth 0.53.0.** Generated requirements read
  `stapel-auth[…]>=0.53.0,<0.54`. Celery is an optional extra of stapel-auth
  since 0.53.0; a project whose requirements declare `celery` (every project
  type does) installs `stapel-auth[celery]` (registry key `celery_extra`), so
  its tasks run on the project's worker instead of in the request (W014).
- **`--auth-kinds` closes the kinds it leaves out on both axes.** A channel
  stays open while its login OR registration axis is on; the scaffold set only
  the login axes, so a `--auth-kinds phone` project still let a stranger
  register by email. Unlisted kinds with a registration axis (email,
  password, oauth, sso) now render `AUTH_<KIND>_REGISTRATION: False`;
  stapel-auth's W015 is silent on a fresh scaffold, and stapel-core 0.98.1
  reports each shut door the public posture opens as `presets.W001`
  (visible, not an error). `tests/test_auth_kinds_doors.py` scaffolds
  `--auth-kinds phone`, reads capabilities, asserts the checks (no ERROR, no
  W015, W001 for email/oauth/sso) and knocks on the excluded doors (403),
  with an inversion.
- **Pin: stapel-core 0.98.1.** Generated requirements read
  `stapel-core>=0.98.1,<0.99`; the test extra's floor is 0.98.1.
- `tests/test_minimal_sign_in.py`: stapel-auth 0.53 no longer fails a sign-in
  whose enqueue fails, so the inversion observes the failed enqueue (the
  logged warning) instead of a 500.

## [0.82.0] — 2026-11-19

Also carries everything listed under 0.81.3: that tag was cut, but its publish
gate (PIN002) refused the `<0.98` core ceiling once stapel-core 0.98.0 reached
PyPI, so 0.81.3 was never published.

- **A generated minimal project signs someone in.** Its `requirements.txt`
  declares `celery>=5.3` (as the service tier always did): stapel-auth's
  `tasks.py` imports celery at module level and session issuance calls
  `.delay()`, so the OTP verify answered 500 with `ModuleNotFoundError`.
  `config/celery.py` (every project type) calls `app.set_default()`:
  constructing the app makes it current only in the importing thread, and
  Celery's Django fixup makes it the default only when nothing touched
  `celery.current_app` earlier — otherwise a request on another thread
  (gunicorn `--threads`, runserver) used the unconfigured default app
  (amqp://localhost) and 500ed. `tests/test_minimal_sign_in.py` signs in from
  a worker thread on a scaffolded project, with inversions for both.
- **Pin: stapel-core 0.98.0** (the client-IP seam in `stapel_core.security`;
  additive). Generated requirements read `stapel-core>=0.98.0,<0.99`.

Platform-neutral scaffold composition (D11, refactor steps R0–R5). The
generated React frontends are byte-identical to 0.81.3 for every case of the
golden matrix; the change is where the facts live and what can read them.

- **Golden gate** (`scripts/golden_scaffold.py`, `make golden` /
  `make golden-update`, `tests/test_golden_scaffold.py`): 39 compositions
  (no modules, auth, `--no-auth`, `--landing`, the four composites, every
  released pair, `--auth-model` ×4, `--slot` overrides incl. `none`, every
  theme preset, `minimal`/`microservices`, `--broker nats`, `--posture live`,
  `--image-base fleet`, `stapel-frontend-repo-init` per preset) hashed file
  by file, secrets and the tools-version stamp fed deterministically. The
  manifests were taken from 0.81.3 before anything moved. Backend files are
  out of scope on purpose: they read the selected modules' installed
  `capabilities.json`, so they move with the environment.
- **`stapel_tools.composition`**: frozen `Composition` (the single input of
  every emitter), `BrickUi` / `NavEntrySpec` / `EmbedSpec` / `ContainerRoot`
  / `CompositePage`, `PlatformRequest`, `EmitPlan`, `Gate`;
  `build_composition()` (the only place CLI values are interpreted),
  `Emitter` protocol with a pure `plan()`, `write_plan()` (the only writer).
  `ReactEmitter` is the old `_write_frontend_scaffold` body with every write
  collected into the plan; `_write_frontend_scaffold` is a wrapper that keeps
  its keyword signature.
- **Registry split.** Neutral nav entries, embeds, page slots, badge signals,
  container roots and container pages in `composition/bricks.py`, with
  neutral icon keys (`composition/icons.py`, 20 keys). React delivery facts
  in `composition/react/bindings.py` (`ReactBinding`: package, version,
  providers, the component behind each nav id / embed id), the antd glyph per
  icon key (`REACT_ICONS`), mounts, composite-page props and badge hooks in
  `composition/react/`. `FRONTEND_REACT_LIBS`, `NAV_ENTRY_MOUNTS`,
  `COMPOSITE_PAGES`, `MONOLITH_CONTAINER_ROOTS`, `NAV_BADGE_SOURCES` and
  `NAV_ICON_REGISTRY` are computed views, held equal (key order and container
  types included) to a frozen snapshot of the pre-split tables
  (`tests/test_registry_split.py`).
- **Planners moved and neutral.** `build_nav_route_plan` and its helpers to
  `composition/nav.py`, the slot planner to `composition/slots.py` (both
  re-exported from their old modules). Planned entries and embeds carry
  `_brick` instead of an npm `_package`; React renderers resolve the package
  from the binding (`_frontend_templates.react_package`). Code that read
  `entry["_package"]` from a planner's output reads `_brick` now.
  `SHELL_TEMPLATES_BY_PLATFORM` names each platform's template table (KMP
  empty).
- **Export for other platforms**: `stapel_tools/data/composition-registry.json`
  and `stapel_tools/data/route-plans/*.json` (`python -m
  stapel_tools.composition.export`, drift-checked by `--check` in
  `make check` and the suite), shipped in the wheel.
- **`check_nav_manifest_sync.py` is platform-parametric**: a neutral row
  (every icon key has a React glyph, every bound id is declared by its brick,
  needs no sibling), the React row unchanged, and a KMP row that skips without
  a stapel-kmp checkout and says NOT ARMED while no KMP binding exists.

## [0.81.3] — 2026-11-19

- **`stapel-exposure-lint` recognises Gradle builds and says when it
  recognises nothing.** A project is public when `.stapel-visibility` says
  `public`, or its `pyproject.toml` / `package.json` (or a `packages/*`
  member) is a `stapel-*` / `@stapel/*` one, or — new — its
  `settings.gradle(.kts)` has `rootProject.name = "stapel-…"`. Before this a
  public Gradle repository read "not applicable" and its pre-push stage
  checked nothing. A directory none of these describe is now **NOT
  RECOGNISED** (a loud note, distinct from "not applicable" for a private
  project); `--strict` turns it into `EXP003`. `.stapel-visibility`
  (`public` | `private`) declares a repository no manifest describes.
- **The empty private-names state is a banner, and `--strict` refuses it.**
  The banner names the list path and why it yielded nothing (missing,
  unreadable, empty, only `!exceptions`). `--strict` implies
  `--require-names` (`EXP000` outside CI too). A list holding only
  `!exceptions` now counts as zero names.
- **Generated pre-push hook v2 passes `--strict`** (`_library_templates.PRE_PUSH`,
  this repo's `.githooks/pre-push`): a machine without the owner's list, or a
  tree the lint cannot classify, refuses the push instead of passing it.
  `stapel-hooks doctor` reports v1 hooks as outdated.
- **Container healthcheck works under production settings.** The generated
  service's compose probe asked `http://localhost:8000/<svc>/api/health/`;
  with a production `ALLOWED_HOSTS` that is a 400, and with the host right
  `SECURE_SSL_REDIRECT` sends it to `https://`. The probe now asks
  `127.0.0.1` with `Host: <service dir>` (the alias `settings/base.py` adds to
  `ALLOWED_HOSTS` under every tier), and `settings/prod.py` sets
  `SECURE_REDIRECT_EXEMPT` for `^<svc>/api/health/` only.

## [0.81.2] — 2026-11-19

- **Pin: stapel-auth 0.52.0** (contract profile 2 as `docs/schema.v2.json`,
  nine success bodies declared). Generated requirements read
  `stapel-auth>=0.52.0,<0.53`; PIN002 refuses the `<0.52` ceiling once 0.52.0
  is on PyPI.

## [0.81.1] — 2026-11-19

- **Pin: stapel-core 0.97.0.** Generated requirements read
  `stapel-core>=0.97.0,<0.98`. 0.81.0 was tagged but never published: its
  publish gate (`check_pypi_pins.py --strict`, PIN002) refused the
  `<0.97` ceiling once stapel-core 0.97.0 reached PyPI. Contents otherwise
  as 0.81.0.

## [0.81.0] — 2026-11-19

- **Contract profile 2** — `emit_schema(out, contract_profile=2)` (and
  `python -m stapel_tools.codegen --contract-profile 2`, which writes
  `schema.v2.json` beside `schema.json`). A client-generatable description of
  the same surface, opt-in per module; `contract_profile=1` (the default) is
  the historical document byte for byte — `tests/test_contract_profile.py`
  holds a golden emitted by 0.80.3 on stapel-core 0.96.0. Profile 2 runs
  drf-spectacular under stapel-core 0.97.0's profile hooks (bearer scheme,
  public operations from the running permission gate, `x-stapel-errors` per
  response, `x-stapel-captcha`) and then a post-pass:
  `x-stapel-flows` / `x-stapel-verification` (core's hook, which the default
  emission never ran), discriminator mappings keyed by the values the
  property takes on the wire (`wire_discriminators`; a variant with no enum
  or a value claimed twice refuses the emission), `x-stapel-pagination`
  named from the envelope (`anchor` / `page` / `revision_page` / `offset`,
  on the operation and the envelope component), a refusal of 2xx responses
  without a body schema, and `info["x-stapel-contract"] = 2`.
  Needs stapel-core>=0.97.0 only when profile 2 is asked for.

## [0.80.3] — 2026-11-14

- **`--image-base fleet` defaults to stapel-images `20261113-ac3ea3a1`**
  (was `20261105-325a4c29`). The tag is a multi-arch index (linux/amd64 +
  linux/arm64), so a generated project's images build natively on the host
  that builds them: an x86_64 stand gets amd64, an Apple-silicon
  workstation gets arm64, with no `--platform` anywhere. Its stapel-runtime
  carries this catalog's closure (stapel-core 0.96.0, auth 0.51.0, cdn
  0.31.0, listings 0.30.0, shop 0.2.39, …): the registry is 0.80.2's,
  unchanged, so a composite's `pip install` on the runtime installs
  nothing (on the previous tag it installed 5-8 stapel libraries). A test now holds that
  generated Dockerfiles and compose files force no platform.

## [0.80.2] — 2026-11-13

- **Pins: stapel-orders 0.2.1, stapel-gdpr 0.9.1.** Registry floors moved to
  the releases that fix a defect a fresh project hits: orders 0.2.1 answers a
  visitor with no session with the empty cart (200) where 0.2.0 answered the
  cold cart read with 401; gdpr 0.9.1 lets a timed-out account erasure finish
  (a late receipt finalizes it, `gdpr_redrive_timeouts`) where 0.9.0 left the
  account `deleting`. Generated requirements now read
  `stapel-orders>=0.2.1,<0.3` and `stapel-gdpr>=0.9.1,<0.10`. A test holds
  both floors (`FIX_FLOORS`).

## [0.80.1] — 2026-11-13

- **A project's own categories boot alone.** The generated `bootstrap.sh`
  ran the starter catalog (`load_catalog --seed-if-empty`, the demo tree:
  electronics, phones, …) before the project's own seeds, so a shop that
  seeds its own categories booted with the demo tree next to them. The
  starter catalog now runs after `optional "seeds"`: `--seed-if-empty` finds
  the project's categories and loads nothing; a project that seeds none still
  gets the starter tree. Reference data (currencies) still runs before the
  project's seeds. In the registry, categories' bootstrap command moved from
  `seed` to the new `starter_seed` key (`_wiring.starter_seed_commands`,
  `render_bootstrap_starter`). Existing projects: move the
  `seed-load-catalog` line below `optional "seeds"` in each `bootstrap.sh`.

## [0.80.0] — 2026-11-13

- **Chat thread route and "message" buttons, ready for the next chat-react.**
  Mount recipes for `chat.thread` (`chat/:id` → `ConversationThreadPage`
  with its `id` route param) and `page.actions` on `profiles.public`; when the
  chat mirror carries an embed scoped to `listings.detail` and listings is
  selected, `modules.tsx` answers chat's `slots.subjectOwner` from
  listings-react's `useListing` (`owner`). Inert with today's mirror
  (chat-react 0.23.1 declares neither); regenerate the chat-react `nav` and
  `embeds` mirror (and profiles-react's, whose `PublicProfilePage` gains
  `slots`) from the released pairs' `nav-manifest.json`, in one train.
  `profiles.public` renders its `page.actions` slot only from a
  profiles-react mirror at 0.28.0 or later (`page_slots_since`); with 0.27.x
  a scoped embed (chat's message button, feed's "Posts" button) is dropped
  with a note instead of handing `slots` to a page without the prop, which
  failed `tsc` in a social + feed project.

- **A minimal project with cdn migrates on a fresh venv.** `--type minimal`
  with stapel-cdn selected (shop pulls it) listed no pyvips, so the first
  `migrate` failed on `stapel_cdn.images.E001`. The minimal requirements now
  carry `pyvips[binary]>=3.1,<4` (libvips bundled: this preset has no
  Dockerfile to install the system library); the service tier keeps its
  vips-builder stage.

- **Unknown addresses get a page.** The generated router ends with
  `{ path: "*", element: <NotFoundPage /> }` (new `src/NotFoundPage.tsx`,
  container copy `storefront.notfound.*`): an unknown URL showed
  react-router's developer error screen ("Hey developer") to visitors. The
  routes sit under one pathless root whose `errorElement` is the generated
  `RouteErrorPage` (a 404 response reads as not-found, anything else as
  `storefront.routeerror.*`); the unmatched path or error message is shown in
  dev builds only.

- **The moderation queue is reachable after first login.** A selection with
  stapel-moderation defines the module's documented staff roles
  (`moderator`: moderation MID, `moderation_lead`: moderation HIGH) in
  `STAPEL_ACCESS["ROLES"]`, and the service's `bootstrap.sh` runs the
  generated `ensure_moderation_lead` right after the superuser step: the
  bootstrap admin (`DJANGO_SUPERUSER_*`, present in `.env.local` only) gets
  the email the SPA signs in with (createsuperuser sets none on this user
  model) and the `moderation_lead` role. Prototype posture stage only;
  without those variables it does nothing. The roles come with
  `stapel_core.access.backend.MandateBackend` first in
  `AUTHENTICATION_BACKENDS` (without it the clearances had no effect,
  `stapel_core.access.W001`) and Django's `ModelBackend` swapped for core's
  `AuditedModelBackend` (W002).

- **Listings without geo can publish.** A selection with stapel-listings and
  no stapel-geo (shop, booking) writes
  `STAPEL_LISTINGS["REQUIRE_LOCATION_ON_PUBLISH"] = False` under any explicit
  value: nothing could ask for coordinates, so every publish answered 400
  `listing_location_required`. A selection with geo keeps the library default.

- **Registry pins checked against PyPI; listings 0.29.0, profiles 0.23.0,
  agent 0.39.0.**
  0.79.1 rendered `stapel-listings>=0.28.0,<0.29` with 0.29.0 on PyPI: no
  neighbour's ceiling held it back (shop, classified and booking all ask
  `stapel-listings<1.0`), the registry row was simply not moved and nothing
  compared it with the index. New `scripts/check_pypi_pins.py`
  (`make pins-check`, a publish-workflow step, `--strict`): PIN001 a pin not
  on PyPI, PIN002 a newer release outside the rendered ceiling. Pins moved:
  listings 0.29.0, profiles 0.23.0 (both additive), agent 0.39.0 (a
  classified + agent project's gates give the same results on 0.38.1 and
  0.39.0). The generated requirements comment no longer claims "matches
  last-published".

- **Pins moved to the 2026-11-13 releases.** stapel-core 0.96.0 (blank env
  values mean the default, unknown boolean words fail `check` with
  `stapel_core.conf.E004`, consumer schemas no longer overwrite an owner's
  fact schema), stapel-orders 0.2.0 (checkout seams; the `mock` payment emits
  `orders.payment.completed`, so mock checkout next to stapel-billing works
  on core 0.96), stapel-auth 0.51.0, stapel-billing 0.25.0, stapel-cdn
  0.31.0 (private media is served by signed links only), stapel-chat 0.12.0,
  stapel-listings 0.30.0, stapel-moderation 0.9.0, stapel-translate 0.9.0,
  stapel-video 0.14.0, stapel-workspaces 0.38.0, and the patches
  notifications 0.30.1, docs 0.10.1, forms 0.6.4, vault 0.1.7.
  stapel-recordings moves to 0.44.0: a recordings project's `check` reports
  the same ids on 0.42.0 and 0.44.0 (`stapel_recordings.E006`, no ffmpeg in
  the generated image), so holding the older pin bought nothing and kept
  `check_pypi_pins --strict` (a publish step) red.

- **The wizard fails loudly with no terminal.** A call missing any of
  `<name> --type --title --url --company-name --company-email --modules` with
  stdin not a TTY exits 2 and names the missing flags, instead of reading EOF
  and exiting 0 with "Aborted." and no project. An interrupted interactive
  wizard exits 130.

- **Orders payment follows the posture.** The orders registry row declares
  `prototype_dev: {"PAYMENT": "mock"}`, so the local settings (always the
  prototype stage) take the mock provider and a checkout is paid at once;
  base/prod keep the library default `none` (SPEC-STAPEL-ORDERS).

- **A fresh chat composite's boot-smoke is green.** `make boot-smoke` runs
  over base.py with no env, so the socket origin allowlist was empty and
  classified/social failed their own gate on `stapel_core.jwt.E001` +
  `stapel_chat.E014`. With stapel-realtime selected, `boot_smoke.py` now
  states the local stack's origins when the env gives none (gate-only, as it
  does `FRONTEND_URL`) and copies them into `STAPEL_REALTIME`; nothing is
  silenced.

- **Moderation screening gets a media origin.** A selection with
  stapel-moderation and stapel-cdn writes
  `STAPEL_MODERATION["MEDIA_BASE_URL"] = os.getenv("SITE_URL", "")` (under
  any explicit value): `cdn.describe` answers relative variant URLs, and with
  an empty origin every case with photos parked as `MediaUnavailable`.
  New `stapel-config-lint` **CFG012** (error, project): moderation and cdn
  installed and no origin stated, or stated as an empty literal.
- **Moderation without a model sends every case to a person.** A selection
  with stapel-moderation and no stapel-agent (classified) writes
  `STAPEL_MODERATION["SCREEN_ENABLED"] = False` under any explicit value:
  the automatic stage calls `llm.complete`, nothing provided it, and the case
  sat in `screening` (retries need a worker the local stack does not run).

- **Uploaded media renders in the local stack.** The local nginx proxied
  `/media/` to Django while the dev `config/urls.py` mounts no media route, so
  every photo and avatar answered 404. `docker-compose.local.yml` now mounts
  the `media-content` volume into the local nginx (`nocopy`, read-only) and
  `location /media/` aliases it, the shape prod has; the protected/private
  404 stays in front. New generated gate `scripts/smoke-media.sh` (and
  `make smoke-local`, which also runs the health smoke): stores a PNG through
  the backend's storage and GETs it back through nginx, red unless 200 with
  `image/png` and the same bytes.

- **stapel-feed and stapel-reservations in the registry, inert until
  released** (SPEC-NEXT-BRICKS §A.7, §B.5). `STAPEL_LIBS["feed"]`
  (`feed/api/`, requires profiles and cdn) and `["reservations"]`
  (`reservations/api/`, beat helper, prototype-stage `PAYMENT="mock"`), with
  `FRONTEND_REACT_LIBS` mirrors of both pairs' nav manifests and embeds.
  feed is a companion of social and reservations of booking (frontend pairs
  too); a released composite never pulls an unreleased companion, and
  `--allow-unreleased` selects it as if released. The pins they need
  (profiles 0.23.0 for `profiles.social_graph`, listings 0.29.0 for
  `listings.bookables`) are the ones moved under "Registry pins" above.
- **`--allow-unreleased` builds in the image.** An unreleased brick is a
  `git archive` sdist of the sibling checkout's HEAD in `<service>/vendor/`
  (the Dockerfile copies it before installing), an unreleased pair an
  `npm pack` tarball in `frontend/vendor/` (`file:` dependency); the
  commit is recorded. Siblings come from `$SIBLING_ROOT`, else the output
  directory; a missing checkout keeps the editable line and is printed. The
  nav and peer gates compare an unreleased pair's mirror when the checkout
  has it and never ask npm for it.
- **The feed page uploads pictures.** `feed.home` mounts a generated
  `FeedHomePage` that hands `@stapel/cdn-react`'s upload queue to
  `FeedPage`; `STAPEL_CDN["ASSET_TYPES"]` gains `"post"` when feed is
  selected, merged into an explicit list rather than replacing it.
- **A preset fragment for a module the project does not install is not
  merged** (social's `STAPEL_MODERATION` post/comment targets without
  moderation, booking's `STAPEL_RESERVATIONS` without reservations, shop's
  `STAPEL_ORDERS` without orders). `stapel-preset-gate` requires every
  fragment to name a registry module.
- **CI walks the feed and the booking.** `scripts/e2e_brick_flows.py feed`
  (follow, post, home feed, like, comment) and `reservations` (schedule,
  anonymous slots, booking refused without an account, book, history,
  double booking 409, cancel) run over a `--modules social` / `--modules
  booking` project in `e2e-generated-project`; while a brick is unreleased
  the step says so and passes.
- **The nav icon registry follows shell-react 0.20.1** (`HomeOutlined`,
  `SettingOutlined`, `FolderOutlined`, `ShoppingCartOutlined`).

- **Companion bricks wire themselves.** A registry row may declare
  `companion_of` (the modules its `preset.SETTINGS_DEFAULTS` plugs into).
  When a target is selected too, the generated settings merge the companion's
  fragment in the same `_stapel_merge_preset_defaults` call as the composite
  presets (`_wiring.preset_modules`: registry order, two levels deep, under
  any explicit value; an explicit `None` entry stays for the owning library's
  merge registry to drop). A selection without a companion renders exactly
  what it did before.
- **`stapel-config-lint` CFG011.** Error in a project: a companion installed
  next to its target with no registration (no merge or import of
  `<package>.preset`, not every Function of its fragment spelled out), or a
  registration (`quote`/`reserve`/`commit`/`release`/`resolve` in a
  `STAPEL_<MOD>` dict or a merged preset) naming a comm Function no installed
  app provides. Runs per settings unit; an unlocatable provider is a note.
- **`stapel-preset-gate` checks companions.** A companion's fragment writes
  exactly its targets' `STAPEL_<MOD>` namespaces and mounts at the registry
  prefix; an unreleased, uninstalled companion prints `skipped (unreleased)`.
- **Registry rows for promotions, delivery, inventory, cms, courses and
  referrals, inert until released.** `"released": False` rows are listed by
  `--modules` but refused unless `--allow-unreleased` (sibling checkout
  install); `stapel-assemble` reports them as gaps. promotions, delivery,
  inventory and courses are companions of orders.
- **SIB005 counts a sibling the suite runs.** `python -m stapel_x…` (one
  string, or adjacent `"-m", "stapel_x…"` list items) in a suite file or the
  root `Makefile`, or an installed console script of the sibling
  (`stapel-verify`), is use; a test extra reached only by subprocess is no
  longer reported unused.
- **A certificate is a secret name only as what the key names.** The
  CONFIG.MD heuristic counts `CERT`/`CERTIFICATE` as the last word
  (`TLS_CERT`) or before `FILE`/`PATH`/`PEM` (`CLIENT_CERT_PATH`);
  `CERTIFICATE_NUMBER_PREFIX` may be declared `source = settings` again.
- **The wire lint recognises a client by the call's shape.** A verb on a
  name bound to a DRF/Django client factory, on a fixture (in the module or a
  library conftest) that returns one, directly or through a nested factory
  (`client_for(user)`), or on a chain carrying a `client` segment
  (`env.client.get`) is a request; a test's client no longer has to be
  called `*client*` for the module to count as one that makes requests.
- **`prototype_dev` registry values** reach the local settings only when they
  declare the prototype posture stage: delivery's `DEFAULT_CARRIER="mock"`.

- **`stapel-config-lint` CFG013: a boolean parsed from the environment by
  hand** (warning). An environment read (`os.getenv`, `os.environ.get`,
  `os.environ[...]`, through `.strip()`/`.lower()`) compared only against
  boolean words, or wrapped in `bool(...)`. Each hand-rolled parser decides
  alone what a blank `KEY=` and an unrecognised word mean, and the common
  spellings get it wrong for a default-on gate (`== "true"` turns it off for
  a blank value and for `1`). The hint names
  `stapel_core.conf.env_bool(NAME, default)` (stapel-core 0.96.0); the rule
  becomes an error once the scaffold pins a stapel-core that has `env_bool`.
  A `# noqa: CFG013` anywhere on the lines the expression spans suppresses
  it.
- **A blank `SECURE_SSL_REDIRECT=` no longer turns the HTTPS redirect off.**
  The generated prod settings read `SECURE_SSL_REDIRECT` with `== "true"`, so
  a blank value, `1` or `yes` switched the redirect off. It is now off only
  for `0` / `false` / `no` / `off`. Projects generated earlier keep the old
  line; check `SECURE_SSL_REDIRECT` in their environment.

## [0.79.1] — 2026-11-05

Patch. Pin stapel-notifications 0.30.0, the latest release (every built-in
letter in eight languages; carries 0.29.0's dedup keys, same stapel-core
0.95.3 floor).

## [0.79.0] — 2026-11-05

Minor: a scaffolded shop lists a category from search; R013 and the
ui-wiring stamp stop trusting what they read.

- **`/c/:slug` lists search results as `ListingFeedCard` (T15).** When the
  selection holds both search and listings, `CategoryPage.renderListings`
  is filled with search-react's `SearchPage` scoped to the category
  (`defaultType="listing"`, `defaultCategory=<id>`), each hit drawn as
  listings-react's `ListingFeedCard` from its stored card. Listings without
  search keeps the `ListingBoardPane` fill. `NAV_ENTRY_MOUNTS` `slot_fills`
  take a list of alternatives (`pairs`, `imports`, `type_imports`, `hooks`,
  `helpers`, `jsx`); a fill's hooks run before any early return.
- **`stapel-preset-gate`: a composite selecting search ships a source
  (SH1).** A composite whose selection holds the `search` pair (member or
  companion) must ship `SETTINGS_DEFAULTS["STAPEL_SEARCH"]["SOURCES"]`, each
  value an importable attribute; otherwise the host boots with
  `stapel_search.W001` and an empty search page.
- **R013 follows the bound to the enveloped value (AU3-18).** A slice, a
  `limit=`-style keyword or a paginate call counts only inside the expression
  placed under `results`/`items`, followed through local assignments; a
  `limit` or slice elsewhere in the method no longer silences the rule. A
  handler with a lookup kwarg (`get(self, request, pk)`) is a detail view and
  is skipped, so a cart's `items` is no longer reported.
- **The ui-wiring stamp is checked against released shas (AU3-19).**
  `inspect_script` calls a script pristine only when its body hashes to a
  sha in `ui_wiring.RELEASED_SCRIPTS`, shipped in this package; an edited
  script whose stamp was recomputed is refused. A test holds the shipped
  script to the table.
- Pins: stapel-shop 0.2.39 and stapel-booking 0.1.7 (the `listing` search
  source), stapel-notifications 0.29.0 (dedup keys) with stapel-core 0.95.3, the
  floor it requires. Test-extra floors move
  to shop 0.2.39 and booking 0.1.7.

## [0.78.0] — 2026-11-05

Minor: a generated project's images can build on the shared fleet runtime.

- **`--image-base fleet|upstream`** (`create_project(image_base=, fleet_tag=)`).
  `upstream`, the default, leaves every generated Dockerfile as it was.
  `fleet` builds the backend `FROM stapel-images/stapel-runtime:<tag>`, which
  carries the catalog's pinned stapel closure, so the project's own
  `pip install -r requirements.txt` is a no-op (pins match) or a thin delta;
  the cdn variant's vips-builder stage is gone (the runtime is on media-base).
  The frontend builds on `node-build:<tag>` and its `export` stage is
  `FROM alpine:3.24.3` holding only `dist/` and the publish step, so no
  `node_modules` ships. Both images use one dated tag (`--fleet-tag`,
  `$STAPEL_FLEET_IMAGE_TAG`, default `20261105-325a4c29`); a moving tag,
  a missing tag, or `--base-image` together with `fleet` is refused.
  `stapel-new-service` in a fleet project follows the project's tag.
- **IMG005** (`stapel-image-lint --preview [--base-tag TAG]`,
  `image_lint.lint_preview_dockerfile` / `lint_preview_project` for the
  preview sanitizer): every `FROM` is an earlier stage, a stapel-images image
  on a dated tag, `scratch`, or a pinned `alpine:X.Y.Z` stage that installs
  nothing; all fleet references share one tag, equal to `--base-tag` when
  given. An error, and `# noqa` does not apply. `stapel-runtime` grades as a
  media-tier base for IMG001-IMG003.
- **`stapel-runtime-image`**: `emit` writes the runtime closure (each
  composite scaffolded as Studio does, the union with stapel libraries pinned
  `==`); `check --manifest` compares requirements to a runtime manifest
  offline; `dry-run` runs `pip install --dry-run`; `thin-check` builds a
  composite's images and fails on backend unique layers over 300 MB, a
  non-empty dry-run inside the runtime, or `node_modules` in the export
  image. On stapel-images pipeline 3032494082 all four composites passed with
  backend unique 0.1 MB over a 1312 MB runtime, a 10-11 MB export image and
  0 installs; the upstream shop images still build (backend 538 MB, export
  601 MB).
- Tests: `tests/test_runtime_image.py`, including `test_preview_image_is_thin`
  (runs only with `STAPEL_IMAGE_BUILD_TESTS=1` on CI or a stand runner).

## [0.77.1] — 2026-11-05

Patch: an anonymous shopper can add to a stapel-orders cart.

- **A guest is minted at the add.** stapel-orders keys carts on the
  stapel-auth guest account, so a visitor with no session got 401 on the
  first add-to-cart. A backend module now declares its guest-keyed writes in
  `STAPEL_LIBS[key]["elevation_actions"]` (orders: `orders.add_to_cart`), and
  when such a module is selected with guest sessions on (auth model `public`
  or `anonymous`, `AUTH_ANONYMOUS` not closed by `--module-config`), the
  generated `modules.tsx` exports `AUTO_ANONYMOUS_ACTIONS`, passes it to
  `createAuthRuntime({ autoAnonymous })` and mounts `@stapel/core`'s
  `ElevationProvider` with the auth runtime's source. A control that runs its
  write through `useElevation(<action>).run(...)` mints the guest at the
  click (`POST /anonymous/`, never on render). No such module, an internal
  deployment or a closed guest axis: the file is unchanged.
- **The minimal preset reads the session cookie.** Its `REST_FRAMEWORK`
  replaces core's dict and named no authenticator, so every module view saw
  a stapel-auth session (a guest's included) as no credentials (403).
  `DEFAULT_AUTHENTICATION_CLASSES` is now `JWTCookieAuthentication` plus
  `SessionAuthentication` for the admin's browsable API.
- Test: a generated auth+orders project answers a no-session add with 401,
  mints a guest, and the guest's add lands in its cart (`stapel-orders`
  joins the `test` extra).

## [0.77.0] — 2026-11-05

Minor: scoped page embeds and fresher scaffold templates.

- **`page.actions` is a page slot, not chrome.** A pair's embed with
  `slot: "page.actions"` and `scope: {navEntry}` is placed on that entry's page
  (`_shell_slots.plan_page_embeds`), never offered to or dropped by the shell
  template, even though the shell-templates mirror lists `page.actions` under
  sidenav-only. The page wrapper fills the component's `slots` prop with a
  render function of the route params; each embed's props come from
  `@stapel/core` `resolveEmbedProps` (`props` + `routeProps`), and an embed
  whose route param is absent renders nothing. `NAV_ENTRY_MOUNTS` names the
  pages that render a slot (`page_slots`); `listings.detail` is the first. An
  embed without a scope, scoped to an unmounted page, or to a page without the
  slot is dropped with a note and listed in `stapel.composition.json`
  `shell.dropped`; placed ones are listed under `pages`.
- Pins: `@stapel/core` 0.31.0 (`NavEmbed.scope`/`routeProps`,
  `resolveEmbedProps`), `@stapel/listings-react` 0.43.0 (`ListingDetailPane`
  `slots`), `@stapel/shell-react` 0.20.1 (same train).
- `stapel-new-library` CI: the current library workflow — Python 3.11–3.14,
  stapel-core from PyPI by the declared range (git-main only in the advisory
  `core-main` job), the fleet gates (`stapel-verify`, `stapel-schema-lint
  --strict`, `stapel-migration-lint --strict`, emit-check) and a
  `release-track` job; the 3.14 classifier. A freshly scaffolded module and
  library both pass `stapel-verify` (the ping view escapes R007, the library's
  unread example knob escapes CFG006).
- `stapel-new-react-lib`: antd dev dependency `^6.5.0` (was `^5.20.0`); the
  peer range stays `>=5.20.0 <7`.

## [0.76.1] — 2026-11-05

Patch: the registry learns stapel-orders and the releases it rides on.

- `STAPEL_LIBS["orders"]` — stapel-orders 0.1.0 (cart, checkout and orders over
  opaque purchasables), mounted at `orders/api/`, purge beat
  `stapel_orders.beat.get_orders_beat_schedule`. Opt-in and **not** a shop
  companion: companions expand transitively and classified requires shop, so a
  companion would put a cart into every classified project. `--modules shop
  orders` sells the catalog with no glue: the shop preset's
  `STAPEL_ORDERS["PURCHASABLE_TYPES"]["listing"]` is merged at runtime.
- Pins: stapel-shop 0.2.38 (that preset default), stapel-listings 0.28.0 (the
  `listings.purchasables` Function shop 0.2.38 requires), stapel-notifications
  0.28.3 (the `orders.placed` / `orders.status_changed` types).
- Not yet: `FRONTEND_REACT_LIBS["orders"]` — `@stapel/orders-react` has no npm
  release, and the peer-graph gate fails on an unresolvable pair pin.

## [0.76.0] — 2026-10-23

Minor: a new error-level rule in `stapel-lint`.

- **R013** reports a list endpoint that answers a hand-built page envelope
  with nothing bounding the rows: a `get`/`list` of a view class without a
  `pagination_class` (on the class or a base in the same module) that builds
  `{"results": …}` / `{"items": …}`, where the method has no slice and no
  `limit`/`anchor`/`cursor`/`page_size`/`paginat…` name. It looks paginated
  and returns the whole table, with no anchor for the next page; the fix is
  `AnchorPagination` (`stapel_core.django.api.pagination`). Decorators are
  not read (an inline OpenAPI schema's `items` is not a body), nor is a dict
  with a `type` key. Not seen: a bound inside a service the view calls (`#
  noqa: R013` on the reported line or the `def`, with the reason), and a bare
  `many=True` list. Measured on every `stapel-*` library: 3 hand-built
  envelopes, all exempt (1 paginated, 2 bounded by `limit`), 0 reports.
  Registered in `escape.RULE_REGISTRY`.

## [0.75.0] — 2026-10-23

Minor: the UI wiring check speaks protocol 2 (new result fields, exit 3), and
its make target takes `API_BASE`.

- The request check verifies the full path, base included. A request under
  another base is red (`… is under /api, not the canon /<slug>/api`); 0.74.0
  matched only the path after `/api` and passed it. Paths are evaluated from
  their constant parts: string and template literals, `+`, module and
  imported consts, object-literal members, `import.meta.env.*` from the
  frontend's `.env` files (Vite's production precedence) with `??`/`||`
  defaults, helpers that prefix a parameter, and clients created with a
  `baseURL`/`baseUrl`/`prefixUrl`.
- A `base` check per page: every API path in the page's scope sits under the
  canon (`--api-base`, the manifest's `api_base`, the bases of its requests),
  a base a `@stapel/*-react` pair declares, or a module mount from
  `reserved-paths.json` (a bare `/api` is no module's). The scaffold passes
  `API_BASE ?= /<slug>/api` (monolith) and `/api` (minimal).
- A handler that is a prop of its component is followed one level up: green
  when some `<Component prop=…>` passes it (the request is then searched from
  that module too), red when the component is rendered and nobody passes it.
- A request a `@stapel/*-react` pair issues passes when the pair's
  `manifest.json` declares the operation (method and path).
- UNVERIFIABLE, never green: a base built from a runtime value, a handler from
  `{...spread}` props, a handler prop of a component rendered nowhere, a pair
  with no `manifest.json`. The result carries `unverifiable` (count and per
  criterion); exit 3 when nothing failed but something was unverifiable.
- An action whose testid is not rendered still gets its request checked from
  the page module.
- The minimal preset writes the script and the target over `frontend/`
  (without one: exit 2, `no frontend at …`); `stapel-frontend-repo-init
  --surface public` writes the script and a `Makefile` with the target
  (`--frontend .`) into a split-repo frontend, and its eslint config ignores
  the script. CI runs both on every composite.
- The script is stamped (stapel-tools version, protocol, sha256 of the shipped
  text). `ui_wiring.backfill_decision()` is the policy for callers that write
  it into existing projects: write when absent, keep a pristine script of the
  current protocol, upgrade a pristine older one, refuse an edited one or one
  newer than the caller.
- Pin: `@stapel/auth-react` 0.28.1, what npm serves (the e2e nav-mirror gate
  was red on the stale 0.28.0).

## [0.74.0] — 2026-10-23

Minor: the generated monolith carries a new root script and make target.

- Static UI wiring check (VERDICT-D10 fork 1a). The monolith scaffold writes
  `scripts/ui-wiring.mjs` and a root `frontend-wiring` target
  (`MANIFEST ?= contracts/ui`, a file or a directory of manifests). A manifest
  names, per acceptance criterion, the SPA pages a feature renders: route, h1,
  `data-testid` values and actions (`{testid, handler, request: {method,
  path}}`). The script reads `frontend/src` with the TypeScript compiler API
  from `frontend/node_modules` (about a second, nothing built): red when a
  testid is not rendered by exactly one module, an action's element has no
  handler (click: `onClick`/`to`/`href` or a submit button in a form with
  `onSubmit`/`onFinish`), or neither its module nor one it imports (two hops)
  holds the request path (after its `/api` segment) with the method. Every
  run ends in a `UI_WIRING_RESULT <json>` line; exit 2 when it could not
  check anything. `stapel_tools.ui_wiring` exposes the script, the make block,
  `manifest()` and `parse_result()` for callers that backfill older projects.

## [0.73.0] — 2026-10-23

Minor: the boot-contract meta-gate gains a check, so a project that
regenerates `scripts/verify_boot_contract.sh` also needs the new bootstrap
step.

- Project seeds are declared and run (VERDICT-D10 fork 3). The generated
  `config/settings/base.py` carries `STAPEL_SEEDS: list[str] = []`, and
  `bootstrap.sh` ends its steps with `optional "seeds" python manage.py
  run_seeds` (stapel-core 0.95.0), after the library seeds. An empty list
  runs nothing; an unknown or failing seed degrades the boot and is named.
  `verify_boot_contract.sh` check 9 fails a service whose bootstrap lost the
  step (`STAPEL_SEEDS` would never run).
- The service `conftest.py` registers the test helpers the selected modules
  ship (VERDICT-D10 fork 4): `pytest_plugins = ["stapel_auth.testing"]` when
  auth is selected, nothing otherwise. Driven by a registry field
  (`STAPEL_LIBS[key]["pytest_plugin"]`), no `pytest11` entry point.
- Pins: stapel-core 0.95.0, stapel-auth 0.50.1 (the releases the two items
  above call; auth 0.50.0 was tagged and never published).

## [0.72.10] — 2026-10-22

Patch: a selected composite, socket module, beat module or gdpr is wired by
the scaffold, and every composite preset is held equal to the registry
(AUDIT-BRICKS-2, the scaffold half Brigade AC deferred).

- Composite `preset.SETTINGS_DEFAULTS` reach the generated settings (SO-1).
  The settings import each selected composite's preset at load time and merge
  it two levels deep under any explicit `STAPEL_<MOD>` value; later composites
  refine earlier ones (shop then classified). social's reviews `TARGET_TYPES`
  `profile` entry, which no generated app had, is now live.
- `stapel-preset-gate` (new CLI, `make preset-gate`, a CI step): each
  installed composite preset equals `STAPEL_LIBS` — INSTALLED_APPS and their
  order, URL mounts, the SETTINGS_DEFAULTS shape — and every
  `FRONTEND_COMPOSITES` pair has a backend in the composite's selection. What
  it flagged was fixed at the source: stapel-shop 0.2.37 and stapel-booking
  0.1.6 mount categories and listings under `<mod>/api/` (BK-3), booking adds
  `stapel_categories` and auto-approves on publish (BK-1/2), stapel-social
  0.1.8 adds `stapel_realtime`, stapel-classified 0.11.1 follows the emitted
  order.
- Registry: `listings` requires `categories` (publish calls
  `categories.features`); `classified` mounts `classified/api/` and requires
  vocabularies, search and moderation; new key `companions` selects the
  backend of every frontend pair a composite installs beyond its members
  (auth, cdn, profiles, currencies, search, vocabularies, chat), so the
  storefront pages have something to call (SE-1, SO-3); `vocabularies` sorts
  first of the attribute consumers, `moderation` and `search` after the
  modules whose facts they listen to.
- `STAPEL_LIBS["search"]` (stapel-search 0.18.2, mounted `search/`) and
  `STAPEL_LIBS["realtime"]` (0.2.3, `[channels,redis]`). The minimal (SQLite)
  preset gets search's SQLite backend; a selection with listings and no
  moderation sets `AUTO_APPROVE_ON_PUBLISH` (both overridable).
- Chat and video select stapel-realtime, and its selection wires the socket
  (CH-8): `ASGI_APPLICATION` and a `config/asgi.py` built by
  `build_websocket_application`, the `channels` signal transport,
  `CHANNEL_LAYERS` (redis on the service tier, in-memory on minimal),
  `STAPEL_REALTIME` origins and `URL_PREFIX`, `daphne` (prod `RUN_CMD`; the
  dev tier installs the daphne app so `runserver` serves ASGI), and `/ws/<mod>/`
  proxy rules with the upgrade headers in local nginx, prod nginx and Vite.
  chat, docs and notifications declare their socket paths next to video's.
- `CELERY_BEAT_SCHEDULE` from `stapel_moderation.beat` and
  `stapel_search.tasks` when those are selected, plus core's taskstore sweep
  on the service tier (MD-1); celery joins the minimal requirements then.
- `stapel_gdpr.guards.AccountClosureGuardMiddleware` appended to MIDDLEWARE
  when gdpr is selected (GD-3).
- Pins: core 0.94.0, auth 0.49.0, billing 0.24.1, cdn 0.30.0 (core 0.94's lifecycle.E001 refuses 0.29),
  notifications 0.28.1, profiles 0.22.1, translate 0.8.5, workspaces 0.37.0,
  gdpr 0.9.0, agent 0.38.1, attributes 0.9.5, categories 0.25.0, chat 0.11.0,
  listings 0.27.0, moderation 0.8.4, recordings 0.42.0, reviews 0.8.0,
  vocabularies 0.4.4, shop 0.2.37, classified 0.11.1, booking 0.1.6,
  social 0.1.8.
- Live-run defects from the Tier 0 composite e2e (Brigade Y):
  - the local compose `db` service ensures the service databases against the
    REAL server (`pg_isready -h 127.0.0.1`; the initdb temp server answers on
    the socket only and was killed mid-script) and retries the script (D9);
  - bootstrap seeds reference data: `load_default_currencies` when currencies
    is selected, `load_catalog --seed-if-empty` from a generated starter tree
    (`fixtures/catalog/`, one per composite) when categories is (D14);
  - the generated `modules.tsx` mounts `MandateProvider` with the storefront's
    session-derived source when auth is selected without workspaces, so the
    listings composer, "my listings", favourites and calendar RSVP are no
    longer permanently disabled (D1), and the listings runtime gets
    `resolveImage: listingImageFor` (`src/lib/cdn.ts`, the 720 preview tier)
    so photos render (D4);
  - `/c/:slug` fills `renderListings` with listings-react 0.42's
    `ListingBoardPane` (the public board narrowed by stapel-listings 0.27's
    `?category_id=`) whenever listings is installed (D5);
  - `/app/calendar` hands the signed-in user's id to `<Calendar viewerId>`
    (which passes it to its EventSheet) inside a `CalendarPeopleProvider`
    that names the viewer, so RSVP and edit are no longer hidden;
  - the derived gdpr `DATA_OWNERS` map reads the expanded selection, so a
    composite's members' stores are listed (gdpr.E002/E010).
- npm pair pins follow what npm serves: auth-react 0.28.0, calendar-react
  0.9.1, chat-react 0.23.1, listings-react 0.42.0, moderation-react 0.4.0,
  notifications-react 0.13.1, recordings-react 0.11.2, reviews-react 0.9.0,
  workspaces-react 0.23.0 (nav mirrors unchanged).
- CI matrix `composites` (`scripts/composite_gates.py`), one leg per
  composite: generated as a minimal and a monolith project, the union of their
  requirements installed in one resolution, and each project's check
  (monolith: base and dev), boot-smoke, migrate plus the bootstrap seeds
  (monolith on a postgres service), pytest and ruff run. CI matrix
  `composite-frontends`: each composite's generated SPA installed from npm,
  linted and built.

## [0.72.9] — 2026-10-22

Patch: the account menu and the workspace switcher are placed by the scaffold
from their pairs' `embeds`, and an intake can ask about slots from one function.

- Registry mirrors `auth.account_menu` (`topbar.end`, member, opens
  `account.root`) and `workspaces.switcher` (`topbar.start`, member). With
  auth + workspaces + notifications on `topbar-sidenav` the generated
  `embeds.generated.tsx` fills `topbar.start` with the switcher and
  `topbar.end` with the bell then the account menu, `onOpen` routed to
  `/app/notifications` and `/app/account`; no file is edited by hand.
- New registry field `shell_provider`: a selected pair's provider wraps the
  "/app" chrome inside the session gate. Workspaces sets
  `WorkspaceSelectionProvider`, so the switcher and the five workspace screens
  read one selection (they used to say "choose a workspace" forever).
- `_shell_slots.offer_slots()`: what the installed pairs offer a template,
  with `conflicts` on contested single-capacity slots; `plan_slots` runs on it.
- `--slot <slot>=a,b` keeps that subset of a slot's embeds (hiding one embed of
  a shared slot, which `none` cannot say); unknown members are refused.
- Pins follow npm: auth-react 0.27.0, workspaces-react 0.22.1, cdn-react
  0.8.2, listings-react 0.41.0, categories-react 0.36.0.
- `SCH004` (schema-wire lint, warning; `--strict` promotes): an enum
  component carrying a drf-spectacular collision name (`StatusD41Enum`: the
  property camelized plus three hash characters), recognised by shape and by a
  referencing property of that prefix. Such a name moves with unrelated edits
  and breaks a client's `Schemas["StatusD41Enum"]`; pin it in the contract
  harness (`ENUM_NAME_OVERRIDES`).
- `SIB007` (sibling lint, error): a CONFIG.MD row source the declared
  `stapel-core` floor cannot read. Core parses `settings` rows only from
  0.92.1; three libraries shipped them with lower floors, so a resolver could
  install a core whose `manage.py check` raised `ConfigManifestError`.
- `CFG009` (config lint, warning during the sweep): a library row that says
  `env` for a key its `AppSettings` never reads from the environment (a
  container default, refused by core's `conf.E002`, or an
  `import_strings`/`no_env` key, ignored with `conf.W001`). 148 rows across 21
  libraries on 2026-10-22.
- `CFG010` (config lint, warning): a key a library offers in
  `AppSettings(defaults=...)` with no row in its CONFIG.MD section, so the
  project registry never shows it (313 across 15 libraries).
- The project CONFIG.MD keeps two libraries' knobs of one name
  (`ALLOW_ANONYMOUS_WRITES` of listings and reviews, five `SCOPE_PROVIDER`s):
  rows are keyed by owner, not by name, so the second one is no longer dropped.
- Scaffolded nginx (prod and local) answers 404 for
  `/media/<slug>/protected/` and `/media/<slug>/private/`: stapel-cdn's clean
  copies of watermarked images and its non-image originals are served only
  through signed links. The public media route served the whole volume.

## [0.72.8] — 2026-10-22

Patch: a generated project's root `.gitignore` ignores `var/`.

- `var/` holds runtime output (the file mailtrap writes `var/mailtrap/`) and
  scratch files of a coding session; an `add -A` commit took probe files from
  `svc-*/var/` into a task branch. Test: the generated `.gitignore` names
  `var/` (red on 0.72.7).

## [0.72.7] — 2026-10-22

Patch: a generated project's root `.gitignore` keeps frontend tool output out
of commits.

- Ignores `node_modules/`, `.pnpm-store/` and `*.tsbuildinfo`. pnpm creates
  `.pnpm-store/` at the root of a bind-mounted checkout when its cache lives on
  another filesystem (a controls run in a container), and `tsc -b` writes
  `frontend/tsconfig.tsbuildinfo`; an `add -A` checkpoint committed 24k store
  files. Test: the generated `.gitignore` names all three (red on 0.72.6).

## [0.72.6] — 2026-10-22

Patch: a generated project's backend boots no matter which container starts
first.

- nginx mounts `static-content` and `media-content` with `nocopy` (monolith
  and microservices `docker-compose.base.yml`). Docker seeds an empty named
  volume from the first container that mounts it; nginx:alpine has a
  root-owned `/media` (cdrom, floppy, usb), so when nginx started first the
  backend (uid 10001) could not create `MEDIA_ROOT/<slug>` and every boot
  died in `migrate` on core `storage.E002`. Test: the nginx side of every
  volume a backend mounts carries `nocopy` (red on 0.72.5).

## [0.72.5] — 2026-10-22

Patch: the 0.72.4 content, publishable.

- `FRONTEND_REACT_LIBS["forms"]` pins `@stapel/forms-react` 0.4.2, the
  version npm serves (the stale-pin gate held 0.72.4 back from PyPI).

## [0.72.4] — 2026-10-22

Patch: a project generated with `--base-image` boots and passes its own
image lint.

- Ownership: the base drops to `USER 10001`, but every `COPY` landed
  root:root, so the service could not create `STATIC_ROOT` (core
  `storage.E002`). The final stage now copies with `--chown=10001:10001` and
  creates `<WORKDIR>/var`, `staticfiles` and `media` owned by uid 10001 (the
  settings defaults and the compose volume mount points; an empty named
  volume inherits its mount point's owner).
- Tier: a stapel base ref (`.../stapel-images/python-base:<tag>`) moves per
  service to the tier its requirements need — the same `service_need` rule
  `stapel-image-lint` IMG002 applies (stapel-cdn[images], recordings, video
  -> `media-base`; torch & co -> `ml-base`), on the same tag. Never lowered;
  digest refs and non-stapel refs are kept as given.

## [0.72.3] — 2026-10-15

Patch: generated projects can build from your own registry's Python base
instead of Docker Hub.

- `stapel-create-project --base-image REF` (also `$STAPEL_BASE_IMAGE`; the
  flag wins) sets the `FROM` of every generated Python service Dockerfile,
  both stages of the libvips template included. `stapel-assemble` takes the
  same flag. Default unchanged: `python:3.12-slim` / `-trixie`.
- A custom base is assumed to run as a non-root user (uid 10001), so each
  rewritten stage opens with `USER root` for the apt lines and the final stage
  returns to `USER 10001` before the service starts. Without the flag the
  Dockerfiles are byte-identical. The SPA's node Dockerfile is untouched.

## [0.72.2] — 2026-10-15

Patch: a generated monolith passes its own Tier-0 gates (eslint with every
stapel rule at error, `tsc -b`, `vite build`, vitest, `manage.py check` on the
dev profile, pytest) on the pairs published today, with no hand edits.

- `src/pages/ListingComposePage.tsx` follows cdn-react 0.8 and
  categories-react 0.35: `useUploadQueue` gets an explicit
  `{ kind: "image", assetType: "product" }` target, and the category schema
  is read as a `LoadState` (`loadStateFromQuery` + `mapLoad` over
  `CategoryFeaturesResult.features`), so `stapel/no-flattened-load-state`
  passes without a suppression. `featuresError` is passed only for a failed
  load; before, `null` reached the composer and it always showed "details
  failed". A project with listings and cdn adds `product` to
  `STAPEL_CDN["ASSET_TYPES"]` (an explicit `--module-config` value still
  wins).
- `@stapel/listings-react` brings `@stapel/currencies-react` along: the pair
  declares it an optional peer but its `/default` skin imports it
  statically, and `vite build` failed without it.
- `config/settings/dev.py` (and the minimal preset's settings) put the dev
  `SECRET_KEY`/`JWT_SECRET_KEY` into `os.environ` before `base` reads them,
  only when none is exported. stapel-core's `config.E001` resolves required
  keys from the environment, so with an aggregated `CONFIG.MD` present,
  `DJANGO_SETTINGS_MODULE=config.settings.dev manage.py check` failed with no
  env.
- The generated frontend is pnpm throughout: `packageManager: pnpm@11.9.0`,
  `frontend/pnpm-workspace.yaml` allowlists esbuild's build script
  (`allowBuilds`; pnpm >= 10 otherwise exits with `ERR_PNPM_IGNORED_BUILDS`),
  the Dockerfile installs that pnpm and runs `--frozen-lockfile` only when
  `pnpm-lock.yaml` is committed (no more `npm ci` without a
  `package-lock.json`), a `.dockerignore` keeps a host `node_modules` out of
  the image, and the dev compose service runs `pnpm install && pnpm dev`.

## [0.72.1] — 2026-10-15

Patch: a generated service's own test suite runs with no services.

- `config/settings/test.py` no longer star-imports `local`. It layers over
  `base` with sqlite in memory, locmem cache, in-process comm (Actions,
  Functions, Tasks), eager Celery and the file mailtrap backend, plus the
  local posture's prototype stage. Before, it inherited the compose
  PostgreSQL credentials, so `pytest` in a sandbox failed with `password
  authentication failed` (and a NOCREATEDB role could not create the test
  database), and it loaded django-debug-toolbar, which imports GeoDjango.
- A `pg` marker is registered in the generated `pytest.ini`; the service
  conftest skips `pg` tests unless `STAPEL_TEST_DB` is a `postgres://` URL,
  which also points the suite at that server. `tests/test_pg_profile.py` is
  the profile's own check that it reaches PostgreSQL.
- Already shipped in 0.72.0: the stapel-core requirement
  `stapel-core>=0.92.1,<0.93` (T13) and `CFG008`.

## [0.72.0] — 2026-10-15

Minor: the shell is a composition parameter — which chrome the SPA gets and
what the installed pairs put into its slots (top-bar bell, language switcher)
is decided by the scaffold from the pairs' own declarations.

- `stapel-create-project --shell topbar-sidenav|topbar-only|sidenav-only`
  (default `topbar-sidenav`; monolith only). `topbar-only` is refused for
  the monolith with the queue item named (`monolith --shell topbar-only`;
  the storefront generator already emits that chrome) and `sidenav-only` is
  refused as queued. The template table mirrors `@stapel/shell-react`'s
  `shell-templates.json` and a test compares the two.
- `--slot SLOT=EMBED|none`, repeatable: picks the embed for a
  single-capacity slot or silences a slot. A bogus slot lists the
  template's slots, a bogus embed lists the offered ones, and two embeds on
  a single-capacity slot without a choice is an error with the pick/none
  hint — never a silent first-wins. Member-only embeds are dropped, with a
  printed note, when nothing gates the shell. `assemble_scaffold` takes
  `shell` and `slots` and passes them through.
- `FRONTEND_REACT_LIBS` mirrors each pair's `embeds` (notifications' bell,
  translate's language switcher), and `check_nav_manifest_sync.py` compares
  them with the real `nav-manifest.json`: an embed on one side only is drift.
- `frontend/src/embeds.generated.tsx`: one component per filled slot
  (`TopbarEnd`), each embed imported from its pair and mounted with its
  declared props; an embed that opens a nav entry navigates to that entry's
  routed path. `AppChrome` passes them as `slots` when the pinned shell is
  at or above 0.20.0. A selection that fills no slot gets exactly the
  container it got before.
- `frontend/stapel.composition.json` records the composition as the
  scaffold understood it (template, filled slots, `--slot` choices, dropped
  embeds, auth model and gate, theme, modules); the generated nav gate
  checks that every slot it names has a component.
- Pins: `@stapel/core` 0.30.0, `@stapel/shell-react` 0.20.0,
  notifications-react 0.13.0, translate-react 0.3.0, workspaces-react
  0.21.0, auth-react 0.26.0, recordings-react 0.11.1 (the one the
  stale-pin gate named).
- `CFG008` (stapel-config-lint, so every library's pre-push and CI via
  stapel-verify): a CONFIG.MD row whose source is outside `env`, `vault`,
  `settings` is an error naming the key, the bad value and the accepted set.
  stapel-core's manifest reader refuses such a row at boot, which made every
  project installing the library fail `manage.py check`. The CONFIG.MD parser
  can now collect such rows instead of stopping at the first one.
- Generated projects require `stapel-core>=0.92.1,<0.93` (pin 0.92.1, verified
  with `pip index versions stapel-core`; the next-minor ceiling every stapel-*
  requirement uses). 0.92.1 is the first core whose config manifest reader
  accepts the `settings` source; under `>=0.91.0,<0.92` the `settings` rows
  stapel-cdn, stapel-vocabularies and stapel-agent ship failed
  `manage.py check` on every fresh project.

## [0.71.0] — 2026-10-15

Minor: the scaffold assembles a working application from parameters —
the auth model, the posture stage and the colour theme are CLI parameters,
and a `--no-submodules` monolith installs every library from PyPI.

- `stapel-create-project --auth-model none|anonymous|public|internal`,
  `--auth-kinds phone,email,password,oauth,magic,sso,passkey,qr` and
  `--posture prototype|live`. The model renders stapel-core's deployment
  posture (`public_space` / `private_space(door="invite_only")`) into the
  inherited settings, states every `AUTH_<KIND>_LOGIN` axis when kinds are
  given (registration doors stay the posture's), brings the auth module,
  and decides whether the SPA gets `/login` + the `/app` gate.
- Mock OTP is the posture's, not a per-service flag: the local settings
  module declares `stage="prototype"` and stapel-auth (>= 0.38) mocks and
  logs the code there; base/prod declare `live`. `DEV_MOCK_OTP_BLOCK` and
  every generated `USE_MOCK_*` line are gone. The minimal preset declares
  `live` under `DJANGO_ENV=prod` and `prototype` otherwise.
- `--landing`/`--auth` on a project type without a frontend is an error
  instead of being silently ignored.
- `--theme default|ocean|forest|crimson|graphite|amber|<path>`. The
  generated `stapel.theme.json` is now `@stapel/tokens`' own
  `theme.default.json` (the old inline copy failed the package's contrast
  gate with 29 errors); each preset swaps only the brand ramp and is checked
  against the `stapel-tokens` bin in the test suite (0 errors).
- Python registry pins raised to the current PyPI releases (they were
  months stale: stapel-auth 0.5.4 against 0.48.0, stapel-core marked
  unpublished at 0.44.2). 29 of 31 libraries co-resolve at their newest
  versions; stapel-booking 0.1.4 and stapel-social 0.1.5 carry ceilings on
  older siblings and do not resolve next to the current ones.
- A monolith generated with `--no-submodules` lists every selected library,
  core included, in the service's `requirements.txt` and no longer copies a
  vendored `stapel_core` that was never checked out.
- A selection with workspaces and without billing declares
  `STAPEL_WORKSPACES["ALLOW_UNBILLED"] = True` instead of booting into
  `stapel_workspaces.E011`.
- Frontend: `@stapel/translate-react` is a registered pair (language screen
  under the account section); stale pins raised (`@stapel/core` 0.29.0,
  `@stapel/cdn-react` 0.8.0, `@stapel/shell-react` 0.19.1, attributes-react
  0.18.0, categories-react 0.35.0, chat-react 0.23.0, forms-react 0.4.1,
  geo-react 0.7.1, listings-react 0.39.0, recordings-react 0.11.0).
- Frontend gates ship with the app: `eslint.config.js` runs the TypeScript
  layer and every `@stapel/eslint-plugin` rule at error (`npm run lint`,
  `--max-warnings=0`), and `src/__tests__/nav.test.ts` (`npm test`) fails
  when a menu destination has no mounted route.
- The generated landing page, section landings and staff gate read their
  copy from `src/i18n/keys.ts` through `t()`; they no longer fail
  `stapel/no-hardcoded-text`.
- `CFG001` no longer reports host scripts: a file under `tools/`, `e2e/` or
  `scripts/` that imports no Django, no `stapel_*` library and no
  first-party module is not Django code; `# stapel: host-script` in the
  first ten lines exempts a file anywhere.
- `FED005`: the compose reader resolves YAML anchors, aliases and merge keys
  (`<<: *a`, `<<: [*a, *b]`; explicit keys win, then earlier sources), so a
  compose file using them is checked instead of reported as unverified. An
  undefined alias is still FED005.

## [0.70.1] — 2026-09-20

Patch: the new hook tests were green on the author's laptop and red on every
CI runner, so 0.70.0 was tagged and never published.

The tests drive a real `git push`, which runs the WHOLE hook — including the
stage that is not under test, `stapel-exposure-lint`. That stage fails closed
with `EXP000` when the private-names list resolves to zero names, which is
exactly the state of a CI runner (the list is a secret the test job does not
get). On the laptop the list is there, so nine tests passed locally and the
same nine failed on 3.11–3.14, the tag's `ci-gate` refused to publish, and
0.70.0 stayed unpublished. A test that can only pass on the machine that
wrote it is the class of gate that proves nothing.

The suite now points `STAPEL_PRIVATE_NAMES_FILE` at a list holding one name
no scratch repo contains, so the stage runs, passes, and the only thing that
can refuse those pushes is the stage being tested. Verified the way CI sees
it: the suite passes with `HOME` pointed at an empty directory.

Everything in 0.70.0 below ships here.

## [0.70.0] — 2026-09-20 (tagged, never published — see 0.70.1)

Minor: `pre-push` refuses a branch that does not contain the default branch,
and `stapel-hooks` makes the installation of the hooks checkable.

Branches cut from a base hundreds of commits old keep arriving. Nothing about
merging one looks wrong — it applies cleanly and CI is green — and it reverts
everything that landed on the default branch in between. The push is the last
moment at which the person who knows both sides is still there to resolve it,
so the `.githooks/pre-push` template gained a first stage,
**branch-contains-default**:

- reads git's `<local ref> <local sha> <remote ref> <remote sha>` lines from
  stdin; skips tag refs, deletions, and pushes whose REMOTE ref is the default
  branch itself (git already enforces fast-forward there);
- resolves the default branch from `refs/remotes/<remote>/HEAD`, falling back
  to `main`, then `master`;
- `git fetch --quiet <remote> <default>` under a hard 20 s watchdog — plain
  job control, because `timeout(1)` is coreutils and is on neither stock macOS
  nor Git for Windows — and REFUSES when that fetch fails: unverified
  freshness is not a pass, and a push would not work offline anyway;
- refuses when `<remote>/<default>` is not an ancestor of the pushed sha,
  printing how many commits behind the branch is and the exact commands that
  fix it, stating that rebasing a published branch is not the fix and neither
  is `--no-verify`;
- no environment-variable escape hatch. POSIX sh, so it runs under Git for
  Windows' `sh`.

The hook is only half of it: `core.hooksPath` is per-clone and unversioned, so
a repo that carries the hook has none in a fresh clone and an inactive hook
looks exactly like a passing one. New `stapel-hooks` command:
`install` points `core.hooksPath` at `.githooks` (writing the template only
when the hook is absent — hand-maintained variants are kept) and verifies it
took; `doctor` exits non-zero when the hooks are not active, not executable,
or when the installed hook's version marker (`# stapel-hooks: pre-push v1`) is
older than the shipped template. `make check` runs `hooks-doctor` first.

Shipped in the same release, because the e2e job's stale-pin gate would
otherwise fail this tag for an unrelated reason: 11 `FRONTEND_REACT_LIBS`
pins raised to what npm serves now (auth 0.25.0, billing 0.12.0, calendar
0.9.0, cdn 0.7.0, listings 0.38.0, notifications 0.12.0, profiles 0.27.1,
recordings 0.9.0, search 0.52.1, video 0.4.0, workspaces 0.20.0). A pin the
registry has already overtaken is a stale pin, not a pending publish.

Also: generated libraries now carry a `.gitattributes` pinning `*.sh`,
`.githooks/*` and `scripts/*` to `eol=lf` (a CRLF checkout makes a hook "not
found" under Git for Windows, i.e. silently absent), the scaffold writes every
file with LF regardless of the platform it is generated on, and
`setup-hooks.sh` verifies the setting it just wrote instead of assuming it.

## [0.69.3] — 2026-09-18

Patch: refresh the frontend scaffold's stale `@stapel/*` npm pins.

The `e2e-generated-project` job's stale-pin gate
(`check_nav_manifest_sync.py --registry`) failed the last four release
attempts (0.68.0 through 0.69.2) for the same underlying reason each time:
the frontend monorepo kept publishing pairs faster than this repo's pins
tracked them, and the gate is designed to catch exactly that — a
`FRONTEND_REACT_LIBS`/substrate pin that npm's registry has already
overtaken is a STALE PIN, not a pending publish, and every generated
project installs the old version until someone raises the pin.

Raised every flagged pin to what `npm view <pkg> version` serves now: 15
`FRONTEND_REACT_LIBS` entries (auth, billing, categories, cdn, chat, gdpr,
listings, moderation, notifications, profiles, recordings, reviews,
search, video, workspaces), the substrate (`@stapel/tokens-antd`,
`@stapel/shell-react`), and both dev-dep tables
(`_frontend_templates.PACKAGE_JSON` and `PUBLIC_DEV_DEPS`, kept in
lockstep here) for `@stapel/eslint-plugin` and `@stapel/tokens`. Verified
against the real registry: `check_nav_manifest_sync.py --registry`,
`check_npm_peer_graph.py` and `e2e_npm_pins.py --check --strict` against a
freshly generated project all pass.

## [0.69.2] — 2026-09-18

Patch: the `.githooks/pre-commit` Dockerfile-build gate no longer probes
docker before checking whether a Dockerfile is even staged.

The gate (added in 0.69.0) ran `docker info` first and only then looked for
a staged Dockerfile. With Docker Desktop installed but its daemon
unresponsive — a real state on a real laptop — `docker info` hangs
indefinitely, and every commit in every consumer repo hung for minutes,
Dockerfile or not, until someone killed the probe by hand. Two agents hit
this on the same machine in one session.

The gate now computes the staged-Dockerfile list first; empty means it
never touches docker at all. Only when a Dockerfile is staged does it probe
docker, under a hard 15s watchdog (plain bash job control — `timeout(1)` is
not on stock macOS, and the hook's own shebang is bash). Timeout or failure
prints one line ("docker unavailable (timeout/failure): skipping the
Dockerfile build gate — CI builds it") and exits 0. Both backgrounded
watchdog/probe subshells redirect their own stdout/stderr away from the
hook's inherited fds — otherwise a caller that captures hook output via a
pipe (a CI wrapper, a test) blocks on EOF until the orphaned process closes
it, which reintroduces the same class of hang for anything other than an
interactive tty.

## [0.69.1] — 2026-09-17

Patch: the release-tag gate checks the COMMIT, not the working tree.

`make contract-check` regenerates the contract artifacts into a temp dir and
compares them with the ones on disk. That is a check of the tag only when the
disk matches the tag. Twice in one night it did not: the disk was right — `make
contract` had just been run — and the commit was stale, because the pathspec
`git add` named `docs/capabilities.json` and `make contract` writes four files.
Both tags passed this gate, went red in CI on drift, and burned a version
number each; stapel-core 0.82.2 exists only to carry 0.82.1's content.

The gate now refuses a tag whose working tree has drifted from the commit it
points at, and names the files. Tracked content only — scratch files are not
drift. Branch pushes are untouched: this is a release rule.

Deliberately NOT fixed by making `make contract` stage what it writes. A build
target that runs `git add` is a target that commits work nobody read, which is
the same hazard that put another agent's files, and then another agent's edits,
into two of tonight's commits — with a nicer label on it.

## 0.69.0 — 2026-09-17

### Added — a release tag may not be cut over stale contract artifacts

The pre-push hook now runs `make contract-check` when the ref being pushed is
a `v*` tag, and refuses the push if the committed artifacts do not match what
the code emits. Nothing on a branch push; one check on a tag.

**This is the cheap half of a gate that already worked.** CI refuses to
publish a release cut over stale artifacts — the drift tests fail and the
publish workflow's `ci-gate` waits on a green CI run for the tagged commit —
and that is exactly what stopped stapel-gdpr 0.7.3 and stapel-profiles 0.20.5
from ever reaching PyPI. Neither is on the index.

What nothing stopped was the TAG. So the tag landed, CI went red, and the
version number was burned: two in one night, each needing a re-cut under a new
number and a changelog entry explaining the hole. This catches it before the
tag leaves the machine, where fixing it costs a `make contract` and a commit
rather than a version.

The expensive half stays in CI, and deliberately: only CI can prove the
artifacts regenerate on a clean checkout with the pinned toolchain, rather
than on whatever this laptop happens to have installed.

Proved against the two real commits rather than a fixture — `make
contract-check` on the tree of `stapel-gdpr v0.7.3` exits 2 with
`DRIFT: docs/capabilities.json is stale` and `version drift: pyproject.toml
says 0.7.3, docs/capabilities.json says 0.7.2`; on `v0.8.0` it exits 0.

A repo with no `contract-check` target is not blocked: not every repository
emits a contract, and absence is not a failure.

## 0.68.0 — 2026-09-16

### Added — the artifact under test must be the artifact you edited

A pytest plugin, auto-loaded wherever stapel-tools is installed, that asserts
at session start that the package a repository BUILDS imports from inside that
repository. Exit code 3 and a message naming both the stale path and the fresh
one, before a single test runs.

The failure it exists for: in a shared development virtualenv `stapel_profiles`
was installed as a regular (non-editable) copy at 0.20.2 while the repo sat at
0.20.4. Every test run in that repo imported the installed copy — green suite,
real coverage, measuring a month-old library, for an unknown number of sessions
because nothing ever said so. It surfaced only because a NEW name failed to
import; a change to an existing function would have silently exercised the old
body and passed.

That is a class, not an incident: **a run that reports on a different copy of
the thing than the one you changed.** Its siblings tonight were a Docker build
reusing a cached pip layer after requirements.txt moved (four services kept
0.2.1 while reporting "Built"), and a generated artifact committed stale
against its own source (`docs/capabilities.json` embedding a version pyproject
had moved, which burned a release tag).

Scope is deliberately narrow, and the module says so in its own docstring:

* siblings are NOT checked — a repo legitimately reaches its siblings through
  installed copies, and asserting otherwise would demand a full editable
  workspace of everybody;
* it cannot see a stale copy inside a container image: that boundary is a
  build, not an import, and catching it means asserting the installed version
  against the pin AFTER the build;
* it cannot see a generated artifact stale against its input — that is what
  each repo's own contract drift gate is for;
* it is unnecessary in CI, because CI installs the repo under test from the
  checkout, so copy and source are the same by construction. The defect is a
  property of long-lived shared dev environments, which is exactly where
  nobody is watching.

`--no-freshness-check` / `STAPEL_SKIP_FRESHNESS=1` opt out, for deliberately
testing an installed artifact. Neither is a fix for the case above.

## 0.67.4 — 2026-09-14

The `registry` CI job's `stapel-registry-check` step has carried
`continue-on-error` since it was added, masking ~40 pre-existing gaps
(2026-08-07). Audited fresh: 125 REG001 findings across 22 repos (the fleet
grew; more repos accumulated their own history in the same shape).

### Every finding traced to real evidence, not guessed

For this repo's own 30: cross-checked against
`gh run list --workflow=publish.yml` and `pip index versions stapel-tools`.
Every missing tag is an actual FAILED "Publish to PyPI" run, superseded
within hours by the next version, which DID publish. Same shape as 0.61.0
(0.61.1's release commit): a retry sequence leaves a dangling tag behind, and
"closing" it by republishing superseded — sometimes actively broken, like
0.61.0's bad peer pin — code under an old version number ships known-bad
code to nobody, while moving or deleting an already-pushed tag is worse. So
none of the 30 gets closed; the CHANGELOG note here is the closure, same as
0.61.1's was.

The other 21 repos' 95 findings are spot-checked the same way
(`pip index versions` / `npm view`) and are real, but belong to those repos
— not edited here. One is a LIVE gap, not history: `stapel-alerts` 0.1.0 is
its own newest and only tag, never published — flagged to its owner, not
fixed here.

### `continue-on-error` stays — this backlog is permanent, not shrinking

Unlike the nav-manifest-sync and peer-graph backlogs closed in 0.67.1-0.67.3,
this one cannot reach zero without doing something worse than leaving it red
(republishing dead code, or moving/deleting pushed tags — both refused).
The CI comment now says so, so the flag is not mistaken for a "still working
on it" the way the other two were before they got emptied.

Tests: none — no check logic changed; the fix is the documentation of why
`continue-on-error` is not a TODO here, plus the CI comment carrying the
audited count and its evidence instead of a five-week-stale guess.

## 0.67.3 — 2026-09-14

`--registry` used to reach a pin's version comparison only THROUGH the
nav-mirror walk: it asked npm about a pair only after that pair's mirror
already disagreed with its own checkout. A pair with no nav manifest at all
(`attributes`, `cdn`, `currencies`, `reviews`, `vocabularies`) never carries a
mirror, so it never reached that question — and neither did the substrate
constants (`@stapel/core`, `shell-react`, `tokens-antd`, `tokens`, `image`,
`eslint-plugin`), which are not `FRONTEND_REACT_LIBS` entries at all. Two
pairs were about to be installed below another pair's declared peer floor,
invisible to a gate that only asks npm about pins it already suspects.

### `full_pin_table()` — the registry gate now walks the WHOLE pin table

`scripts/check_nav_manifest_sync.py --registry` gained a second, independent
walk: every `FRONTEND_REACT_LIBS` entry (nav-bearing or not) plus the six
substrate constants, read straight off the generator's own tables — no
sibling checkout involved. Each pin is compared directly against
`npm view <pkg> version`; a mismatch is a **STALE PIN**, named by source, and
fails. npm/network unreachable for one package stays the benign branch, the
same "an unanswered question is not a verdict" contract `npm_published`
already keeps (`npm_latest` mirrors it exactly).

Verified clean against the live registry: `check_nav_manifest_sync.py
--registry` against the real pin table reports no drift (every pair and
every substrate pin already matches what npm serves as of this release).

Tests: two new registry-gate cases (a nav-less pair, a substrate pin) plus a
direct test of the `npm_latest()` seam, all red before the fix. Three
pre-existing `--registry` tests now inject a `latest=` stub so they stay
hermetic now that the flag also drives the new pin-table walk.

## 0.67.2 — 2026-09-14

0.67.1 gave the nav gate a `--registry` flag and it came back with a list.
This release is the list, emptied — and the flag that named it promoted from
advisory to failing, in the commit that leaves it nothing to say.

### Nineteen pair pins raised to what npm serves

Every one verified with `npm view <pkg> version --prefer-online`, not
remembered:

| pair | was | now | | pair | was | now |
| --- | --- | --- | --- | --- | --- | --- |
| `auth-react` | 0.18.1 | **0.23.0** | | `moderation-react` | 0.1.1 | **0.2.1** |
| `attributes-react` | 0.8.1 | **0.17.0** | | `notifications-react` | 0.11.0 | **0.11.1** |
| `billing-react` | 0.10.0 | **0.10.3** | | `recordings-react` | 0.6.2 | **0.7.0** |
| `calendar-react` | 0.8.1 | **0.8.2** | | `reviews-react` | 0.6.0 | **0.8.3** |
| `categories-react` | 0.9.1 | **0.31.4** | | `search-react` | 0.15.0 | **0.48.1** |
| `cdn-react` | 0.4.1 | **0.5.0** | | `video-react` | 0.2.1 | **0.3.5** |
| `chat-react` | 0.6.1 | **0.19.1** | | `vocabularies-react` | 0.2.1 | **0.5.0** |
| `currencies-react` | 0.3.0 | **0.4.0** | | `workspaces-react` | 0.19.0 | **0.19.1** |
| `forms-react` | 0.3.1 | **0.4.0** | | | | |
| `gdpr-react` | 0.3.0 | **0.4.0** | | | | |
| `listings-react` | 0.14.1 | **0.35.0** | | | | |

Not one nav MIRROR entry changed — every raised pair publishes the same nav
surface it published at the old pin, which is the case the gate was built to
catch, because a pin drifting under an identical entry list is invisible to a
reader diffing this file.

Five of them (`attributes`, `cdn`, `currencies`, `reviews`, `vocabularies`)
publish no nav manifest at all, so the gate walks past them and **nothing was
naming them**. Two were about to be installed below another pair's declared
floor: `chat-react` 0.19.1 peers `@stapel/cdn-react ">=0.5.0"` against a 0.4.1
pin, and `categories-react` 0.31.4 peers `@stapel/attributes-react ">=0.16.6"`
against 0.8.1. A gate that only walks nav-bearing pairs is not a gate over the
pin table, and the pin table is what installs.

### The substrate moves with the pairs

The 0.55.5 lesson, applied before it could bite again:

* **`@stapel/core` 0.22.0 → 0.26.1.** `categories-react` 0.31.4 and
  `search-react` 0.48.1 both peer `">=0.26.0 <1.0.0"`. Raising the pairs and
  leaving core behind is an ERESOLVE at install for any project selecting
  either — the exact shape that broke 0.55.5.
* **`@stapel/shell-react` 0.12.0 → 0.18.1.** Six minors, all additive (the
  package's CHANGELOG carries no "Major Changes" heading): `scrolledChipRow`,
  a `headerSticky` default, `useRouteScrollReset`, the pinned-header seam. All
  three emission floors stay satisfied, so the generated container emits
  exactly what it emitted before.
* **`@stapel/eslint-plugin` ^0.12.1 → ^0.13.3**, in both dev-dep tables, and it
  had to move *with* the shell rather than on its own: 0.13.0 broadened
  `no-hardcoded-theme-mode` to flag a literal `mode`/`themeMode`/`colorMode`
  JSX attribute in ANY source file. The container writes `mode="light"` only
  BELOW the shell's self-theming floor; at 0.18.1 it writes none, so there is
  nothing for the widened rule to report. Pinned the other way round, a
  scaffolded project's own `npm run lint` would have reported the generator.

`tokens-antd` (0.22.0), `tokens` (^0.8.0), `image` (0.4.2), `react-router`
(7.18.3) and `@tanstack/react-query` (5.102.8) were already the versions npm
serves and did not move.

### The stale-pin gate stops being advisory

`continue-on-error` comes off the CI step in the same commit that empties its
backlog, which is the only moment it can come off honestly. A gate with nothing
left to forgive that still cannot fail is a gate reporting drift into a log
nobody reads — and the flag's own comment had said "drop it the run after the
backlog closes" since the day it was written.

From here a stale pin FAILS. That matters most on the daily schedule, which is
the run that fires when a pair raised its version in ANOTHER repo and this one
has no push to notice it with.

### Proof

`check_nav_manifest_sync.py --registry` exit 0 · `check_npm_peer_graph.py` exit
0 ("every pinned `@stapel/*` peer range is satisfied") · `make check` 2185
passed, 15 skipped · CI run
[34850257090](https://github.com/usestapel/stapel-tools/actions/runs/34850257090)
green with `e2e-generated-project` green — a real `npm install` + `vite build`
of a generated project against the new pins, with `e2e_npm_pins` reporting
"every mirrored pin resolves on npm" and no fallback.

## 0.67.1 — 2026-09-14

Unblocks the release train: CI had been red since the 2026-09-12 schedule, so
0.66.0 (IMG001–003) and 0.67.0 (IMG004) were written, merged and never tagged
or published. Two gates were failing, for two unrelated reasons, and neither
was about the image-lint work.

### The nav mirror catches up to profiles-react 0.26.2 — and the gate learns to ask npm

`check_nav_manifest_sync.py` was red on one pair: `profiles-react` published
`profiles.contacts` (the seller's own phone numbers — `ContactsManager`,
mounted at `settings/contacts`) and the scaffold's mirror had five entries
where the pair now has six. Every generated container was missing the screen.
The mirror, its `NAV_ENTRY_MOUNTS` row (all props optional) and the pin
(0.20.0 → 0.26.2, the version npm serves) now match the published pair.

The second half is the gate itself. It was ALSO printing fourteen
`UNPUBLISHED BUMP` lines — its own name for "the checkout is ahead of the pin,
the publish must still be pending, nothing a container mounts differs". It
never checked. All fourteen had shipped weeks earlier: `search-react` pinned
0.15.0 against a published **0.48.1**, thirty-three minors; `categories` 0.9.1
against 0.31.4; `chat` 0.6.1 against 0.19.1. A forgiving branch that cannot
tell a pending publish from a stale pin prints the same patient line either
way, forever.

`--registry` asks npm. A bump the registry ALREADY SERVES is not pending — it
is a stale pin, and it fails, naming the version every generated project
installs instead. The flag is opt-in because `make check` must stay runnable
with no node and no network, and a question that could not be asked must not
become a verdict: `npm_published` returns `None` on a missing `npm`, a dead
network or a registry error, and the benign branch stands. CI runs it with the
flag in `e2e-generated-project` — the job that already has node, already asks
the registry for `check_npm_peer_graph.py`, and is fired by the daily schedule,
which is the only run that happens when the drift arrived from another repo and
this one has no push.

It is `continue-on-error` there, for the reason the `registry` job carries the
same flag: the backlog behind it is real (those fourteen pins, plus the
substrate under them — `@stapel/core` 0.22.0 against a published 0.26.1,
`tokens-antd` 0.17.3 against 0.22.0, `shell-react` 0.12.0 against 0.18.1),
raising it is a fleet wave with its own registry-install proof, and reddening
every PR over a known backlog is how a gate gets deleted. What changed is that
each stale pin is now NAMED on every daily run.

### `@stapel/tokens-antd` 0.17.3 -> 0.22.0, because the profiles pin moved

Raising `profiles-react` to the published 0.26.2 raised a floor underneath it:
that release peers `@stapel/tokens-antd ">=0.20.0"`, and the scaffold's 0.17.3
pin is an ERESOLVE for any generated project that selects profiles. Caught by
`check_npm_peer_graph.py` in the release-gating e2e — the exact shape the
0.55.5 incident put that gate there for, a peer floor raised by a release in
another repo with no commit here to review. 0.22.0's own peers
(`@stapel/core ">=0.20.0 <1.0.0"`, `antd ">=6.0.0 <7"`) hold against the pins
above it, and its `@stapel/tokens` dependency is still the `^0.8.0` range
`PUBLIC_DEV_DEPS` carries.

### CFG003 stops calling a lib's own nested settings block a stale row

`assemble_scaffold`'s four-lib proof was failing its `config-lint` gate on
three keys — `REVEAL_PER_HOUR`, `POLICIES`, `OTP_PROVIDER` — reported as
"declared in CONFIG.MD but read nowhere in the project". They are read by
stapel-profiles itself: they are members of `STAPEL_PROFILES["CONTACTS"]`,
documented under the sub-heading the module gives that nested block.

`parse_config_md` read EVERY level-2 heading as a new owner. A sub-section
heading is not a library name, so `library_owned` was false for every row
under it and CFG003 — whose entire job is to exempt rows a library reads
itself — turned on them. `regenerate_config_md` made the mirror-image mistake:
it kept those rows as hand-authored "project" rows and stopped refreshing them
from the lib at all.

A heading now names an owner only when it IS one (`## stapel-profiles`,
`## project`, or an owner with a qualifier, as in
`## stapel-classified` followed by its namespace). Anything else is a
sub-section OF the owner above it, carried
on the entry as `namespace`, rendered back as a `###` sub-table rather than
flattened into the module's own table, and deduplicated by `(namespace, key)`
so a generic member name inside a nested block cannot shadow another lib's
top-level key. This was never only about profiles: `search`, `webhooks`,
`alerts`, `analytics`, `classified`, `forms`, `notifications`, `categories`
and `billing` all break their registries into prose sections, and every row
under one was mis-attributed the same way.

## 0.67.0 — 2026-09-13

### IMG004 — a declaration older than the base it is installed on

`stapel-image-lint` gains a fourth rule, at **warning** level, and it is the
one that names the failure the base images exist to stop repeating.

A service whose `requirements.txt` says `Django>=5.1,<6.0` on top of a base
image carrying Django 6.0.8 **does not fail**. It downgrades Django inside its
own image, re-resolving the exact closure the shared layer was built to hold,
and ships a service running an older framework than the estate believes it
runs. IMG004 reports that, and the same for a final `FROM python:3.12-slim`
against a Python 3.14 base.

The reason it is worth a rule rather than a note: a stale cap propagates
upward. When a base image is built by resolving against its consumers, one
service's unrevisited declaration becomes the ceiling for all seventeen —
which is how `stapel-images/requirements-base.txt` came to pin Django 5.2.17
on 2026-09-13 after its own first build had resolved 6.0.8.

What the base ships is stated in `image_lint.BASE_PYTHON` / `BASE_DJANGO`
(3.14 / 6.0 today), tracking `stapel-images`; moving the base is two edits.

Warning and not error: lifting a cap is a release of whatever library carries
it, so a service can be correct and still trip this between the base moving
and its own bump landing. `--strict` promotes it, as for the other warnings.

## 0.66.0 — 2026-09-13

### `stapel-image-lint` — IMG001/IMG002/IMG003

A new linter, composed into `stapel-verify` on the `deploy` surface.

The class it closes, measured across two client fleets on 2026-09-13: **17
service Dockerfiles, 17 copies of the same base layer.** Every one started
from a bare upstream image, ran its own `apt-get install`, and resolved the
same Python closure — Django, DRF, drf-spectacular, psycopg's bundled libpq,
confluent-kafka's librdkafka, cryptography — from PyPI. All of it on machines
that were simultaneously serving requests; one fleet's own build script
records the unit cost in passing, as "three minutes into a pip layer".
`stapel-images` builds those layers once on CI; this rule is what keeps a
service from drifting back off them.

- **IMG001** (warning) the final-stage `FROM` is not a stapel base image.
  Warning and not error, deliberately and temporarily: on the day it shipped
  all 17 fleet services tripped it, because the migration is planned and has
  not run. A rule that turns both fleets' pre-commit red before the work it
  asks for is possible is a rule people learn to skim past — the same
  reasoning that keeps DOC001 at warning level while its sweep runs.
  `--strict` promotes it, which is how a fleet that HAS migrated keeps it
  closed before the default flips.
- **IMG002** (error) on a stapel base, but one that cannot satisfy what the
  service's requirements declare — `python-base` under a service that names
  `stapel-recordings` is a build that succeeds and a convert worker that fails
  on the first recording. An error from day one and always safe to be: it only
  looks at Dockerfiles already pointing at the stapel registry, so it cannot
  fire on a project that has not migrated.
- **IMG003** (warning) a stapel base pinned by its moving major tag, or by no
  tag, rather than an immutable `<YYYYMMDD>-<sha>` tag or a `@sha256:` digest.

The need is inferred from the requirements file the Dockerfile installs, or
declared in a `stapel-service.toml` (`[image] base = "media-base"`), which
wins. Only the final stage is graded — a builder stage on a bare upstream
image is the supported pattern for an sdist-only dependency — `FROM <earlier
stage>` is followed back, and `ARG` defaults are substituted (an `ARG` with no
default is reported as unresolvable, never guessed at).

Scope is read off what the Dockerfile *does*, never off a blocklist of base
images: one fleet builds a Java geocoder and two node images next to its
Django ones, and a linter that offers `eclipse-temurin:21-jre` a Python base
has discredited itself on the one line a reader will check.

## 0.65.1 — 2026-09-11

### The fixture schema mirror learns columns 6 and 7

`stapel-fixture-lint`'s VOC001 validates against a local copy of
`stapel-vocabularies/docs/vocabulary-fixture.schema.json`, and that copy had
gone stale at **five** columns — two releases behind the loader that actually
reads these files. So the gate refused rows the stand accepts: `popularity`
(the curated band, stapel-vocabularies 0.2.0) and now `extra` (the source
catalogue's own per-term bag, 0.4.0 — `{"hue": "#1a1a1a"}` on a colour term,
which is what lets a facet draw a swatch).

A gate that refuses valid data is worse than no gate: a client fleet's
catalogue importer emits 78 colour rows that would have failed this lint on
the way to a stand that loads them fine.

- `terms` rows widened to 7 columns, matching the library.
- `sort` and `popularity` accept `null` — unstated, exactly as omitting the
  column is (stapel-vocabularies 0.4.1). An importer crossing `popularity` to
  reach `extra` writes `null` there and never `0`, which would DEMOTE the term
  and erase a band pushed from observed listing counts.

## 0.65.0 — 2026-09-08

**Upgrading from 0.64.1?** This is the next release you can install: 0.64.2
was written but never tagged or published, so everything under its heading
below — the shared `# noqa` grammar's ESC001 family check, and EXP000 itself
— reaches PyPI for the first time here. Read 0.64.2's section as part of this
one.

### R012 — a view that intercepts a refusal the fleet handler owns

stapel-core 0.61.0 made twelve DRF refusal types answer the fleet's error
envelope, and every one of them reaches it through a single seam:
`REST_FRAMEWORK["EXCEPTION_HANDLER"]`. A view that overrides
`handle_exception` and converts one of those types **itself** takes the
refusal away from that seam — no registered key, no `localizable_error`, no
`params`, and a second computation of numbers DRF has already computed.

stapel-cdn 0.20.0 was exactly that. `DescribeMediaView.handle_exception`
converted `Throttled` in the view and answered `int(exc.wait) + 1`, while
DRF's own `Retry-After` on the same response carried `math.ceil(exc.wait)` —
the wait was rounded up twice, so `POST /describe/` told a client to wait one
second longer than the header beside it, and one second longer than the same
refusal reports everywhere else on the fleet. That one file is fixed; nothing
stopped the next one.

**R012** (error, `stapel-lint`) reports a class whose `handle_exception`
override *branches on* a `rest_framework.exceptions` type — in an
`isinstance`/`issubclass` call, an `except` clause, an `if`/conditional test,
a comparison, or a `match` pattern. Every import shape resolves: `from
rest_framework.exceptions import Throttled`, `from rest_framework import
exceptions` → `exceptions.Throttled`, `import rest_framework` →
`rest_framework.exceptions.Throttled`, and `serializers.ValidationError`
(which IS `exceptions.ValidationError` under the name most view code reaches
it by).

**What it must never fire on, and does not: a module converting its OWN
exception type.** stapel-workspaces' `BillingSeamMixin` (`views.py:168`) turns
`entitlements.BillingUnavailable` into a 503 for every method of the view, and
that is correct — nothing else in the process knows that type, so nothing else
can answer it. The rule only ever resolves names that reach
`rest_framework.exceptions`, so the legitimate case is not a suppression, it
is simply not a finding.

Not routed by layer: `handle_exception` is overridden on a view as often as on
a mixin in `mixins.py`/`base.py`, and a rule that read only `views.py` would go
blind the first time a module extracts the mixin.

Escapes: `# noqa: R012` on the reported line (the shared grammar; registered in
`stapel_tools.escape.RULE_REGISTRY`, so `ESC001`/`ESC002` police it like every
other id), and the method-scoped `# stapel: owns-refusal` for a view that
genuinely owns a DRF refusal — write the reason next to it, the same shape
AUTHZ007's `# stapel: strict-authenticator` uses.

Does **not** catch: `django.http.Http404` or `django.core.exceptions.
PermissionDenied`, which DRF's handler also owns — deliberately out of scope,
so the rule's subject stays one namespace a reader can check; a refusal
intercepted in `dispatch()` or a middleware rather than in `handle_exception`;
and a handler wrapper configured in settings (that half is
`stapel_core.error_envelope.W001`, stapel-core 0.61.1, which reads the running
deployment's effective `EXCEPTION_HANDLER` from inside the process).

**Fleet sweep before release:** every repo of the workspace —
one hit, in a consumer's vendored copy of `stapel-cdn/views.py`, a snapshot
of stapel-cdn taken before 0.20.0 that still carries the defect verbatim.
Zero defects in the live trees, and the one legitimate case
(stapel-workspaces) correctly silent.

### The minimal-project template wires the exception handler

`_minimal_templates.py` emitted `REST_FRAMEWORK = {"DEFAULT_SCHEMA_CLASS":
...}` — a dict that REPLACES core's, dropping `EXCEPTION_HANDLER` with it. So
`stapel-create-project` (minimal preset) produced a project whose every
authentication, permission, routing and throttle refusal answered outside the
fleet envelope, and which warns `stapel_core.error_envelope.W001` on its first
`manage.py check`. The template now carries the key, with the reason next to
it. `stapel-example-minimal/config/settings.py:142` is the project generated
from the old template and still has the hole.

### The generated pre-push hook's empty-list behaviour is now pinned by a test

No behaviour change — a decision made explicit. EXP000 (0.64.2, below) made
`stapel-exposure-lint` exit non-zero on a zero-name list whenever `$CI` or
`$GITHUB_ACTIONS` is set, and the generated `.githooks/pre-push` inherits that
contract verbatim: it passes neither `--allow-empty` nor `--require-names`.
The scaffold tests that exercise the hook's *worktree* rule were pointing
`STAPEL_PRIVATE_NAMES_FILE` at an absent path — a way of keeping the owner's
real list out of a test that predates EXP000, and that on a runner made the
gate fail those tests for a reason they are not about. They now write a
one-name list of their own, and the unconfigured state is judged where it
belongs, in `TestPrePushGateWithNoNamesConfigured`: no list on a developer
machine lets the push through, no list under `CI=true` refuses it with EXP000.

The hook was not taught to ignore `$CI`. It is the last gate before a private
name leaves a machine, and no generated workflow enables it (`setup-hooks.sh`
is run by a person, and no generated CI job pushes), so an automated context
reaching it is unexpected — exactly where "this gate verified nothing" must
not read as a pass. A hook that smothered EXP000 now fails the new test.

### Two client names left the tree

The owner's private-names list grew by two client products, and this repo's own
EXP001 gate then reported 151 findings in 28 tracked files: incident prose in
docstrings and this changelog, two lint messages (FED005 and NGX003), a `--probe
--cookie-name` example in the README, and test fixtures named after the stands
they were copied from. Every one is reworded, not suppressed — no `# noqa:
EXP001`, no exception entry, no `--allow-empty`. The sentences keep saying what
happened and on what shape ("a client stand", "a client backend", "a meeting
app"); the fixtures keep their bytes and answer to neutral names
(`INCIDENT_*`/`STAND_BROKEN`). History is untouched: the names are already in
published wheels, and this stops the next one, not the last.

## 0.64.2 — 2026-09-07 — never released

No `v0.64.2` tag was ever cut and no 0.64.2 wheel exists on PyPI; the version
went from 0.64.1 straight to 0.65.0. The section is kept as written because
these are real changes with real reasons — they simply ship in 0.65.0, and
`pip install stapel-tools==0.64.2` will not find anything.

### ESC001 no longer flags a foreign linter's own `# noqa` id

A client fleet's CI (`svc-agent/apps/agent/feature_descent.py:1105`) got a
false positive: `# noqa: BLE001` — ruff's blind-except code — was reported
as `'# noqa: BLE001' names a rule id no linter in this stapel-tools version
knows`. `# noqa` is a grammar stapel-tools shares with ruff, flake8 and
pyflakes; their ids (`BLE001`, `E501`, `F401`, `PLR0913`, `ANN401`, `SIM108`,
...) are never ours to judge, but several of them happen to match
`escape_lint._ID_RE`'s shape (letters, then three digits) exactly as well as
a real stapel id does — shape alone was never enough to tell them apart.

`check_inert` (ESC001) now also checks rule FAMILY: an unknown id is only
flagged when its alphabetic prefix (`escape_lint._rule_family`) is one of
the families `stapel_tools.escape.RULE_REGISTRY` actually registers
(`_STAPEL_FAMILIES`, derived from the registry itself — never hand-listed).
An id whose family we don't own at all (`BLE001`) is silently ignored; an
id inside one of our families that the registry still doesn't recognise
(`SUR999`) is still exactly the inert-escape case ESC001 exists to catch. A
marker mixing both (`# noqa: BLE001, SUR002`) is judged only on the id(s)
that are ours. ESC002 (stale escape) was never affected — it already only
ever considers ids the registry marks noqa-aware.

### EXP000 — a gate fed zero private names now fails closed in CI

Every OSS repository's `stapel-exposure-lint` step ran with
`STAPEL_PRIVATE_NAMES` unset (the workflow secret was never created), and
that step's own shell script short-circuited: `if [ -z
"$STAPEL_PRIVATE_NAMES" ]; then echo a warning; exit 0; fi` — the linter was
never even invoked. Every push, every repo, forever green, verifying
nothing. The linter itself had the identical shape one layer down:
`load_private_names()` returning `None` (no file) already produced a note
and zero findings, and a **present-but-empty** list file did the same
silently, with no note at all — `lint_project`/`lint_pushed` only checked
`names is None`, not `not names`.

`stapel_tools/exposure_lint.py` now treats "resolved to zero names" as one
condition, checked in one place:

* `lint_project`/`lint_pushed` fire the same note — `checked 0 private
  names (STAPEL_PRIVATE_NAMES unset) — nothing verified` — whether the list
  file is absent or present-and-empty, where before only the absent case
  was noted.
* The CLI adds **EXP000**: when the resolved list is empty, `main()` now
  exits non-zero by default whenever `CI=true` or `GITHUB_ACTIONS=true` is
  set, reporting `no private names configured — the gate verified nothing`.
  Locally (neither var set) it still exits 0 with the warning, so a
  developer without the owner's list is not blocked from using the rest of
  the tool.
* `--require-names` forces the CI behaviour even outside CI; `--allow-empty`
  is the explicit, visible opt-out of the CI default — never the default
  itself.

`.github/workflows/ci.yml` and `.github/workflows/publish.yml` drop the
shell-level `exit 0` short-circuit and instead always invoke
`stapel-exposure-lint . --require-names`, so the Python gate — not a bash
`if` — is what decides. **This turns the `test` job's exposure-lint step
red on every run until the `STAPEL_PRIVATE_NAMES` repository secret is set
— intended:** a red gate that says exactly why is the fix; the green tick
it replaces was never earned.

(The task that filed this named a `registry` job as the one running
exposure-lint; the actual step lives in the `test` job of both workflow
files. `registry` is a same-file job that runs `stapel-registry-check`, an
unrelated tag/PyPI-release gate — left untouched.)

## 0.64.1 — 2026-09-07

### The generated `DATA_OWNERS` map is read from the seams stapel-gdpr reads

stapel-gdpr 0.5.4 added `stapel_gdpr.declarations` and two checks —
`gdpr.E009` (the host names a data owner no installed library declares) and
`gdpr.E010` (a library declares an owner the host never lists) — written for
a fleet deployment found listing `profiles` and `cdn`, app labels no library
has ever answered to (the owners are `profile` and `media`), and omitting
`video` and `agent` outright. The two typo'd names were inferred *remote*,
waited out `OWNER_TIMEOUT_HOURS` and timed out; the omitted two got no
receipt slot at all, so the request had nothing left to wait for and reported
itself complete. Every erasure in that deployment was wrong the same way for
months, and only an external audit ever said so.

`stapel_tools/_gdpr_owners.py` derives the map a generated project boots
with, so it is graded by exactly those checks — and it kept a reader of its
own. It now reads the same three seams, in stapel-gdpr's order of authority,
and takes the seam *vocabulary* (which submodules carry a declaration, under
which constant names, in which order of specificity) from
`stapel_gdpr.declarations` itself when stapel-gdpr is installed, falling back
to a copy pinned at the 0.5.4 floor when it is not (a project that selected
no gdpr host, where no map is emitted anyway).

Three concrete gaps closed, each of them a finding the generator would have
emitted into the project it generated:

* **`register_gdpr_owner` was not read at all.** The canonical seam — the one
  `stapel_gdpr.declarations` reads first — was invisible here, so a library
  that declares itself only in `AppConfig.ready()` was left out of the map:
  `gdpr.E010`, a store nothing is ever asked to erase.
* **The static constants were gated on the erasure consume-contract.** This
  reader demanded `schemas/consumes/gdpr.erasure.requested.json` before
  reading `OWNER`/`SUBJECT_TYPES`; stapel-gdpr reads them off the installed
  package regardless. A library carrying the constants without that file kept
  its name (from its provider) and silently lost its real subject types:
  `gdpr.W012`, subjects the owner can erase and the host never asks about.
* **A provider's `subject_types` were discarded**, and the constant-name
  precedence was reversed (`OWNER` before `GDPR_OWNER`, where stapel-gdpr
  orders `GDPR_OWNER` first) — a library declaring both would have been named
  one way by the generator and another by the check that grades it.

Seams are merged the way stapel-gdpr merges them: the first sighting names
the owner and its seam, subject types fill in from whichever sighting carries
them. Three sightings of one owner is the normal shape of a modern library,
not a conflict. New `read_owner_declarations()` (plural) returns every owner
a library declares, because a library whose provider `section` and `OWNER`
constant disagree really does declare two, and listing one of them is
`gdpr.E010`. `OwnerDeclaration.via` now carries stapel-gdpr's own seam labels
(`register_gdpr_owner` / `GDPRProvider.section` / `module constant`) rather
than this package's private names, and the derivation table prints them.

**The parity gate.** `TestTheLibrariesGradeTheGeneratedInventory` generates a
project for the fleet-like selection, boots it, and runs stapel-gdpr's own
`check_data_owner_names` over the map the generator emitted: no `gdpr.E009`,
no `gdpr.E010`, and the emitted names are exactly the set the installed
libraries declare. Its twin re-runs the same check with the shape the fleet
actually deployed (`["auth", "profiles"]`) and asserts it still produces
`gdpr.E009` (`"profiles" -> "profile"`) and `gdpr.E010` — a parity assertion
whose check does not fire is a parity assertion that proves nothing. Fixtures
and goldens across the suite that hand-supplied `DATA_OWNERS` moved off the
app labels to the names the libraries declare.

Floor raised: `stapel-gdpr>=0.5.4` in the `test` extra, the version that
carries `stapel_gdpr.declarations` and the two check ids.

### `stapel-api-lint` rule 4 gains a direction — an added credential is not a break

`classify_schema_diff` compared an operation's `security` list for plain
equality. But the entries of that list are ALTERNATIVES (OR-ed), so the
change has a direction, exactly as rule 2 already has one for a
required-status flip:

* an alternative **removed** breaks — a caller holding that credential is now
  refused;
* an alternative **added** is additive — one more way in, none taken away.

stapel-gdpr 0.5.5 is the case that surfaced it. Closing an account revokes
the session that made the call, so the grace-period status and cancel
endpoints grew an *alternative* credential beside the cookie (an
`X-Closure-Token` header): `JWTCookieAuth` -> `anonymous | JWTCookieAuth`.
Nothing that worked stopped working, and api-lint reported two breaking
changes with the API001/API002 remedy — a v2 mounted beside the frozen v1 and
an `UPGRADE.json` codemod record — for a strict widening. A gate that demands
a version story for a widening is a gate that gets routed around, and the
narrowings then go through with it.

The finding now reads "auth contract narrowed" and names the alternative a
caller can no longer satisfy. Still breaking, and tested in both directions:
swapping the scheme (cookie -> bearer), dropping one of two alternatives,
dropping anonymous access, and adding a second AND-ed scheme *inside* an
alternative (which widens the entry and therefore narrows the alternative).
Verified against `stapel-gdpr` v0.5.4 -> v0.5.5: two API001 findings plus
API002 before, clean after, with the SIB/SWAP/SUR baseline unchanged.

## 0.64.0 — 2026-09-07

### A shared `# noqa` grammar, and `stapel-escape-lint` (ESC001/ESC002) — an escape that suppresses nothing

A client fleet, 2026-09-07: a host (`svc-agent`) carried `# noqa: SUR002` on a
`permission_classes` line for two years. `stapel-surface-lint` has never
read a noqa comment at all — the marker suppressed nothing, and nothing
noticed, because every OTHER linter in this package that reads `# noqa`
carried its own hand-rolled reimplementation of the same dozen lines of
string-splitting, each with small drift (case folding, comma-vs-first-token
matching, blanket handling). A marker naming a rule outside whatever set a
given file happened to check was never a parse error — it was silently
inert, indistinguishable from one that worked.

**One shared grammar.** `stapel_tools.escape` is now the single
implementation of `# noqa` parsing — `parse_noqa`/`is_suppressed`/
`line_suppressed`/`any_line_suppressed` — and every linter that reads noqa
comments calls into it: `stapel-lint` (R-codes), `stapel-authz-lint`,
`stapel-sibling-lint`, `stapel-config-lint`, `stapel-migration-lint`,
`stapel-swap-lint`, `stapel-doc-lint`, `stapel-url-lint`,
`stapel-nginx-cache-lint`, `stapel-env-address-lint`,
`stapel-frontend-delivery-lint` (via nginx-cache-lint's shared helper) and
`stapel-shell-python-lint` no longer keep a private copy. A handful of
family-specific SECOND escapes are untouched (AUTHZ007's `# stapel:
strict-authenticator`, env-address-lint's `# stapel: env-address-ok`,
CFG007's rule that only a NAMED noqa counts) — this is only the common
`# noqa: RULE[, RULE ...]` grammar underneath.

**`stapel-surface-lint` now honours it.** SUR001-SUR003 read `# noqa: SUR00N`
on the reported line for the first time; SUR004 reports against a
`package.json`, which has no comment token, and is documented as such.

**`stapel-escape-lint` (new) — ESC001/ESC002.** `stapel_tools.escape.
RULE_REGISTRY` is the fleet's own table of every rule id this version ships,
which linter owns it, and whether that linter's code actually reads a noqa
marker on its construct (most of ADO/API/IDX/PO/EXP do not; several
rules inside otherwise-noqa-aware families don't either — CFG002-CFG005,
MIG001-MIG003/MIG005, SIB006, SUR004).

* ESC001 (error) — a `# noqa: <RULE>` naming a rule id no linter in this
  version knows at all, or a real rule id whose linter never reads noqa on
  that construct — either way, "this marker suppresses nothing".
* ESC002 (warning) — a `# noqa: <RULE>` naming a noqa-aware rule that did
  NOT fire on that exact line this run (a stale escape): the arsenal is
  re-run with the shared grammar disabled (`escape_lint.collect_raw_findings`,
  swapping `escape.parse_noqa` for a no-op) so a finding a marker would
  otherwise have hidden becomes visible, then diffed against every marker
  found.

Composed into `stapel-verify` LAST — ESC002 needs every other composed
linter's raw, pre-suppression findings, so its callable closes over the rest
of the composition and only re-runs the linters this project's profile
actually ran in `stapel` mode. The standalone `stapel-escape-lint` CLI runs
ESC001 only (no arsenal to cross-check against) and says so in a note.

Tests: a client fleet's svc-agent shape reproduced as a fixture
(`test_client_fleet_svc_agent_incident_fixture_reproduces_the_two_year_no_op` —
confirms SUR002 fires without the marker and is genuinely suppressed with
it), an unknown rule id and a known-non-noqa-aware rule id both flagged
ESC001, a stale marker flagged ESC002 and a genuinely-suppressing marker
left quiet, plus unit coverage of the shared grammar itself
(`tests/test_escape.py`) and the audit (`tests/test_escape_lint.py`).

## 0.63.1 — 2026-09-07

### CONFIG.MD manifest — a third source: `settings`

`config_manifest.parse_config_md` only ever admitted `source = env` or
`source = vault`. stapel-agent's `CONFIG.MD` declares `EMBEDDING_PRICES` (a
per-model rate card — a declared constant, not a secret) as `source =
settings`, on the grounds that a claim about money belongs in settings.py
where a reviewer sees it diffed, not folded into an env file. The parser
rejected it outright, which is why
`TestInstalledAppsOrderSecondWave::test_apps_emitted_in_registry_order_not_request_order`
went red the moment it aggregated stapel-agent's real `CONFIG.MD`.

`settings` is now a legal source — but only for a key that is not itself a
secret/credential. A key is refused under `settings` when its name reads as
one (`_looks_secret`: any underscore-separated word in `{SECRET, PASSWORD,
PASSWD, CREDENTIAL, CREDENTIALS, TOKEN, KEY, APIKEY, PRIVATE, CERT,
CERTIFICATE}`) or when an optional `Secret` column marks the row `secret =
true` explicitly — either way `ConfigManifestError` names the row and says
to declare it `vault` (or `env` if genuinely non-sensitive) instead. `env`
and `vault` semantics are unchanged; a secret-looking key stays legal under
either, exactly as before.

`ConfigEntry` gains a `secret: bool` field (parsed from the optional `Secret`
column, default `False`) and an `is_secret` property (`secret or
_looks_secret(key)`).

## 0.63.0 — 2026-09-07

### AUTHZ007 — the authenticator that answers 401 for the permission layer

Every other rule in this family is about a check that is missing. This one is
about a check that happens too early and too widely, and it is the first
`stapel-verify` rule paid for by a CLIENT deployment rather than by a fleet
library.

A client backend, MR !16. `accounts/auth.py` was the deployment's only
`REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]` entry:

```python
def authenticate(self, request):
    token = get_request_token(request)          # the httponly stapel_jwt cookie FIRST
    if token is None:
        return None
    payload = decode_token(token, expected_type="access")   # raises on expired/invalid
    ...
```

DRF runs a default authenticator on **every** request, before permissions.
`GET /auth/api/v1/token/refresh/` is `AllowAny` — its whole job is to be
reachable with a dead access token — so a raising authenticator answered 401
before stapel-auth's view could read the refresh cookie. The one call that
repairs an expired session was the one call an expired session could not make.

And the window is guaranteed, not rare: the browser keeps sending the access
cookie for seconds after the token inside it dies, because the cookie's
`Max-Age` is counted from when the BROWSER received it and the token's `exp`
from when the SERVER minted it. In the logged incident (sandbox, 2026-09-06
20:34:09 UTC) the QR login minted at 19:34:08 and the desktop received the
`Set-Cookie` at 19:34:12 — a four-second gap; refresh 401'd at 20:34:09 and
20:34:10 (x3), and answered 200 at 20:34:12, the moment the browser dropped the
cookie. Every continuously signed-in user was thrown to the login screen once
an hour and let back in three seconds later, and only got out because the
credential rotted.

**The contract, stated so it can be detected:** an authenticator returns `None`
for a credential it cannot use. DRF's own convention leaves room for both
answers — `None` for no credential of this kind, a raise for one that is
present and invalid — and that room is safe for an `Authorization` header,
which a caller attaches deliberately. It is not safe for a **cookie**, which
the browser attaches to every request whether the caller meant to assert
anything or not, and it is never safe for a class in the **default** list,
which runs on views its author has never seen. stapel-core's own
`JWTCookieAuthentication` returns `None` — "no opinion, ask the next
authenticator, then ask the permissions" — on a blacklisted, expired or invalid
token; that is the contract this rule enforces, and it is why departing from it
broke views the class had never heard of. Nothing is loosened by returning `None`: an unusable token granted
nothing either way, and a protected view still answers 401 through
`IsAuthenticated` plus `authenticate_header()` instead of through an exception.

Three conditions, all required:

1. **The class is the fleet-wide default** — named in
   `REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]`, in any of the three
   shapes the fleet writes it (the literal `REST_FRAMEWORK` dict, a layered
   `REST_FRAMEWORK[...] = [...]`, a bare `DEFAULT_AUTHENTICATION_CLASSES`), as
   a dotted string or as the class itself (DRF's `perform_import` takes both).
   A per-view `authentication_classes` is deliberately not read: it is scoped
   to views whose permissions the same author wrote.
2. **The HOST owns it.** A `stapel_*` or vendor (`rest_framework*`, `django`,
   `knox`, `allauth`, …) dotted path never enters the index, so the class that
   *defines* the contract is never scanned against it — and neither is a
   same-named class the host happens to also carry.
3. **`authenticate()` ends the request** — a `raise` of
   `AuthenticationFailed`/`NotAuthenticated`/`PermissionDenied`/simplejwt's
   `InvalidToken`/`TokenError`, or a call to a same-module helper that raises
   one and is not caught. That hop is the whole point: the shipped defect had
   NO literal raise on the expired-token path. It called `decode_token()`, a
   module-level function that raises and is perfectly good for its direct
   callers.

**What silences it is the catch, because that is what the fix was.** MR !16
kept `decode_token()` raising and wrapped the call: `try/except
AuthenticationFailed` → log the reason → `return None`. A rule that read that
as "calls something that raises" would have called the repair the defect, which
is how a security linter gets switched off. A handler that re-raises is not a
guard, and `except User.DoesNotExist` around it guards nothing this rule is
about. For an authenticator that is *meant* to be a verdict there is a
class-scoped allow-list marker — `# stapel: strict-authenticator`, with the
reason next to it — beside the usual `# noqa: AUTHZ007`.

**A runtime half, because the static half has a floor.** No rule in this family
resolves a base class, so an inherited `authenticate()` and a raise out of an
imported helper are both invisible. `stapel-authz-lint --probe` hands every
configured authenticator a request carrying a garbage `stapel_jwt` cookie
(`--cookie-name` for a deployment that renamed it) and asserts `authenticate()`
returns `None`. Four outcomes, two of which fail: `ok`; `raised` (AUTHZ007
observed rather than inferred); `returned` — authenticated *somebody* off a
garbage token, worse than the rule it was written for; and `inconclusive` (the
class would not build, or blew up on something that is not an authentication
verdict), which is never counted as a pass and never as a failure. It is
opt-in, needs `DJANGO_SETTINGS_MODULE`, and is **not** composed into
`stapel-verify` — that gate is static and boots nothing.

**Inversion control**, run against the real client tree at both commits:

| tree | AUTHZ007 | exit |
| --- | --- | --- |
| `0365f73^` (pre-fix) | `accounts/auth.py:116` (the helper hop), `:125` (the literal raise) — 2 errors | 1 |
| `0365f73` (MR !16) | none | 0 |

**Fleet sweep** — every `stapel-*` repo, both client backends, `marketplace-backend`,
both storefronts and `studio-slice`: **zero** hits; the fleet's libraries all go
through core's own authenticator. The two hits are that client's working branch,
which still carries the defect (MR !16 is not merged into it) — found by
pointing the new rule at the tree that paid for it, not by inspection.

28 new tests: the pre-fix/post-fix pair as a project-level control, the
must-not-fire cases (the fleet class that defines the contract, a vendor class,
an undeclared authenticator, a same-named class in another app, an inherited
`authenticate`), the near-misses (a handler that re-raises, an `except` that
catches something else, a settings path that resolves to no file), and the
probe's four outcomes plus its two CLI exits — and one that runs the whole
thing through `stapel-verify`, because AUTHZ007 is the only rule here whose
evidence lives in another file and it only fires if the project index is built
on the way in.

## 0.62.3 — 2026-09-06

### `@stapel/tokens-antd` 0.11.0 vs `@stapel/workspaces-react` 0.19.1's own floor

`check_npm_peer_graph.py` had been red on `main` for days (found while
getting 0.62.2's tag through the release-gating CI, not by a dedicated
audit): `@stapel/workspaces-react@0.19.1` peers `@stapel/tokens-antd@">=
0.16.0"`, and `FRONTEND_REACT_ANTD_DEPS` still pinned `0.11.0` — the floor
from before workspaces raised its own, in another repo, with no commit
here. `npm view @stapel/tokens-antd version` -> `0.17.3`; its own peer
range (`antd ">=6.0.0 <7"`) still holds against this scaffold's `antd`
pin. `@stapel/tokens` moves with it, `^0.6.0` -> `^0.8.0` (both the
storefront's `PUBLIC_DEV_DEPS` and the monolith frontend's own
`PACKAGE_JSON`), because 0.17.3 depends on `^0.8.0` directly and a
container pinning an older range installs two copies of the token
vocabulary side by side.

## 0.62.2 — 2026-09-06

### The storefront's Vite dev proxy forgot stapel-video has a websocket

`npm run dev` in front of a live backend proxies each installed module's
`api`/`swagger`/`schema.json`/`admin` sub-surfaces — but stapel-video's own
socket (`/ws/video`) and its LiveKit signalling channel (`/rtc`) live
outside that pattern entirely, and neither `vite.config.ts` nor
`reserved-paths.json` ever generated them. A real storefront had both
hand-added to `reserved-paths.json` only — `vite.config.ts` never learned
about them, so the SPA fallback silently swallowed both in dev (production
is unaffected; the fleet's own nginx is the boundary there).

`reserved_paths._MODULE_EXTRA_SURFACES` is the one declaration now: a
module registers its own websocket prefix(es) and any other upstream path
with no module-prefix relationship (LiveKit's `/rtc`, mounted at the fleet
root by its own protocol) alongside the generic sub-surfaces, and both
`reserved-paths.json` (via `reserved_prefixes_for`) and the Vite proxy (via
the new `proxy_targets_for`, which additionally carries the `ws`/`exact`
flags a flat prefix array cannot) read off it — one place to add a module's
websocket surface from here on, not two that can drift apart again. A
`--surface public` storefront that installs `video` now proxies
`/video/api`, `/video/swagger`, `/video/schema.json`, `/video/admin`,
`/ws/video` (`ws: true`) and `/rtc` (`ws: true`, no trailing slash — a
single endpoint, not a subtree); a storefront without `video` carries none
of it.

## 0.62.1 — 2026-09-02

### catalog_fixtures: a vocabulary term row may carry an explicit sort rank

The contract said row order is canonical `(level index, code)` — VOC004,
reviewability — while the vocabularies loader turns row order into
`Term.sort`. Two rules, one channel: every picker on every stand was doomed
to code-alphabetical order («0.1 МБ» first, «10 ГБ» before «2 ГБ» on a live
RAM picker), and any importer that fixed the order broke the review gate.
The term row grows an optional 5th column — an integer sort rank within the
level — so review order and display order stop fighting: VOC004 stands
untouched, stapel-vocabularies >= 0.1.4 prefers the rank over row order,
4-column rows keep the historical behavior byte-for-byte.

## [0.62.0] — 2026-09-02

### Added

- **Three published pairs the registry could not see: `@stapel/geo-react`
  0.6.0, `@stapel/moderation-react` 0.1.1, `@stapel/currencies-react`
  0.3.0.** All three backends had been selectable since their modules landed
  (`STAPEL_LIBS`), so `--modules geo` scaffolded a backend and a frontend that
  could not reach it — and two storefront presets carried hand-written
  `pending` lines saying exactly that. Versions come from `npm view`, never a
  typed number.

  - **moderation** brings a four-entry nav mirror and its four
    `NAV_ENTRY_MOUNTS` rows: `moderation.policy` (the one PUBLIC entry — a DSA
    disclosure a signed-out visitor may read), `account.appeals` under the
    container's `account.root`, and `admin.moderation` /
    `admin.moderation-appeals` under `admin.root` (so the console screens
    arrive inside the container's own staff gate). All four `/default`
    components take zero required props — read off the pair's own
    `PolicyDisclosurePaneProps` / `AppealPanelProps` / `ModerationQueueProps` /
    `AppealsQueueProps`, not assumed — so each mounts directly. The pair stays
    provider-only otherwise: its screens are ROUTES, and a second bare copy on
    the module panel would be the same screen twice.
  - **geo** and **currencies** publish no nav surface (geo ships no manifest,
    currencies ships an empty one) and mount no default component: both are a
    FIELD drawn inside somebody else's form, the way cdn's uploader and
    vocabularies' term select are.

- **`base_url` in `FRONTEND_REACT_LIBS` — a `baseUrl` that ends at the module
  MOUNT.** `@stapel/geo-react` spells `MAP_CONFIG_PATH = "api/v1/map/config"`
  in its own api layer (the other four paths are handed to it by that call's
  `endpoints` table) and `@stapel/currencies-react` spells
  `CURRENCIES_LIST_PATH = "api/v1/"`. The registry's uniform `/<key>/api/v1/`
  would have sent every read to `/geo/api/v1/api/v1/map/config` — a 404 behind
  a screen that looks perfectly wired. The shape is now a registry fact the
  departing pair declares, read by both containers' emitters through
  `pair_base_url`, never a branch.

- **The phone dock, the badge channel and the site seam are wired,
  statically, from the manifests** (`@stapel/shell-react` pin 0.9.0 → 0.12.0,
  `@stapel/core` 0.20.0 → 0.22.0):

  - `phoneChrome="dock"` on the storefront's `<PublicShell/>`. A storefront's
    phone traffic is the majority of it and a hamburger is a menu a thumb has
    to go looking for; the dock puts the destinations on screen, with a sticky
    single-row header keeping search and account beside them.
  - `navBadges` — the runtime channel over the static nav manifest, declared
    in a new `NAV_BADGE_SOURCES` table keyed by the nav id the manifest
    already gave the entry. One source today
    (`notifications.feed` ← `useUnreadCount()`), and only when the container
    actually mounts that destination. The hook is session-gated inside its own
    pair, so it is safe on a shell an anonymous visitor sees. Emitted into
    both containers; the monolith grows the local `AppChrome` component for a
    badge the same way it already had one for the staff fact.
  - `<SiteProvider/>` above everything that renders, gated on the auth pair
    that serves `GET <auth-base>site/`. `<PublicShell/>` has read its brand and
    its legal footer off core's site seam since shell 0.9.0 and the container
    provided nothing for it to read, so the brand slot resolved from `null` on
    every storefront the scaffold has ever written. The fallback names no
    brand it cannot know.
  - The theme control needs no emission (it is ON by default from shell
    0.10.0) — what the new `FRONTEND_SHELL_THEME_CONTROL_FLOOR` decides is that
    the container stops pinning `mode`, because a pinned mode is a switch that
    cannot switch anything.

  Each floor is MEASURED off the published `.d.ts` of the release that
  introduced it (`themeControl` absent in 0.9.0 / present in 0.10.0;
  `phoneChrome` and `navBadges` absent in 0.10.0 / present in 0.11.0), so a pin
  that ever moves back degrades the emission instead of emitting a prop the
  installed shell does not have.

- **The listing composer's last two named gaps are wired.**
  `COMPOSITE_PAGES` gains `optional` members beside its required ones:
  `geo` fills `locationPicker` and `currencies` fills `renderCurrencyPicker`.
  The location adapter is emitted as a HOISTED component, because
  `locationPicker` is a `ComponentType` and an inline arrow is a new identity
  on every render — the map would close under the person's finger the first
  time the draft autosaved. Without geo the page keeps the notice naming the
  gap; without currencies the price field states the deployment's currency,
  which is the pair's own designed degradation, so there is no notice for that
  one. `ListingComposePage.tsx` is assembled rather than templated: a
  container with geo must not go on importing the `Alert` and the `useT` only
  the notice used, and `noUnusedLocals` makes a leftover import a failed
  build.

### Fixed

- **A generated monolith that selected any of six pairs did not typecheck.**
  `NAV_ENTRY_MOUNTS` decides how a nav entry is mounted, and exactly one of the
  two containers read it: the public storefront ran the table through
  `public_mount_plan`, the monolith mounted `<{Component} />` bare. Measured,
  not remembered — `tsc -b` over a container with every selectable pair
  reported nine `TS2741 Property '<x>' is missing` errors
  (`InviteAcceptPage.token`, `ListingDetailPane.id`,
  `ListingComposerPage.features`, `SharedRecordingView.linkToken`,
  `PublicProfilePage.userId`, `RecordingDetailPane.recordingId`,
  `PushSettingsPane.getToken`, `FormBuilderPane.formId`,
  `ResponsesPane.formId`), every one already answered by a row that renderer
  never read. The new `monolith_mount_plan` closes it: route-parameter
  wrappers, the named placeholder for a prop no container can mint, and the
  cross-pair composer — the same machinery, one table, two containers. The
  same container now typechecks, builds and emits nine wrapper pages.

- **The monolith never registered the shell's own i18n catalogue.** The
  storefront has called `registerShellI18n` since it was written; the monolith
  did not, so "Open menu", the admin section's staff-only reason and — from
  shell 0.10.0 — the four `shell.theme.*` labels of the switch at the foot of
  the Sider rendered as raw keys on a surface every route shares. It also now
  registers the container's own copy, which the mount pass's placeholder
  needs.

- **`<Alert message=…>` in eight generated files.** The prop is deprecated in
  antd 6 (pinned 6.6.2) and the repo's own `stapel/antd-alert-title` rule says
  so; a prop a major stops reading fails silently, on the one component whose
  entire job is to be read. `eslint` over a generated storefront went from 15
  errors to 7.

### Changed

- **Six registry pins caught up with npm**: calendar 0.8.0 → 0.8.1,
  categories 0.5.1 → 0.9.1, listings 0.9.1 → 0.14.1, search 0.9.1 → 0.15.0,
  attributes 0.5.0 → 0.8.1, vocabularies 0.1.0 → 0.2.1. Four of them had
  drifted far enough that `check_nav_manifest_sync.py` was RED on `main`
  before this wave. The re-mirrored entries carry the new `shortLabelKey`
  field listings and search now publish — the short label the phone dock
  draws, and the reason `@stapel/core` moves to 0.22.0 (the field is absent
  from 0.20.0's and 0.21.0's `dist/nav.d.ts` and present in 0.22.0's, so an
  older core turns it into an excess-property error at build time).

- **`shop` and `classified` install what their `pending` lines named.** shop
  gains currencies; classified gains geo, moderation and currencies. Both
  presets' `pending` maps are now empty, and a new test refuses a `pending`
  entry for a pair that IS registered — a stale reason on a CLI report and in
  a generated README tells a reader a screen is missing that is right there.

- **`check_nav_manifest_sync.py` tells an unpublished bump apart from
  drift.** The registry pins what npm SERVES (a pin npm does not serve is a
  404 on `npm install` for every generated project), so between a workspace
  bump and its publish the sibling checkout is not a valid stand-in for the
  registry. A checkout strictly AHEAD of the pin whose entries are
  byte-identical is now an `UNPUBLISHED BUMP` line printed on every run,
  exit 0. Everything else — a checkout behind the pin, or any difference in
  the entries at all — still fails: then the two sides disagree about what a
  container mounts and only a person can say which is right.

### Known, unclosed

- A generated monolith's `eslint.config.js` configures no TypeScript parser
  and no `dist` ignore, so `npx eslint .` reports a parse error for every
  source file (8 files on a two-pair project). The storefront's generator
  (`render_public_eslint_config_js`) has both; the monolith's constant does
  not, and CI lints neither. Left because the fix also moves the generated
  `devDependencies` table.
- A generated storefront's `/admin/*` routes collide with the backend's
  reserved `/admin` prefix — 6 of the 7 lint errors that remain after the
  `<Alert>` rename, and they predate this wave (five of them are auth's). The
  container root's path is a fleet-wide decision, not a scaffold patch.

## [0.61.1] — 2026-09-01

### Fixed

- **The scaffold pinned `@stapel/tokens-antd` 0.8.1 against a peer floor of
  `>=0.11.0`, so a generated project that selects calendar fails `npm install`
  with ERESOLVE.** `@stapel/calendar-react` 0.8.1 raised that floor in another
  repository, which is a change no commit here can see — the drift class this
  repo's `check_npm_peer_graph.py` exists for. The pin is now `0.11.0`
  (`npm view @stapel/tokens-antd version`, 2026-09-01), and the gate is green.

  This is also why **0.61.0 is a tag with no PyPI release**: the same gate is
  release-gating in `publish.yml`, and it stopped that publish at the e2e job.
  0.61.0's content is below and is unchanged; this patch is what carries it to
  PyPI.

## [0.61.0] — 2026-09-01

### Removed — **BREAKING**

- **The source-specific catalogue importer is gone from this distribution**
  — its package, its console script, its suite and its golden fixture dataset
  (16 modules, ~3 300 lines).  The script was named after the marketplace it
  parsed; it is not in this package's `[project.scripts]` any more and neither
  is anything else that reads that source. It was a parser for ONE external marketplace's
  autoload documentation — that source's document shapes, its Russian
  dependency sentences, its per-field catalogue routes — and a parser for a
  named third party has no business in a published library. It now lives in the
  private fleet that actually runs it, and the fixtures it produces are
  byte-identical to what 0.60.1 + this repo's unreleased fix produced here (23
  of 23 files, sha256-equal, on the real dataset).

  **If you called that script**, there is no drop-in replacement in this
  package and there will not be one; an importer belongs beside the dataset it
  reads, in the tree that owns it. What is offered instead is the half that was never
  source-specific — below.

- The `test` extra no longer declares `stapel-attributes`: the test that
  validated emitted `group` fixtures against the live engine left with the
  importer, and a declared sibling nothing imports is SIB005.

### Added

- **`stapel-fixture-lint` and `stapel_tools.catalog_fixtures` — the generic
  half, kept deliberately.** A catalogue importer's *output* contract is not
  specific to anybody's source, and three importers re-inventing it is three
  chances to get a term code wrong. What stays:

  - `catalog_fixtures.slug` — the deterministic transliteration, slug,
    feature-slug and term-code rules, and the `dedup` that reserves every code
    the data itself claims before handing out a `-2` suffix. `vocabulary_slug`
    now takes a `prefix`, because the slug is the vocabulary's identity in a
    database and two sources both shipping a `brands.xml` must not fight over
    it; the prefix is charged to the caller's stem budget, so it can never push
    the slug past the schema's 64-character cap.
  - `catalog_fixtures.writer` — the byte-stable fixture writer
    (`canonical_json`, `write_catalog`, `write_vocabularies`).
  - `catalog_fixtures.validate` + the `stapel-fixture-lint` console script —
    the gate over what was emitted: `VOC001` schema, `VOC002` duplicate
    `(level, code)`, `VOC003` level graph, `VOC004` term order, `VOC005` edge
    endpoints, `VOC006` edge levels, `VOC007` edge order, `VOC008` canonical
    bytes, `CAT001` the catalogue half's bytes. `assert_unique_codes` is
    `VOC002` as a raising call, for an importer that wants to stop during the
    build rather than after writing the file.
  - `schemas/vocabulary-fixture.schema.json`, which moved here from the
    importer package and is now what the lint reads.

  Its first run over a real client fleet's 483 generated vocabularies found a
  defect nobody had reported: one file whose level name is 70 characters
  against the schema's cap of 64 — which `load_vocabulary` would have refused
  on the stand. That is the gate's whole justification, and it is why the
  removal above did not simply take everything with it.

  `jsonschema` joins the `test` extra: `VOC001`'s schema branch is an optional
  import, and an optional import no runner ever satisfies is a rule nobody has
  ever run.

### Note on exposure

Removing a name from `main` does not remove it from what is already published.
Measured against PyPI, not assumed: **0.57.0, 0.57.1, 0.57.2, 0.57.3, 0.58.0
and 0.59.1** each carry 16 files of that importer inside the wheel plus 10
`METADATA` lines naming the source; **0.60.0 and 0.60.1** carry 18 files and 16
lines. Eight published releases. (0.59.0 was tagged and never published, so it
is not one of them.) The repository's git history still contains it too.

Also measured: **stapel-vocabularies 0.1.1** names the source in six of its
`METADATA` lines — its README, not its code. 0.1.2 is already clean.

Taking any of that back means yanking those releases and rewriting history.
Both are owner decisions and neither is done here. `stapel-exposure-lint`'s owner-held
private-names list now carries the source's name, so no future commit or commit
message in a public tree can reintroduce it.

## [0.60.1] — 2026-08-31

### Fixed

- **Two counts in 0.60.0's own documentation were not measured.** The entry
  below, the README's decision list and
  `rules.rule_from_sentence`'s docstring all said the downgrade covers "7 228
  field occurrences of the 2 901-leaf corpus; 19 406 are genuinely required".
  Neither number is in any run's output and neither is derivable from the
  dataset. The measured shape, from a full import run's own
  `report.json` and from a pass over `fields.jsonl`:
  **74** rules downgraded against **13 039** `require`s kept, and «Заполните,
  если …» appears **47** times in the corpus's **138 872** field occurrences —
  26 on a `required: true` field, 21 on a `required: false` one. (The
  downgrade counter exceeds those 21 because the other sentence kinds in
  `EFFECT_BY_KIND` also produce `require`.) The Да/Нет counts in the same
  entry — 105 / 6 418 of 6 523 — were re-measured and are correct.

No behaviour changed: prose and one docstring only, hence the patch.

## [0.60.0] — 2026-08-31

### Fixed

Three defects a client fleet's live storefront run of 2026-08-31 measured on
an imported external catalogue, all three visible on «Мобильные телефоны» (leaf
129639). Fixing them changes the FIXTURES an existing dataset produces, hence
the minor.

- **«Заполните, если …» forced a seller to lie.** The importer turned every
  such sentence into a `require` rule and ignored the record's own `required`
  flag — which is the only thing that tells the two readings apart.
  `ScreenCondition`/`CaseCondition` are `required: true` and their options open
  with «Без дефектов»; `CameraFlaws`/`SensorsFlaws` are `required: false` and
  list **defects only** («Не работает вспышка», «GPS», «Wi-Fi»), because there
  the sentence means *fill this in if it applies*. As `require` they made an
  honest empty answer `mandatory_missing`: 24 of 42 seeded listings refused,
  and a seller of a working used phone had no way through but to tick a fault
  that does not exist. A `require` on a field the source marks optional is now
  emitted as `show`, counted under
  `rules.require_downgraded_on_optional_field` (74 rules over a full 2 901-leaf
  import; 13 039 `require`s stand — see 0.60.1, which corrected the two numbers
  first published here). No «нет дефектов» option is synthesized — the source
  has no such value.

- **A Да/Нет field whose answer is demanded collapsed into `bool`.** A `bool`
  draws a switch, and a switch's rest state already SHOWS one of the two
  answers while the model holds nothing — so `BoxSealed` («Коробка
  запечатана», `select {Да, Нет}` with `required: true` and a `require` rule
  behind «Состояние = Новое») left the seller of a new but unsealed phone
  reading «Нет» on screen and a permanently grey publish button. 105
  occurrences in the corpus demand an answer and now keep two explicit
  options; the other 6 418 are still `bool`.

- **Every conditional requirement now also SCOPES its field.** «Заполните,
  если …» says the field belongs to that case, not merely that it is demanded
  there, so each `require` is paired with a `show` on the same condition. This
  is what stops seven wholesale fields — «Тип минимального заказа», «Фасовка»
  («поддон», «big-бег», «мешок»), «Количество в фасовке», «Скидка за опт» —
  standing open for somebody selling one phone.

- **Groups are emitted in form order, not feed order.** The source's
  `field_groups` arrive in XML-column order, which put «Доставка» and a video
  link above the phone's manufacturer and model: 9 589 px of form, 11.4 phone
  screens. The importer's group table decides the order — identity groups
  first, the vertical's own groups next in source order, the plumbing of
  selling (delivery, wholesale, VAT, promotion, contact) last. A group name
  that repeats in one document becomes one contiguous run.

- **`description`, `hints` and `example` were the autoload documentation,
  verbatim.** Live forms carried «Для формата XML ссылка на видео должна быть
  внутри CDATA», «Если скидки нет, … оставьте DiscountLadderList пустым»,
  «Если параметр не указан в файле …», and — where `plain_text` had stripped a
  `<Tag>` as HTML — the truncated «Значение – текст внутри из» and
  «Обязательно, если вы указали в поле , что коробка есть».
  The importer's prose pass resolves every field reference (`<Set>`,
  `WholesaleMinOrderType`, and the group names the source also writes in angle
  brackets) to the Russian label the seller reads on that field, and drops any
  sentence about the file, the feed, a column, XML, CDATA or the seller
  cabinet. A reference that resolves to nothing takes its sentence with it.
  `example` is the placeholder, so it is reduced to one sample — the first `|`
  alternative, past any heading line, which is what put «Как должны(могут)
  выглядеть ссылки:» in a field's placeholder and leaked «Не включается |
  Включается» as if it were an option list.

- **The root variant of a feature defined by several leaves is now tied on
  first-seen leaf, not on the variant hash.** `vendor` is defined once by
  «Ноутбуки» and once by «Мобильные телефоны», one leaf each, so which becomes
  the root is a coin flip either way — but a hash tie-break re-rolled it
  whenever any copy in the body changed, which is exactly what the prose fix
  above did.

## [0.59.1] — 2026-08-31

### Fixed

- **The CI step that pinned four siblings to main HEAD, and installed none of
  them.** `pip install "stapel-x @ git+…"` after the `test` extra has already
  pulled the same version from PyPI is a NO-OP: pip resolves the URL, sees
  that version installed and reports "Requirement already satisfied". So the
  suite ran against last week's WHEEL while the log said HEAD — for
  stapel-core, stapel-gdpr and stapel-auth since the day the pins were added,
  and visibly on the 0.59.0 run, where stapel-chat's CONFIG.MD correction was
  on main, the wheel's copy was not, and the test read the wheel. Both
  workflows now pass `--force-reinstall --no-deps` there. This is the same
  class as the skip the release above uncovered: a step whose log describes
  work it did not do.

## [0.59.0] — 2026-08-31

### Added

- **The `vocabularies` pair, and the cross-pair seam it exists for.**
  `@stapel/vocabularies-react` 0.1.0 was on npm and absent from
  `FRONTEND_REACT_LIBS`, so no generated project could install it — and the
  join it exists for (attributes-v2 §3.4: this pair's `createVocabularyClient`
  handed to `@stapel/attributes-react`'s `VocabularyClientProvider`) sat
  OUTSIDE the generated provider nesting. Every storefront that wanted a
  `ref_select` editor hand-edited those four lines into a GENERATED file,
  which is a merge conflict on the next re-generation and a silent regression
  when it is resolved the wrong way.

  - `FRONTEND_REACT_LIBS["vocabularies"]` carries the runtime, provider and
    catalogue like every other pair, plus a new `seam` key naming both ends of
    the join and the pair that owns the provider. `_frontend_templates`
    emits it from there into BOTH containers' `modules.tsx` (monolith and
    public storefront), gated on the declaring pair being selected too — the
    provider is `@stapel/attributes-react`'s export, so emitting it without
    that package would be a build error rather than a missing feature.
  - No `nav` mirror, and none is missing: the pair publishes no
    `nav-manifest.json` at all. Its term select is drawn inside somebody
    else's editor, exactly like cdn's uploader and reviews' stars.
  - `STAPEL_LIBS["vocabularies"]` (stapel-vocabularies 0.1.1, PyPI-matched)
    makes the backend selectable, which is what reserves `/vocabularies/api`
    for a monolith; a public container already reserves it off the pair list.
    Its `requires: ["attributes"]` is the module's own pyproject floor
    (`stapel-attributes>=0.5`, where the `VocabularyResolver` protocol lives).
  - `shop`, `classified` and `booking` install it. Not a taste call:
    stapel-attributes 0.5's `ref_select` carries a POINTER instead of a list,
    and without a client every such field draws the unsupported notice and
    blocks the submit — a catalogue preset that ships that way ships a
    composer nobody can finish.

### Fixed

- **The catalogue importer's `Справочник` hint was declared and never
  emitted.** `VALUES_LINK_HINT_TITLE` had sat unused since the module landed,
  so a field whose source record pointed at a catalogue we hold no XML for came
  out as `string{maxLength: 128}` and nothing else — byte-identical to a
  free-text note, in a form where the answer is supposed to come from a closed
  list. Everything the import knew (that a closed list exists, and WHERE) was
  discarded at that branch. `build_hints` now takes the type rule and attaches
  `{title: "Справочник", content: …}` on it — the catalogue's own name when the
  link names an XML feed (`holodilniki.xml`, the file a later run fetches and
  matches on), the raw URL when it is a per-field `…/values-xml` document with
  no name of its own. Composite ROWS degrade the same way and get the same
  hint.

  The report has called this outcome "`string` + hint" since the first run, so
  the count of hints ACTUALLY emitted is now reported beside it
  (`values_link_fields.hints_emitted`) instead of asserted. Making the two
  agree exposed a second mislabel: `Year`/`NumberStone` carry a `values_link`
  and take a type override to `int`, and were being counted as degraded
  strings — they get their own `overridden` row. On the fixture corpus: 39
  degraded fields, 39 hints, 4 overridden (was "43 strings", 0 hints).

- **The nav mirror and the pins the attributes-v2 wave left behind.**
  `scripts/check_nav_manifest_sync.py` was red on five pairs. Every pin
  re-verified against `npm view` on 2026-08-31: auth 0.17.1→0.18.1, attributes
  0.3.1→0.5.0, categories 0.5.0→0.5.1, chat 0.4.0→0.6.1, listings 0.7.0→0.9.1,
  reviews 0.5.0→0.6.0, search 0.7.0→0.9.1. **No nav entry changed** — only the
  versions did, which is exactly the drift a reader diffing entries cannot
  see. The substrate moves with them, or the install is an ERESOLVE:
  `@stapel/core` 0.18.1→0.20.0 and `@stapel/tokens-antd` 0.7.0→0.8.1 (chat,
  vocabularies, shell and tokens-antd itself all peer `core >=0.20.0`),
  `@stapel/shell-react` 0.7.2→0.9.0, `react-router` 7.18.2→7.18.3,
  `@stapel/image` 0.4.1→0.4.2, antd 6.6.1→6.6.2, `@tanstack/react-query`
  5.102.0→5.102.8. The generated containers' dev deps follow
  `@stapel/tokens` ^0.5.1→^0.6.0 because tokens-antd 0.8.1 *depends* on ^0.6.0
  — a container holding the older range installs two copies of the token
  vocabulary, the bridge themed off one and its own `cssVar` calls reading the
  other — and `@stapel/eslint-plugin` ^0.11.0→^0.12.1 with it.

  The `pending` reasons on the composite presets stopped being true while
  nobody was looking: `@stapel/geo-react` 0.4.0, `@stapel/moderation-react`
  0.1.1 and `@stapel/currencies-react` 0.2.0 are all published now. They are
  still not registered here — moderation needs `NAV_ENTRY_MOUNTS` rows for its
  four entries — but the presets now say that instead of "no such package".

- **The gdpr fleet test that had never run, and the sibling drift it was
  guarding.** `TestAgainstTheRealFleet`'s four tests hung off a bare
  `pytest.mark.skipif`, which `STAPEL_TEST_STRICT_SIBLINGS=1` cannot see:
  `stapel_chat` was the one member nobody had declared, so all four skipped
  silently on every runner this repo has ever had. Behind them,
  stapel-chat's `CONFIG.MD` declared two keys with a `settings` source — a
  token the two-token contract (`env|vault`, spec §2, and the 32 other fleet
  modules) has no room for — so `assemble_scaffold` RAISED for any selection
  including chat. Fixed upstream (the same keys are `env` in stapel-cdn, whose
  media-kind registry chat's row cites by name); the four tests now go through
  `siblings.requires`, `stapel-chat` is declared in the `test` extra, and both
  workflows pin it to main HEAD the way core/gdpr/auth already are — the
  published 0.7.3 wheel still carries the broken row.

## [0.58.0] — 2026-08-31

### Added

- The catalogue importer: composite fields become the `group` kind instead of
  being counted and dropped. 2 468 raw source fields carry `children` — 2 454
  `DiscountLadderList` ("quantity from N, discount M %", up to five steps) and
  14 `CompatibleCars` (up to twenty cars, six Autocatalog levels each) — and
  until stapel-attributes 0.6.0 there was no kind that could hold a table, so
  §4.2 skipped them with a counter. They are now emitted: **2 468 fields
  unlocked, 4 992 child fields, 2 group roots** on a full corpus run.

  - A child record is the *same schema as a top-level field*, so each one goes
    through `build_config` unchanged — the composite inherits every type rule
    for free, and a child of a kind the importer already handles needs no code.
  - **The parent's own `values_range` is the row cap, not a value bound.**
    `DiscountLadderList` carries `{"max": 5}` (five ladder steps) and
    `CompatibleCars` `{"max": 20}` (twenty cars). Feeding either to the number
    branch would have produced a plausible-looking `int{max: 5}` — a field that
    accepts 3 and rejects a 10 % discount. It becomes `repeat: {min, max}`.
  - **A composite's `values_link` children get their own catalogue-binding
    pass** (`Importer._bindings_for`), so their levels are assigned among their
    own siblings: a leaf carrying both a top-level `Make` and a
    `CompatibleCars.Make` never has the two compete for one Autocatalog level.
    Inside a row, `optionsRef.parentFeature` points at a sibling *of the same
    row*, which is exactly how the engine reads it.
  - **A child's conditional prose is dropped and counted**
    (`rule_drops.composite_child_condition` — 46 sentences in the full corpus,
    all from `CompatibleCars`). stapel-attributes refuses `rules` on a group
    child because the rule engine reads a flat map of top-level slugs, so a
    rule inside a row could never fire; dropping it with a number in the report
    beats emitting one that silently never matches. The rule on the *composite
    itself* survives intact — `DiscountLadderList`'s "обязательно, если тип
    скидок…" is emitted as a `require` rule on the group.

  Report: the `fields` block replaces `composite_skipped` with `composite`,
  `composite_emitted`, `composite_children` and `composite_without_children`.

## [0.57.3] — 2026-08-31

### Fixed

- The catalogue importer: a term-code dedup suffix that collided with the data.
  The suffix for a repeated slug was `-2`, `-3`… counted per base slug and
  handed out blind, so it could take a code another label already owned:
  A car catalogue's trim levels `Exclusive`, `Exclusive 2` and `Exclusive+` slugify to
  `exclusive`, `exclusive-2`, `exclusive` — and the third was given
  `exclusive-2`, the second's own code. 23 pairs collided across the ten
  reference vocabularies of one client fleet's fixture run (18 `Complectation`,
  3 phone `Model`, 2 motorcycle `Model`), and `manage.py load_vocabulary` rejected the
  file on the stand: `terms[26420] declares Complectation:exclusive-2 twice`.
  The suffix now skips every code already spoken for — one handed out earlier
  in the same level *and* one some other label slugifies to on its own — so it
  is still a pure function of the level's sorted labels and still stable across
  runs. 26 term codes moved in that fixture set, all inside the colliding
  families.

### Added

- The catalogue importer fails the build on a duplicate `(level, code)` in a
  vocabulary it is about to write (`VocabularyCodeCollision`, naming the count,
  the total and the first five colliding labels). A term code is the identity a
  facet, a rule and a stored listing value address; a converter bug that hands
  two labels the same one is caught at generation time, not by the loader on
  the stand 26 000 terms in.

## [0.57.2] — 2026-08-30

### Added
- `stapel-exposure-lint`: a `!token` line in the owner-held private-names
  file excepts one longer token that merely contains a private name (a
  dictionary word in another language, an option code from a public
  dataset). A hit is dropped only when every occurrence on the line sits
  inside an excepted token; the exception never lives in a repository, so a
  public tree cannot silence the lint about itself. Found by an imported rule
  corpus: the option code it carried for «Отдаю бесплатно» ("giving away for
  free") is a Russian phrase, not a client.

## [0.57.1] — 2026-08-30

### The generated rule corpus: a `nomatch` that matched, and three missing effects

Found by recording 0.57.0's `--emit-rule-cases` output through the Python
evaluator in `stapel-attributes` — which is the whole point of a shared corpus,
and the first thing it caught was the generator that fed it.

**1. A `nomatch` case that fires.** The source spells a disjunction as several
one-value branches on the *same* controlling field:

```
"when": {"any": [{"feature": "direction", "op": "in", "values": ["audit-i-ocenka"]},
                 {"feature": "direction", "op": "in", "values": ["kadrovye-uslugi"]},
                 …
                 {"feature": "direction", "op": "in", "values": ["drugoe"]}]}
```

The generator chose a value one condition at a time and wrote them into one
`{feature: value}` map, so the last branch won the key: avoiding `drugoe` it
picked `audit-i-ocenka` — the *first* branch's value. The `…-nomatch` case
therefore recorded `visible: true`. 10 of 1185 rules had a repeated controlling
field and 8 files were wrong.

The plan is now built for the rule as a whole: a `nomatch` set must falsify
**every** condition whatever the connective (for `in`, a value outside the union
of every condition's values on that field — an option of the controller nobody
names, else the synthetic `__none__`; for `not_in`, one of the named values;
`filled` becomes absent, `empty` becomes present), and a `match` set satisfies
all conditions for `all`, or the first branch alone for `any` with every other
feature falsified. Conjunctions naming disjoint sets on one field get a list
value, which `stringify` flattens and `in` any-matches. A rule whose two
polarities are not both expressible (`filled` and `empty` on one feature) is
skipped and counted, not emitted as a lie.

**2. Only three of five effects were represented.** `forbid_option` and `limit`
come overwhelmingly from `values_by_group`, a table with no sentence to hash,
and only sentence-derived rules were being recorded. They now carry their own
deterministic id, `vbg-<sha1 of (controller slug, target slug, rule)>`.

The full corpus goes from **2370 files / 3 effects** to **7780 files / 5**:
3890 distinct rules — show 1020, require 153, hide 12, forbid_option 2689,
limit 16 — none skipped, byte-stable across runs.

**3. The gate that would have caught both.** The importer's suite now
carries an oracle implementing the §1.2/§1.3 semantics and asserts, for every
emitted pair, that the rule fires in `-match` and does not in `-nomatch`, and
that the state its effect owns actually flips (`visible`, `required`, the
forbidden option, the bounds). All five effects must appear or the test fails.
Verified against all 7780 files of the full run: zero polarity failures.

**Not a defect, worth recording:** no `forbid_option` case comes from prose.
All 248 `value_not_applicable_if` occurrences are one sentence about
`SparePartType`; in 130 leaves that field does not exist (an error in the
source's own documentation, §6 of the mapping report), and in the other 118 it is a
single-option select echoing the category path, so it is a `core` field and
never a feature. The rule is dropped as `controller_not_a_feature`, correctly.

## [0.57.0] — 2026-08-30

### The catalogue importer — an external classified schema, imported as fixtures

Slice S4 of the attributes-v2 spec. A competitor's entire autoload schema —
3444 categories, 2901 leaves, 138 872 field occurrences, 49 933 Russian
dependency sentences — becomes `stapel-categories` catalog fixtures plus
vocabulary fixtures, with a counter for every decision it made.

```bash
catalog-import --dataset data/ --catalogs catalogs/ --all --out fixtures/
catalog-import --dataset data/ --all --emit-rule-cases tests/golden/rules/
```

Django-free by construction: no settings module, no database, no network. A
full 2901-leaf run with all ten catalogues resolved takes **14.9 s** and 750 MB
of RSS; the 20-leaf acceptance run is the same 15 s, because the whole tree is
always read (see below).

**What it emits, and the numbers of the full run.** 3444 categories, 3202 root
features, 11 207 inline overrides, 19 729 rules, 10 vocabularies holding 130 443
terms and 388 207 edges. The field buckets reconcile exactly with the machine
classification the mapping report was built from: 39 664 core (9889 of them the
category path the source re-emits as single-option selects), 44 196 platform-only,
2468 composite, 52 488 attributes.

**Four decisions the output rests on.**

- *The whole tree is parsed whatever you emit.* `Category.slug` is globally
  unique with no auto-dedup, and 343 name slugs collide across 1041 nodes
  (`другое` alone on 97). A colliding slug is prefixed with ancestor slugs until
  unique, computed over all 3444 nodes — so `--leaves 129639` and `--all` name
  the same category identically, which is the only way an incremental import is
  safe. The longest slug the catalogue produces is 73 characters.
- *Conditional prose becomes a rule or nothing.* The dependency-sentence parser
  is a verbatim port of the tool that measured its own 99.88 % parse rate
  (49 871 of 49 933 occurrences), reproduced by a `slow`-marked test. On top of
  it sits one normalizer for the mixed «не заполнено или "В наличии"» form,
  which closes 46 of the 62 remaining misses and lifts the rate to 99.97 %.
  Sentences whose controlling field is a listing column (151), does not resolve
  (175), is not a feature in that leaf (144), or that stay unparsed (32) are
  **dropped with a reason and counted** — never approximated into a rule that
  would silently misfire in a form.
- *A large `values_link` catalogue becomes a vocabulary, not inline options.*
  `--catalogs` maps a URL to a local XML by basename. A parentless level with at
  most `--inline-threshold` (50) terms is inlined as an ordinary `select`;
  everything else becomes a `ref_select` whose `optionsRef.parentFeature` links
  it to the level above — 17 Autocatalog fields become 17 linked selects, not
  one cascader, because `show_at_title`, badges and search facets are all
  addressed by feature slug. 259 of the 2874 `values_link` fields resolve this
  way; the other 2615 have no catalogue file and become a hinted `string`.
- *A truncated download is data, not an error.* The 85 MB `Autocatalog.xml`
  arrives at 62 MB. The parser commits per top-level record, so every complete
  `<Make>` before the cut is kept and the partial tail is dropped, with
  `truncated: true` in the report rather than a stack trace.

**Byte-stable, and tested that way.** Fixtures are written with the same
canonical encoding as `stapel-categories/catalog_fixtures` (sorted keys,
`indent=2`, `ensure_ascii=False`); two runs of the same input produce identical
files, so a re-import diffs to nothing. The vocabulary fixtures are validated
against a local copy of the spec §3.6 schema in
`stapel_tools/catalog_fixtures/schemas/`.

**Fixtures are the real slice.** The importer's fixture dataset carries the
whole 3444-node tree plus the raw documentation of the 20 priority leaves, so
the slug-collision numbers the tests assert are the production ones. The
catalogue XMLs beside it are synthetic miniatures of the three real shapes.

## [0.56.0] — 2026-08-28

### AUTHZ006 — the enumeration oracle: anonymous, unfiltered, and it names people

The `stapel-authz-lint` family's house rule is that a rule earns its place by
having caught something real. AUTHZ006 is the second defect this family was
paid for, and AUTHZ001-005 were structurally blind to it: nothing on its path
mints a credential or overrides `get_user`.

`stapel-listings` had, in `views.py`:

```python
@action(detail=True, methods=["get"], permission_classes=[AllowAny])
def status(self, request, pk=None):
    listing = Listing.all_objects.get(pk=pk)                  # the UNFILTERED manager
    return StapelResponse(ListingStatusSerializer(listing))   # owner_id, moderation_status, …
```

Live on a production stand, unauthenticated, over sequential ids:

```
GET /listings/api/v1/listings/10/status/
→ 200 {"status":"draft","moderation_status":"pending","is_deleted":true,
       "owner_id":"720a67e2-…"}
```

An anonymous walk of the ids harvested the owner's user UUID and the moderation
verdict for every listing in the deployment — other people's drafts, rejected
and soft-deleted rows included. Fixed in stapel-listings 0.8.0 (`4f1bd8d`).

**The shape, stated so it can be detected:** a view or `@action` reachable
without authentication reads a queryset that deliberately bypasses the default
visibility filter, and returns identity or moderation state. Each half is fine
alone — `AllowAny` on a public read is normal, `all_objects` in an owner-scoped
view is normal — and the conjunction is an oracle.

Three conditions, all required:

1. **Unauthenticated reach.** `AllowAny`, an explicitly empty
   `permission_classes`, or `IsAuthenticatedOrReadOnly` /
   `DjangoModelPermissionsOrAnonReadOnly` on a read method. The read-only pair
   counts because a signed-in stranger is still a stranger; the shipped fix
   treats them the same, since otherwise the oracle costs an attacker one free
   account. DRF ANDs the list, so `[AllowAny, IsOwner]` is *not* open. An
   `@action` with no `permission_classes` inherits the class's.
2. **A manager that escapes the default filter** — `all_objects`,
   `_base_manager`, `with_deleted()`, `all_with_deleted()`, `only_deleted()`,
   `unfiltered_objects`, `objects_with_deleted`, `raw_objects`. Derived from
   the fleet's own soft-delete conventions (`stapel-listings` `models.py`, and
   the legacy marketplace copy of the same pair). `_default_manager` is
   deliberately absent: it *is* the default filter.
3. **A response that names a person or a verdict** — `owner`, `owner_id`,
   `user_id`, `created_by`, `author_id`, any `moderation_*`, or `status`.
   `status` earns its place only in this rule's company: condition 2 already
   guarantees the row is one the default filter would have hidden, so the
   status being disclosed is someone else's draft, rejected or deleted row.

**What silences it is the missing decision, not the permission and not the
manager**, because the shipped fix changed neither. 0.8.0 is still `AllowAny`,
still `all_objects`, still names the same serializer in its schema — it added
a branch. A rule keyed on any of the three literal ingredients would have
called the remedy the defect, which is how a security linter gets switched off.

So a gate is an authorization *decision*: `owner_id`/`user_id`/`created_by`/
`is_authenticated`/`is_staff` or a permission call, appearing inside an `if` /
ternary / `while` / `assert` test, or in a boolean expression that is returned
or assigned. A plain `return f(x)` is not a gate region — that distinction is
what keeps `return Response({"owner_id": obj.owner_id})` a disclosure instead
of being mistaken for an ownership check. Same-module predicates are followed
to a fixed point, as AUTHZ001/002 already do, because the real fix extracted
its decision into `_may_see_full_status(request, listing)`.

**The hint teaches the repair, not the ban.** Deleting the endpoint or locking
it to services was tried first and was wrong: `@stapel/listings-react`'s
`ListingDetail` calls this probe in parallel with the detail read, because
`GET /{pk}/` 404s identically for a soft-deleted row and a made-up id, and the
probe is what turns those into two different sentences. Keep the capability,
remove the disclosure — full view for a fleet service and for the row's own
owner, one boolean for everyone else.

**Cross-module resolution, the one place this family bends.** The view names
`ListingStatusSerializer`; the fields live in `serializers.py` next door. So
`lint_project` now pre-builds a serializer index over the whole tree
(`build_serializer_index`) and passes it to `lint_file`, which keeps its old
single-argument signature. A single-file run indexes the file's own directory.
The index is keyed by bare class name — no import resolution, collisions merge.

**Inversion control**, run against the real `stapel-listings` tree at both
commits:

| tree | AUTHZ006 | exit |
| --- | --- | --- |
| `4cb3e74` (pre-fix) | `views.py:161` — 1 error | 1 |
| `4f1bd8d` (0.8.0) | none | 0 |

**Fleet sweep** — every `stapel-*` repo, plus a client backend and
both client fleets: **one** hit, in a consumer's vendored copy of `stapel-listings/views.py`
— a build-time snapshot (gitignored, staged by `make vendor`) still pinned at
listings 0.7.1, i.e. that consumer's image would ship the pre-fix probe until it is
re-vendored. Outside the named sweep, the legacy `marketplace-backend` carries
the ancestor of the same endpoint at `marketplace-catalog/ads/views.py:170`
(`Ad.all_objects`, `AdStatusSerializer` with `owner_id`) — the origin
stapel-listings inherited during the port. Neither is fixed here; a linter
release reports, it does not patch other repos.

**What the rule cannot see** — written into the hint itself, because a check
that cannot prove something has to say so: a serializer chosen at runtime, a
response assembled from `**kwargs` or a comprehension, `fields = "__all__"`, a
disclosing column aliased to an innocuous name, a `permission_classes` that is
not a list literal, and a handler that branches on ownership but discloses from
both arms. Silence from AUTHZ006 is not proof a response is clean.

14 new tests, including the pre-fix/post-fix pair as a project-level control,
the must-not-fire cases the family requires (an owner-scoped view on
`all_objects` behind `IsAuthenticated`; an `AllowAny` view on the ordinary
manager), and the near-misses (`IsAuthenticatedOrReadOnly` on a POST,
`[AllowAny, IsListingOwner]`, an undeclared permission).

## [0.55.6] — 2026-08-27

Both halves of the red 0.55.5 CI run, closed by mechanism.

### The substrate moves with the pairs (and a gate that says so)

0.55.5 raised all seventeen pair pins to the 2026-08 release and left the
substrate they stand on behind. Nothing was unpublished, so
`scripts/e2e_npm_pins.py` — the gate over "does this version exist?" — was
green and had nothing to say; `npm install` in the e2e job died on an ERESOLVE
instead: `peer @stapel/core@">=0.18.1 <1.0.0" from @stapel/auth-react@0.17.1`.
Sixteen of the seventeen pairs declare that floor, and every skinned one peers
`@stapel/tokens-antd@">=0.7.0"`.

Every pin below is the output of `npm view <pkg> version` on 2026-08-27:

| package | was | now | where |
| --- | --- | --- | --- |
| `@stapel/core` | 0.17.0 | **0.18.1** | `FRONTEND_REACT_CORE_DEPS` |
| `@stapel/tokens-antd` | 0.5.0 | **0.7.0** | `FRONTEND_REACT_ANTD_DEPS` |
| `@stapel/image` | 0.3.0 | **0.4.1** | `FRONTEND_IMAGE_VERSION` |
| `@stapel/shell-react` | 0.7.1 | **0.7.2** | `FRONTEND_SHELL_REACT_VERSION` |
| `@stapel/recordings-react` | 0.6.1 | **0.6.2** | `FRONTEND_REACT_LIBS["recordings"]` |
| `@stapel/eslint-plugin` | ^0.3.0 / ^0.10.0 | **^0.11.0** | `PACKAGE_JSON` / `PUBLIC_DEV_DEPS` |
| `@stapel/tokens` | ^0.5.0 | **^0.5.1** | `PACKAGE_JSON` / `PUBLIC_DEV_DEPS` |

The two `@stapel/eslint-plugin` ranges had drifted apart — the minimal
template's copy was five minors behind the storefront's — and are one number
again.

`@stapel/shell-react` 0.7.2 is a patch over the self-theming 0.7.1: it fixes
`matchesLocation` for MULTI-SEGMENT relative paths, so a nav entry like
`workspaces/settings` highlights instead of never matching.
`FRONTEND_SHELL_SELF_THEMING_FLOOR` deliberately stays at 0.7.1 — it names the
first release carrying the contract, not the newest release.

**The new gate: `scripts/check_npm_peer_graph.py`.** It reads the generator's
own pin tables (never a copy), resolves each declaration against the registry
exactly as `npm install` would, and asserts that every pinned `@stapel/*`
package's published `peerDependencies` are satisfied by the scaffold's pin of
that peer. A peer the scaffold does not pin is listed, not failed — npm
installs one that fits; only a pin can contradict a peer. npm range
satisfaction is implemented in Python (`>=a.b.c <x.y.z`, `^`, `~`, exact,
partials like `>=19`/`<7`, `*`, `||`, prerelease precedence) with a hard rule:
an unrecognised range form RAISES rather than passing. Wired into both
workflows' e2e job, immediately before the install it protects — and the daily
schedule fires that job with no push, which is the only way drift arriving from
another repo (a pair raising its own floor) is ever noticed here.
`make peer-graph` runs it locally; it stays out of `make check`, which must
work with no network.

Against the 0.55.5 tree the gate names 35 violations and exits 1; against this
one it exits 0. The generated e2e frontend (auth + notifications) now
`npm install`s clean — 229 packages, verified locally against the real
registry.

The gate also LISTS (without failing) a second class it found on the way: a
REQUIRED peer that npm has never heard of. `@stapel/chat-react@0.4.0` peers
`@stapel/realtime@">=0.1.1"` and does NOT mark it optional, while
`@stapel/notifications-react` and `@stapel/video-react` — which peer the same
package — do. `@stapel/realtime` is not published (E404), so every project
selecting chat fails `npm install` outright; the public-storefront preset
includes chat, and that is exactly where the opt-in
`test_generated_storefront_installs_typechecks_builds_and_lints` now stops.
No pin in this repo can fix it (there is no version to pin): it is a
one-line publish-order fix in `stapel-react`, either publishing
`@stapel/realtime` or marking the peer optional the way its two siblings
already do. `@stapel/currencies-react` (peered by `@stapel/listings-react`,
optional) is unpublished for the same reason and is harmless today.

### `recordings.detail` was unreachable in every generated container

The mirror carried `route.path: "recordings/:recordingId"` while the plan
builder joins parent + child, so the emitted route was
`recordings/recordings/:recordingId`. The pair's 0.6.2 nav manifest makes the
path relative (`":recordingId"`) and the mirror follows it.

### stapel-billing is a declared test sibling

`tests/test_billing_unconfigured_env.py` reads stapel-billing's own
`docs/capabilities.json` — the `PAYMENT_PROVIDER` axis default, and the axis
surface a `STRIPE_SECRET_KEY` is refused against. `capabilities_doc` finds it
in a workspace checkout first and in the installed distribution second, and CI
had neither, so both tests failed there while passing on every laptop in the
workspace. They now declare the sibling through the `requires` seam and the
`test` extra names `stapel-billing>=0.11.0,<1` (its wheel ships
`stapel_billing/docs/capabilities.json`, so the installed path is real).
Deliberately NOT added to CI's install-from-main list: that list exists for the
three libraries a generated project BOOTS against in a subprocess, and billing
is read as a released contract, not booted.

`test_public_surface` also stopped hand-typing `^0.17.` as the expected core
pin — the same second-table defect one level down. It compares against the
generator's constants now.

## [0.55.5] — 2026-08-27

### The frontend registry catches up with the 2026-08 stapel-react release

Seventeen pairs published new versions this month and the scaffold was still
pinning the last wave. Every pin below was verified 2026-08-27 against BOTH the
sibling `stapel-react` checkout's `packages/<key>-react/package.json` and the
live `npm view @stapel/<key>-react version` — identical on all eighteen
packages, shell included:

| pair | was | now |
| --- | --- | --- |
| auth | 0.16.1 | **0.17.1** |
| attributes | 0.2.0 | **0.3.1** |
| billing | 0.8.0 | **0.10.0** |
| calendar | 0.6.1 | **0.8.0** |
| categories | 0.3.1 | **0.5.0** |
| cdn | 0.3.0 | **0.4.1** |
| chat | 0.3.1 | **0.4.0** |
| forms | 0.1.0 | **0.3.1** |
| gdpr | 0.1.0 | **0.3.0** |
| listings | 0.5.0 | **0.7.0** |
| notifications | 0.9.1 | **0.11.0** |
| profiles | 0.18.2 | **0.20.0** |
| recordings | 0.5.1 | **0.6.1** |
| reviews | 0.3.1 | **0.5.0** |
| search | 0.5.0 | **0.7.0** |
| video | 0.1.0 | **0.2.1** |
| workspaces | 0.17.0 | **0.19.0** |

`@stapel/shell-react` goes to **0.7.1**, and so does
`FRONTEND_SHELL_SELF_THEMING_FLOOR`: 0.7.1 is the self-theming shell, the one
that reads the host document's mode itself instead of being told. A generated
container therefore stops passing `mode="light"` and starts passing
`staff={user?.is_staff === true}` — both props are OPTIONAL on this shell, and
the generator emits the contract the pinned version actually installs rather
than one remembered from a previous release. The floor is measured, not
remembered: pin the shell back below 0.7.1 and the generator goes back to
emitting `mode` and no `staff`, because that is what compiles there.

### The nav mirrors carry the screens the pairs now publish

`FRONTEND_REACT_LIBS[<key>]["nav"]` mirrors each pair's own
`nav-manifest.json`, and five pairs changed theirs:

* **auth** — five admin screens joined, all under the container-owned
  `admin.root`: `admin.sso_orgs`, `admin.service_keys`, `admin.staff_roles`,
  `admin.users_create`, `admin.auth_audit`. None of the five takes a single
  prop — each reads its data off the pair's own runtime, and the four that read
  a staff-only list answer a refused read with the pair's own `ForbiddenState`
  — so all five MOUNT. A generated storefront's `/admin` is a section now,
  not the one or two screens gdpr and video had hung there alone.
* **gdpr** — `public.privacy-request`, the anonymous DSAR form. `surface:
  "public"`, `requiresAuth: false`: it is a route a visitor with no account can
  reach, which is the entire point of a privacy request.
* **notifications** — `notifications.feed` now mounts `NotificationsPage` (the
  page frame) instead of the bare `NotificationFeedList`, and
  `notifications.push` joined under `profiles.settings`. The push pane is the
  one new entry that does NOT mount: it requires `getToken()`, a push
  subscription minted by the host's own service worker, and a stub returning a
  fake token registers a device nothing can ever deliver to. It gets the
  placeholder that names the prop.
* **profiles** — `profiles.language`, `profiles.notifications` (both under
  `profiles.settings`), `profiles.connections`, and `profiles.public` on
  `/u/:userId` — the pair's first public-surface screen, mounted through a
  route-param wrapper.
* **video** — `video.rooms`, the meetings screen, top-level and member-surface.

Every icon these entries name was already in `NAV_ICON_REGISTRY` and in
`shell-react/src/default/icons.tsx`, and every `placement.parentId` is one the
generated container already declares (`admin.root`, `account.root`,
`profiles.settings`) — no new registry names, no new parents, no special cases.
`scripts/check_nav_manifest_sync.py` is green over every nav-bearing pair.

### Five registered pairs whose screens no container mounted

Billing, calendar, forms, recordings and workspaces had all started publishing
`nav-manifest.json` files this registry did not mirror at all. Fifteen screens
existed, were published, were documented in each pair's own manifest — and no
scaffolded container mounted a single one.

Mirrored now, byte-for-byte against the sibling checkout's real files:

| pair | entries | ids |
| --- | --- | --- |
| billing | 1 | `account.billing` |
| calendar | 2 | `calendar.month`, `calendar.availability` |
| forms | 3 | `forms.list`, `forms.builder`, `forms.responses` |
| recordings | 3 | `recordings.list`, `recordings.detail`, `share.view` |
| workspaces | 6 | `workspaces.list/.settings/.members/.invitations/.audit/.invite` |

Every one of the fifteen has a `NAV_ENTRY_MOUNTS` recipe read off the
component's real prop interface in `packages/<key>-react/src/default/`, and
every one of the fifteen MOUNTS — this wave adds no placeholders:

* Ten mount bare. `workspaceId` is optional on all five workspaces account
  screens and on `FormsListPane` precisely BECAUSE this nav contract routes
  them: with none supplied, the active workspace comes from the runtime
  selection, and a screen with no selection renders the pair's own designed
  "choose a workspace" state. A generator that fabricated a `workspaceId`
  would be inventing a scope. `WalletPanel`'s only prop (`onCheckoutUrl`) is
  optional and its default sends the browser to the hosted checkout;
  `Calendar`/`AvailabilityPane`/`RecordingsList` are optional throughout.
* Five take a route parameter their own address carries — `forms/:formId`
  (builder and responses), `recordings/:recordingId`, `share/:linkToken`,
  `/invite/:token` — and get the one-file `useParams()` wrapper, which says so
  when the address does not parse. `linkToken` and `token` are bearer secrets:
  the route is the only place they belong.

No new icon names (all nine distinct icons were already in both
`NAV_ICON_REGISTRY` and `shell-react/src/default/icons.tsx`) and no new nav
parents: four pairs hang from the container-owned `account.root`, and
calendar's and recordings' submenu entries hang from a top their OWN pair
declares.

One upstream defect is mirrored rather than papered over, and is reported to
`@stapel/recordings-react` instead: `recordings.detail` declares
`route.path: "recordings/:recordingId"` under a parent whose path is already
`recordings`. Every other pair in the fleet writes a submenu child's path
RELATIVE to its parent (`auth.security` is `security` under `settings`), and
both containers compose `"<parent>/<child>"`, so this one entry generates
`recordings/recordings/:recordingId`. The mirror is byte-equal to the
published file on purpose — the fix belongs in the manifest (`:recordingId`),
not in a generator that quietly rewrites what a pair declares.

`billing`, `calendar` and `recordings` stay provider-only in `ModulesPanel`,
and the registry comment saying why is corrected: they are not "headless pairs
with no `/default` subpath" — each ships one, with an antd peer dep. They are
provider-only because they now arrive as ROUTES, and a second bare copy
dropped on the panel is the same screen twice.

### The drift gate could not see the thing it guards

The gate walked the MIRRORS and asked whether each matched a real file. A pair
that grew a nav surface nobody had mirrored was therefore not drift to it — it
was invisible. That is how five pairs and fifteen screens sat outside every
generated container while `scripts/check_nav_manifest_sync.py` printed a green
line on every run, in `make check` and in CI.

It now walks EVERY key of `FRONTEND_REACT_LIBS` and fails on all three ways the
two sides can disagree: a real manifest with entries against no (or an empty)
mirror; a mirror that differs; a mirror against a manifest that is missing or
has gone empty. The only skip left is the one it always had — no `stapel-react`
checkout at all, where there is nothing to compare against. Its success line
now prints both counts (nav-bearing pairs compared, registered pairs walked),
because a green line naming only the mirrors it compared was true and useless.

`tests/test_nav_manifest_sync.py` grows the case that would have caught this:
a fixture tree where a pair publishes a manifest and the registry key carries
no mirror — non-zero exit.

### A public screen behind the member gate, in every generated monolith

Mirroring recordings surfaced a defect that was already there. The public
container has always hoisted a `surface: "public"` screen with a RELATIVE path
to a root-level sibling ("/app" is the member area; a public screen is not its
child). The monolith's own route plan did not, so gdpr's
`public.privacy-request` — the DSAR form a person with no account is meant to
open — was mounted inside `/app`, behind `ProtectedRoute`, in every generated
monolith. Recordings' `share/:linkToken` would have been the second: a share
link is opened by someone with no session at all.

`build_nav_route_plan` now applies the same rule the public renderer
documents, and the surface derivation both containers route by lives in one
function (`nav_entry_surface`) instead of two copies. Hoisting relocates the
screen and loosens nothing: a sibling route still honours its own
`requiresAuth`, which is what keeps `auth.qr_confirm` (public surface, session
required) gated.

### Billing configures the way stapel-billing 0.11.0 actually reads

The scaffold decided whether to open stapel_billing's dev-only E104 hatch
(`ALLOW_UNCONFIGURED_PAYMENT_PROVIDER=1`) by asking whether the caller had
supplied `module_config["billing"]["STRIPE_SECRET_KEY"]`. Nobody could ever
answer yes. `validate_module_config` REFUSES that key: stapel-billing's
`docs/capabilities.json` declares one billing axis, `PAYMENT_PROVIDER`, and a
secret is deliberately not among the keys a generator renders into a committed
`STAPEL_BILLING = {…}` settings block. The branch was unreachable, so every
billing project got the hatch — including one that had named its own payment
backend, where the flag was a placebo silently suppressing the single check
that would have reported that backend unconfigured.

The gate is the real axis now (`_billing_dev_hatch_needed`): a project left on
the library's own declared default provider — the Stripe one, whose credential
only ever arrives through the environment and can never be known at generation
time — gets the dev hatch and the committed `# STRIPE_SECRET_KEY=` prod
placeholder. A project that names its own `PAYMENT_PROVIDER` gets neither: host
code carries host credentials, this generator knows nothing about whether they
are there, and E104 at boot is exactly how a deployment is supposed to find
out. The prod placeholder moved onto the same condition for the same reason — a
committed prompt for a credential nothing in the deployment reads is noise that
reads as a requirement.

Restating the library's default is not naming your own, so the comparison is
against `capabilities.json`'s declared axis default (`_module_config.
axis_default`) rather than a constant copied over here — a copied constant
would be a second table to keep in step with the first, which is the same
defect class as the nav mirror.

The env var itself was verified against the library, not assumed:
`AppSettings.env_var_names` resolves `STRIPE_SECRET_KEY` under its bare name
and the key is in neither `no_env` nor `import_strings`, so the placeholder
names something stapel-billing still reads.

### The core floor, and why the venv went stale under it

`tests/test_new_library.py::TestGeneratedRepoEndToEnd::test_module_kind_suite_is_green`
failed on a development machine whose venv still carried `stapel-core` 0.29.0,
against a generated module importing `stapel_core.django.api.views.
StapelAPIView` (published in core 0.37.0). The `test` extra's floor —
`stapel-core>=0.45.0,<1` — was already correct and already above both that
requirement and the `STAPEL_LIBS["core"]` pin (0.44.2) the generated project
itself carries, and CI installs `stapel-core` from git main on top of it, so
neither floor nor CI could go stale. What had gone stale was one venv that was
never re-synced after the floor rose. Nothing to raise; `pip install -U
stapel-core` (0.47.0) is what closed it, and the test passes.

## [0.55.4] — 2026-08-26

### The scaffold hands a pair a test task the CI runner can actually finish

Five pairs came off `stapel-new-react-lib` this week and every one of them
inherited the same two defects, both in what the scaffold writes about testing.

The first: the generated `package.json` ran `test/prodBundlePurity.test.ts`
inside the default `vitest run`. That test shells out to `npm pack --dry-run`
to prove no demo or showcase code reaches the tarball — 7 to 50 seconds cold,
and on the CI runner's parallel turbo graph that is enough to time the whole
package out. The proof is worth having; paying for it on every `pnpm test` is
not. The fleet convention (`packages/tasks-react`) splits it, and the scaffold
now writes that split:

```json
"test": "tsc -p tsconfig.demo.json && vitest run --exclude test/prodBundlePurity.test.ts",
"test:pack": "vitest run test/prodBundlePurity.test.ts"
```

The second: the generated `vitest.config.ts` carried vitest's 5s default budget
and the pair shipped no setup file at all. Both bite the moment a demo mounts an
antd surface. vitest's `testTimeout` bounds the test, but testing-library polls
its own 1s `asyncUtilTimeout` inside it and throws first — against work that was
still in flight — and the first mount in a file pays antd's one-time CSS-in-JS
generation before a single assertion runs. jsdom then supplies neither
`matchMedia` (antd's responsive observer asks on mount) nor `ResizeObserver`
(`Select`'s dropdown alignment), and throws "Not implemented" on the
pseudo-element `getComputedStyle` form that antd 6's scroll locker calls on
every dialog mount — each throw emitted as a `jsdomError` carrying a full React
stack, until the suite's real output is unreadable.

A generated pair now gets `testTimeout`/`hookTimeout` at 30s, a
`test/vitest.setup.ts` copied from the etalon's shape with
`configure({ asyncUtilTimeout: 10_000 })`, and the three jsdom shims. The
`matchMedia` stub answers `(min-width: N)` by comparing against a real desktop
width rather than saying `false` to everything, so a test that cares about the
phone layout can replace it and decide, instead of inheriting an answer. The
setup also registers `afterEach(cleanup)`: vitest runs without injected globals,
so testing-library never registers its own, and every demo `demos.test.tsx`
mounted would otherwise stay mounted into environment teardown.

Generous, not permissive — a green test still resolves as fast as the state it
awaits.

## [0.55.3] — 2026-08-26

### A generated project promises only the image formats it can decode

The 0.55.2 publish failed its own test jobs: a generated project carrying cdn
did not pass `manage.py check`.

```
stapel_cdn.images.E004: STAPEL_CDN['ALLOWED_IMAGE_EXTENSIONS'] declares .bmp
allowed, but this libvips build has no loader for it
(bmpload, magickload not registered)
```

The runner is right and the check is right. stapel-cdn 0.10 made libvips the
ONE decoder on the image path — the upload guard and the processing pipeline
ask the same engine — so `ALLOWED_IMAGE_EXTENSIONS` is a promise a deployment
keeps or breaks, and E004 is boot-fatal about the gap rather than letting it
surface as `error.503.image_decoder_unavailable` on somebody's avatar. What
was wrong is the value: **libvips has no native BMP reader at all**. `.bmp`
decodes only through the optional ImageMagick module, which the
`pyvips[binary]` wheels (CI, and any laptop without an apt libvips) do not
carry. Measured 2026-08-26 in `python:3.12-slim` + `pip install pyvips[binary]`
(libvips 8.18.6, linux/amd64): `jpegload`, `pngload`, `gifload`, `webpload`,
`heifload`, `tiffload`, `svgload` registered; `bmpload`, `magickload`,
`jxlload`, `jp2kload` not — and an AVIF round-trip succeeds.

So the scaffold states its own honest set instead of inheriting one
(`_module_config.WEB_IMAGE_EXTENSIONS`):

    .jpg .jpeg .png .gif .webp .avif .heic .heif

`.bmp` is out for the decoder reason above, `.tif`/`.tiff` for the product one
(not a web delivery format). `.avif` is in: it rides `heifload`, which the
wheel does register, and it is what iOS and every modern browser now emit
beside HEIC. Applied per KEY by `inject_decodable_image_extensions`, in
`create_project` *and* in `scaffold_service` (so `stapel-new-service
--stapel-apps stapel_cdn` gets it too) — an explicit `--module-config` value is
never narrowed, because the generated Dockerfile's libvips does read more.

The generated `settings/base.py` carries the reason and the widening recipe
beside the value: which package each further format needs, and that
`manage.py check` will name anything the build cannot honour.

Also: `known_config_keys` now unions `SCAFFOLD_INJECTED_KEYS` — the keys the
generator supplies itself that a library has not declared as a capability axis
(cdn has no `ALLOWED_IMAGE_EXTENSIONS` axis today), which the second validation
pass would otherwise refuse.

Gated by two tests: the rendered settings (unit), and — under
`STAPEL_TEST_STRICT_SIBLINGS=1`, on the plain `pyvips[binary]` the `test`
extra installs — a generated cdn monolith that boots, exits `manage.py check`
clean, and whose `decoders.undecodable_allowed_extensions()` (the same
predicate E004 and the runtime 503 both call) comes back empty.

**Upstream note:** the defect is in stapel-cdn's own `conf.py` default, which
ships `.bmp` in `ALLOWED_IMAGE_EXTENSIONS` — a format its only decoder cannot
read without an optional ImageMagick module nobody's stock install has. Any
host project that does not override it hits E004 on a plain `pip install
stapel-cdn[images]`. The scaffold override above fixes every project this tool
generates; the library default is stapel-cdn's to fix.

## [0.55.2] — 2026-08-26

### SCHEMA001 stops warning on the correct state

`stapel-api-lint`'s SCHEMA001 demanded that `docs/schema.json`'s
`info.version` equal the package version — and all 24 sibling libs emit
`"0.0.0"` there on purpose, so the rule warned on every one of them. A gate
that reds the correct state is a gate the fleet learns to scroll past.

The convention, now written down and enforced instead of fought: `info.version`
is NOT the contract's version. Every lib leaves `SPECTACULAR_SETTINGS` unset in
its `_codegen_settings.py` so its emitted triad stays byte-identical to the
monolith aggregate's slice, and the aggregate runs on the drf-spectacular
defaults — `info.version: "0.0.0"` with an empty `info.title`. The version a
consumer pins lives in `pyproject.toml` and in the pair's `manifest.json`
(`backend.contract`).

SCHEMA001 therefore now fires on divergence *from* the convention:

* `info.version == "0.0.0"` **and** `info.title == ""` — clean, no finding;
* a lib that writes its package version into `info.version` (`package=` /
  `version=` passed to `get_spectacular_settings`) — flagged, with the
  convention named in the message and the fix stated: drop those kwargs and
  re-emit. This is a real defect, not a cosmetic one — the slice stops
  matching the aggregate byte-for-byte, which is what the per-lib triad exists
  to guarantee;
* anything else (a stale hand-set version, a title beside the placeholder) —
  still flagged, as before.

Still a warning, still promoted by `--strict`. Documented in the linter's
module docstring, the README rule table, `stapel_tools.codegen`'s emitter
docstring, and the `stapel-new-library` MODULE.md template (the scaffold has
no `_codegen_settings.py` of its own yet — geo is the etalon a module copies
when it grows a contract harness, and the template now says what to leave
unset when it does).

## [0.55.1] — 2026-08-26

### What 0.55.0's own CI caught, which is the point of having one

0.55.0 was tagged and never published: its e2e job failed on the generated
frontend, and its test job failed on a test that had never run before. Both
failures are the same class this release is about — code that is correct
against a sibling's WORKING TREE and wrong against what is published — so they
are fixed here rather than waved through.

* **`mode` is required on the published shell.** `@stapel/shell-react` 0.6.0
  declares `readonly mode: ThemeMode` for both `AppShell` and `PublicShell`
  (verified against the 0.6.0 tarball's `.d.ts`), and the optional-`mode` +
  `staff` shell exists only in the stapel-react checkout. Dropping `mode` and
  adding `staff` therefore generated a project that does not typecheck. Both
  emissions now hang off `FRONTEND_SHELL_SELF_THEMING_FLOOR` and the
  `FRONTEND_SHELL_REACT_VERSION` pin: below the floor a generated container
  keeps `mode="light"` and no `staff`; raise the pin to the release that ships
  them and the container changes shape in the same commit. Proven by building
  the generated frontend against the real registry, which is the step that
  failed.
* **A generated project carrying cdn does not boot without libvips.**
  `stapel_cdn.images.E001` fails `manage.py check`, and the URL-resolution test
  that boots a generated project for real had been SKIPPING on every CI run
  this repo ever had — the `importorskip` this release replaced. Its first
  actual run on a runner found it. `pyvips[binary]` is now declared in the
  `test` extra and named in the test's `requires(...)`.

## [0.55.0] — 2026-08-26 (tagged, not published — see 0.55.1)

### `stapel-sibling-lint` — three red releases in one night, as a machine check

On 2026-08-24 stapel-chat 0.5.0, stapel-core 0.44.0 and stapel-notifications
0.17.0 all shipped, all failed on the runner at test *setup* with
`ModuleNotFoundError`, and all were re-released the next morning with no
product change. One defect, three costumes:

* **a plain import** — chat's `tests/test_moderation_seam.py` reached for
  `stapel_moderation` inside a fixture and `tests/test_attachments.py` for
  `stapel_cdn` inside a helper. Neither was named in `pyproject.toml`. Depth is
  the trick: the imports that bit were inside functions and `try` blocks, where
  a module-header grep does not look;
* **a settings string** — core's `override_settings(INSTALLED_APPS=
  ["stapel_realtime"])`. No `import` token on the line, and it imports:
  `setting_changed` reloads the app registry and loads every label for real;
* **a skip that never ran** — `pytest.importorskip("stapel_cdn")`. It never
  failed, and on CI it never ran either, so two cross-module agreement tests
  had been asserting nothing for months without reddening anything.

The fleet develops in ONE virtualenv holding every sibling, so nothing in a
repo can disagree with an undeclared import: pytest is happy, ruff is happy,
review is happy, because a reader cannot see an absence. The new linter reads
for that absence — SIB001 (undeclared import, at any depth), SIB002
(`INSTALLED_APPS`), SIB003 (`importorskip`), SIB004 (a declared sibling behind
a skip guard with no strict flag in CI), SIB005 (a `test` extra nothing uses),
SIB006 (a foreign-owned key in the committed `docs/errors.json` — the same
class one step downstream, where the codegen publishes whatever the generating
venv happened to have installed).

Verified against the repositories it was written from, and those runs are the
fixtures under `tests/fixtures/siblings/`: chat at `v0.5.0` flags 10 errors
(three distributions, none declared) and at HEAD is clean; core at HEAD gives
SIB001 x9 + the SIB002 settings string; notifications at HEAD gives SIB001 x3
(`stapel_translate`, still live) + SIB004 (a declared `stapel_realtime` behind
`importorskip`, in a repo whose workflows set no strict flag).

**The `STAPEL_TEST_STRICT_SIBLINGS` contract**, documented for libs and
scaffolded by `stapel-new-library`: a DECLARED sibling that is not installed is
a FAILURE, never a skip. Unset — a laptop, a fork — it skips with a named
reason; set (CI, always) it fails, because CI installed `.[test]` two steps
earlier and a skip there is the install step lying. Generated libraries now get
the `test` extra, `tests/siblings.py` (`STRICT` / `installed` / `requires`), a
CI step that installs the extra, a `stapel-sibling-lint` step and the flag on
the pytest step.

Dogfooded first: this repo's own suite imported six siblings and declared none
of them, and its three `importorskip`s had therefore never run on any CI run it
has ever had. `pyproject.toml` now carries the `test` extra, `make check` runs
`sibling-lint`, and both workflows install `.[test]` and set the strict flag.

### The e2e installs versions that EXIST on npm

The 0.54.0 publish died on `No matching version found for
@stapel/auth-react@^0.16.1`. Nothing was wrong with the pin: it MIRRORS the
sibling stapel-react checkout, which had 0.16.1 in its tree with the publish
still pending, and npm had 0.16.0. The e2e job is the one consumer for which a
version living only in a working tree does not exist.

`scripts/e2e_npm_pins.py` now runs before `npm install` in both workflows. For
every `@stapel/*` dependency of the generated frontend it asks the registry
whether anything satisfies the declared range — the same resolution
`npm install` performs — keeps the range when something does, and falls back to
the newest published version when nothing does. Every fallback is LISTED by
name (`mirror ^0.16.1, npm has 0.16.0`), because "the pair has not shipped yet"
has to be a line in the log rather than a surprise for whoever generates a
project next; `--strict` turns the listing into a failure for the release path,
where a mirror ahead of npm means the publish order is wrong. Third-party
ranges are never rewritten: a miss on react or vite is a real defect, not a
publish-order fact. As of this release the mirrors ahead of npm are
`@stapel/auth-react` (0.16.1 vs 0.16.0), `@stapel/listings-react` (0.5.0 vs
0.4.0) and `@stapel/search-react` (0.5.0 vs 0.4.0).

### The generated shell stops guessing the theme and starts being told who is staff

`_frontend_templates` emitted `<AppShell nav={RESOLVED_NAV} mode="light" />`
(and the storefront's `<PublicShell nav={nav} mode="light" />`). Both are a
generator answering a question it cannot know: the shell follows the document's
live `data-theme` through `SkinTheme`, and a pinned side overrides the reader's
own setting on every dark deployment. Both `mode` props are gone.

The opposite defect sat next to it: `<AppShell/>` reads no session by design
(the rule that keeps `resolveNav` pure), and takes `staff` from the container —
so with nothing passed, `staff` defaulted to false and the admin section was
drawn switched-off for the very staff who own it. When auth is wired, routes.tsx
now emits a local `AppChrome` that reads `useAuthSessionState()` and hands down
`staff={user?.is_staff === true}` — the same field `AdminGate` refuses on, so
the menu and the screen cannot disagree. Without an auth pair there is no staff
fact to read, and the shell's own default is then the honest answer.

## [0.54.0] — 2026-08-24

### The scaffold ships a FEATURE — `stapel-new-react-lib` reaches etalon parity

> `--no-skin` is the new opt-out. Every pair scaffolded from now on carries a
> default AntD skin, ru/es locales and a nav entry; a pair that is genuinely
> headless by design (billing, calendar, recordings) asks for that with the
> flag and says why in its MODULE.md.

The shared-layer audit measured it: *"every freshly scaffolded pair is
'headless shipped, feature not shipped' on day one"*. The scaffold emitted the
layer a host REPLACES and nothing of the layer a host SHIPS — no `src/default/`,
no `./default` export, no antd peer, `en` only, no guidelines, no phone demo —
so every new pair began as a §54 violation by construction and each one
rediscovered the fix by hand.

`file_plan` now emits, from the auth-react etalon:

* `src/default/<Camel>Panel.tsx` + `index.ts` + `types.ts` — a themed skeleton
  through `SkinTheme` (`@stapel/tokens-antd/skin`), never a local
  `ConfigProvider` (which forks the token bridge per pair) and never a
  `mode = "light"` default (which ignores a dark host);
* `./default`, `./i18n/ru`, `./i18n/es` export subpaths + their own size-limit
  budgets, `antd >=5.20.0 <7` / `@stapel/tokens-antd >=0.6.0` peers, and the
  `tsc` build that emits exactly the paths the exports map names;
* `src/i18n/{ru,es}.ts` with the en floor registered UNDER the locale (a missing
  key degrades to English, never to a raw key) and `test/i18nParity.test.ts` —
  the gate 11 of 19 live pairs had no version of;
* `src/nav/manifest.ts` with a REAL entry (a skinned pair has a component the
  entry can name) rendered from the same dict as `nav-manifest.json`, so
  declaration and projection cannot disagree before `pnpm gen:nav` runs;
* `docs/guidelines.md`, `demo/<Name>Skin.demo.tsx` with a `viewport: "phone"`
  variant, and a harness themed by the same `SkinTheme` a host gets.

Fixed on the way: the demo harness spoke the PRE-§68 token roles (`card-bg`,
`color-text-primary`, …), so a scaffolded pair's demos did not typecheck at
all. Proven end to end — `tsc -p tsconfig.json`, `tsc -p tsconfig.demo.json`
and `vitest run` over a freshly scaffolded probe package are green.

### The nav contract stops failing silently

Three defects, all invisible in the output:

* **`admin.root` was declared by nobody.** gdpr's `admin.privacy` and video's
  `admin.usage` hang from it, so every generated container dropped them as
  orphans — two real screens, no log line. Both containers now declare the root
  when (and only when) a selected pair hangs a screen from it, write its landing
  page, and gate the subtree with `<AdminGate/>`: `user.is_staff` from the auth
  session, REFUSING BY NAME rather than hiding (a menu entry that vanishes
  teaches nobody the screen exists).
* **`requiresAuth` was emitted and read by nothing.** "/app" and "/account" are
  gated as subtrees, but an absolute-path entry is their sibling:
  `auth.qr_confirm` (`surface: "public"`, `requiresAuth: true`) mounted for
  anonymous visitors. Per-route now: `<ProtectedRoute>` in the monolith, inside
  `<MemberGate/>` on a storefront — never "/login", which is where the gate
  redirects.
* **The member container resolved with no audience.** `resolveNav`'s audience
  argument is optional and its default does not filter, so a guest mandate
  inside "/app" got every member entry. The generated `nav.generated.ts` now
  calls `resolveMemberNav`/`resolvePublicNav` — the audience is in the name.

`validate_nav_entries` refuses at GENERATION time: an icon outside the shell's
registry (16 names — an unknown one renders a generic glyph with no error), a
`parentId` no registered pair and no container root declares, and `route.index`
— which is hereby DROPPED from the contract rather than half-implemented
(`resolveNav` copies `route` opaque, the shell's `matchesLocation` ignores it,
and the container decides its own section index).

### The listing composer is wired, not a placeholder

`NAV_ENTRY_MOUNTS["listings.compose"]` emitted a named gap, which meant the
scripted storefront had no way to list anything — a library, not an app. The
cross-pair page is now generated: `useCategoryFeatures` + `<CategoryPickerField>`
from categories-react, ONE `useUploadQueue` bag drawn by `<MediaGalleryField>`
from cdn-react (two queues publish an empty `images_draft` while the photos sit
on screen). The one slot it cannot fill — `renderLocationPicker`, which needs a
geo pair that does not exist — is NAMED on the page instead of silently asking a
seller for a latitude. A selection missing a member pair still falls back to the
placeholder, naming which prop belongs to which pair.

`forms` joins `FRONTEND_REACT_LIBS` (its backend has been selectable since the
module landed; the frontend registry had no entry, so `--modules forms` shipped
a headless backend). No nav mirror yet: forms-react publishes no
`nav-manifest.json`, and a mirror claiming entries a package does not publish is
what the drift gate exists to refuse.

### Composite frontend presets — `--preset shop|classified|booking|social`

A composite backend mounts no URLs: its `preset.py` is a named set of modules.
Its frontend counterpart is the same thing one layer up, so there is no
`@stapel/shop-react` to build — there is `FRONTEND_COMPOSITES`, a table of
member pairs whose expansion (pairs, baked nav bundle with the container roots,
container pages) is COMPUTED by the same functions the generator uses. Members
the fleet has no react pair for yet are printed by name — classified names geo,
moderation and currencies rather than shipping without them quietly.

### Browser WebSocket origins reach the generated stack

stapel-core 0.44.2 gates the cookie branch of a WebSocket handshake on an origin
allowlist and FAILS CLOSED (an empty list refuses every handshake, close 4403;
`manage.py check` reports `stapel_core.jwt.E001`). A cookie is ambient
authority — the browser attaches it to a handshake started by any page, and
sockets have neither the same-origin policy nor CORS in front of them. So:
`STAPEL_WS_ALLOWED_ORIGINS` in both `.env.local` presets and both prod env
templates (with the SPA-on-another-site `JWT_COOKIE_SAMESITE=None` + Secure pair
documented beside it), a working default in `dev.py` for a native Vite run, and
the core pin moved to 0.44.2 — a scaffold may not emit a setting the library it
pins has never heard of.

## [0.53.0] — 2026-08-24

### `stapel-authz-lint` — the "credentials verified, authorization never asked" gate

> **A NEW GATE. `stapel-verify` now composes a sixteenth linter, so a project
> that upgrades stapel-tools can go red on code that has not changed.** All
> five rules are new checks, four of them errors. If your pipeline turns red
> on this upgrade, read the finding before waiving it: the class it describes
> shipped a full authentication bypass in stapel-core and stayed live for
> months, invisible to a green suite. Per-rule escape is
> `# noqa: AUTHZ00N <reason>` on the line; per-surface escape is the
> `stapel-lint.toml` profile (`[waivers]` takes a rule id and a written
> reason). Both leave a record; skimming past a red wall does not.

On 2026-08-24 stapel-core shipped five security releases (0.38.0-0.43.0) for
what turned out to be **one defect class wearing five costumes**: every place
where the code proved *who you are* and then never asked *what you may have*.

`JWTCookieLoginView` is the admin login view — its template is
`admin/login.html`, its redirect target is the admin index — but it named no
`authentication_form`, so Django used the plain `AuthenticationForm`, which
checks `is_active` and nothing else. `form_valid()` then called `login()`,
`create_tokens()` and `set_jwt_cookies()` with no staff check anywhere in its
body. Any active account's own password minted a fleet-wide JWT pair, walking
past a consumer's password-login gate, its lockout service, its TOTP step-up
and its tracked-session creation. The file *did* read `is_staff` three times.
All three sat in `dispatch()`'s already-authenticated branch, none on the
minting path — so every file-level grep called it safe. It was not.

Four more of the same shape, one layer down: a refresh endpoint re-minting
from a presented token's own up-to-7-day-old claims; two `get_user()`
overrides that silently dropped the `user_can_authenticate()` check
`ModelBackend.get_user` performs, so a deactivated account kept a live session
for the life of its session cookie; and both blacklists writing through
`django.core.cache.cache`, whose real key comes from the *deployment's*
`KEY_PREFIX` — `auth` wrote `auth:1:jwt_blacklist:<jti>` while `profiles` read
`stapel_profiles:1:jwt_blacklist:<jti>`, making "log out everywhere" a
per-service illusion for months. That last one is what made the login bypass
unrecoverable while it was live.

Every one of the five was found by a human reading code. **None was found by a
test**, because each component's own suite was green: the login view did log
people in, the refresh endpoint did return a token, the blacklist did
blacklist. The defect lived in what was *not* written, and nothing in the
fleet read for absence. Five point fixes would have closed five instances of a
class that has more instances. This is the class, as a machine check.

| rule | level | what it holds |
|---|---|---|
| AUTHZ001 | error | a `LoginView` subclass defining `form_valid` must either name an `Admin*` authentication form (class attribute or `get_form_class`) or read authorization inside `form_valid`'s **own body** — a gate in a sibling method is not on the minting path |
| AUTHZ002 | error | `create_tokens`/`set_jwt_cookies` in a function that also calls `login()` or `form.get_user()` needs an authorization read **earlier in the same function**. A token outlives the request that minted it, so a check after the mint is a log line |
| AUTHZ003 | warning | an explicit `refresh_access_token(x, None)`. Since core 0.39.0 the django-layer default IS the database loader, so the bare call is the safe form and only the typed-out `None` is flagged: it has to be a decision, not an omission |
| AUTHZ004 | error | a `get_user()` **method** override returning `objects.get()` needs an `is_active`/`user_can_authenticate` check — it resolves `request.user` on every request after the one that authenticated |
| AUTHZ005 | error | a revocation/blacklist entry read or written through `django.core.cache.cache` instead of `stapel_core.core.revocation_store.revocation_cache()` |

**The control that proves the rules are not inverted.** Run against
`stapel-core` at `v0.37.0` — the last tag before the fixes — the linter reports
12 errors: AUTHZ001 and AUTHZ002 on `django/jwt/login_views.py`, AUTHZ004 on
both `backends.py` and `session.py`, and AUTHZ005 on all four
`TokenBlacklist` methods plus the three user-blacklist functions. Run against
`HEAD` (0.43.0) it reports **zero errors**. A rule that fires on the remedy
and not on the defect is inverted, and this pair is the assertion that it is
not; `tests/test_authz_lint.py` carries the same pair as a fixture so it
cannot rot.

50 tests. Every rule ships a positive (the defect as it was actually written),
a negative (the shape core actually shipped as the fix), and at least one
**near-miss** — because a security linter that cries wolf gets suppressed and
is then strictly worse than no linter. The near-misses are drawn from the
fleet, not invented: `self.client.login(...)` in a test suite is not
`django.contrib.auth.login`; `SSOLoginView(APIView)` in stapel-auth is named
like a login view and is not one; a `cache.clear()` under a docstring that
mentions the blacklist is not a revocation write; and a `LoginView` subclass
whose only `is_staff` reads sit in `dispatch()` **must** fire, since that is
the shipped defect verbatim.

**What the rules cannot catch, on the record** (README carries the full list):
recognition is syntactic — no import resolution, no cross-module call graph,
no dataflow — so an authorization helper imported from another module reads as
absence, while a same-module predicate is followed one fixed-point hop.
AUTHZ001 keys on a base class name ending in `LoginView`, so a credential view
on `APIView` is invisible to it. AUTHZ002 stays silent on a mint with no
credential call in the same function (a DRF password-reset/OTP flow is the
intended grant, ~15 such sites in stapel-auth), which also means a bypass
split across two functions is not seen. "Before the mint" is source order, not
execution order. AUTHZ003 sees a literal `None`, never a runtime value.
AUTHZ004 covers `objects.get()`, not `filter().first()` or a manager method.
AUTHZ005 reads the enclosing function/class and the call's own identifiers and
strings — deliberately not prose — and does not follow a raw django_redis
handle taken through `cache.client`.

### Also

- `stapel-verify`'s composed roster is 16 linters; `stapel-authz-lint`
  declares surface `python`, so `stapel-lint.toml`'s existing switch governs
  it like every other Python-surface gate.
- New console script `stapel-authz-lint`.
- `# noqa:` parsing in this linter reads the first token of each
  comma-separated part, so `# noqa: AUTHZ001 - storefront login, not admin`
  suppresses. Every one of these rules asks for a written reason; a parser
  that then refused to read the line would be arguing with its own advice.
- The generated `AGENTS.md` names the AUTHZ codes in its verify section.

## [0.52.0] — 2026-08-24

### `stapel-disk` — a lifecycle for build/disk, because the machine died twice

Twice in one night the fleet's workstation reached **0 bytes free**. Nothing
failed in a way anyone could act on: an in-flight image build died mid-layer
on an opaque `ENOSPC`, the OrbStack daemon dropped its socket, and from then
on *every* shell tool on the host returned an EOF. Measured immediately after:

| | total | active | reclaimable |
| --- | --- | --- | --- |
| local volumes | 205 | 18 | **27.9 GB (93%)** |
| images | 99 | 30 | 12.4 GB (62%) |

The obvious hypothesis was that studio's e2e leaks its per-project resources,
and it does — `studio-vol-e2e-2f3f7a8c` and six `studio-vol-smoke-*` volumes,
each with its `studio-net-*` bridge, still on the engine weeks after the runs
that made them. But that is 13 objects, not 27.9 GB. The bulk was elsewhere and
had the same shape: **131 anonymous PostgreSQL data directories (~45 MB each)
created inside one 72-hour window**, by a migration-test script that starts
`postgres:10` and tears it down with `docker rm -f` *without* `-v`. The image
declares `VOLUME /var/lib/postgresql/data`, so every single run left a PGDATA
behind. Same defect, two sites: something creates a docker resource and nothing
owns its death.

A cleanup command would have bought one night. This is the mechanism instead,
and it lives in stapel-tools because it applies to everything in the fleet that
builds an image.

**`stapel-disk guard`** — preflight. It runs *before* the build, compares free
space against a threshold (`--min-free-gb`, `STAPEL_DISK_MIN_FREE_GB`, default
15 GiB) and refuses with the free space, the threshold, the shortfall and the
exact reclaim command. A refusal you can act on beats an ENOSPC at layer 7 of 9.

**`stapel-disk reclaim`** — tiered, and explicit about its limits. Tier 1
(always, safe to automate): build cache, dangling images, stopped containers.
Tier 2 (`--images`, opt-in): unreferenced images. **Volumes: never.**
`docker volume prune` and `docker system prune --volumes` are refused by this
tool at every tier, and the refusal says why — the studio's `project-repos`,
every stack's `db-data` and the snapshot volumes are named volumes, and a
blanket prune deletes the owner's data while reporting it as reclaimed space.
A test asserts that no argv this command can emit is capable of removing a
volume, so the rule cannot be relaxed by accident.

**`stapel-disk reap`** — the actual leak fix. It removes only resources that
*identify themselves* as throwaway: the `stapel.ephemeral=true` label, or an
explicit name pattern for the pre-label generation. Two guards stand in front
of the owner's data — a pattern needs four literal characters before its first
wildcard (`--pattern '*'` is refused, not obeyed), and every individual
resource is re-checked against the contract immediately before removal.
`--dry-run` lists the matches and the count of resources inspected and left
alone.

**`stapel-disk doctor`** — free space, reclaimable per tier, orphan counts. The
state made visible before it is fatal.

### Generated projects inherit the guard

`MONOLITH_MAKEFILE` gains `disk-guard` / `disk-doctor` and now carries guarded
`build` / `up` / `down` targets over `docker-compose.local.yml`;
`MINIMAL_MAKEFILE` gains `disk-guard` / `disk-doctor`. Both degrade loudly
rather than silently when `stapel-tools` is not installed. Threshold per
project: `make build DISK_MIN_FREE_GB=25`.


## [0.51.0] — 2026-08-24

### The library scaffold inherits the core serializer seam instead of embedding one

`stapel-core` 0.37.0 shipped `SerializerSeamMixin` + `StapelAPIView` in
`stapel_core.django.api.views` — extracted because twenty-three modules had
each hand-written the same four-line mixin, and the twenty-fourth definition
was this template. A scaffold that keeps embedding a copy is not a leftover:
it is the machine that mints the twenty-fifth. Generated `views.py` now does
`from stapel_core.django.api.views import StapelAPIView` and the example view
inherits it (`self.serialized_response(...)` in place of the hand-rolled
`StapelResponse(response_cls(dto))`); the scaffold's stapel-core floor moves
`>=0.29.0` -> `>=0.37.0`, since a library inheriting the primitive must pin
the release that ships it. Generated MODULE.md documents the inherited seam
rather than a local one. The existing end-to-end gate — the generated repo's
own pytest suite, run for real — covers the new import.

Removing the local copies from the 21 libraries that already carry one is a
separate wave; this change only stops new ones from being created.

### `stapel-api-lint` — the classifier the HTTP surface never had (§60, api-versioning.md §3)

Everything around this gate already existed and none of it closed the hole.
The contract pipeline emits `docs/schema.json` and checks it is byte-identical
to the committed copy — a drift gate says the file *changed*, never that the
change breaks a caller. Semver discipline says "minor = breaking" — but
nothing decided whether an HTTP diff was breaking; the author did, from
memory, at release time. Measured on the fleet the first time it ran:
`stapel-listings` 0.6.2 → 0.7.1 made `geohash_draft` required on POST and PUT
`/listings/api/v1/listings/` and shipped it with no upgrade record — six
request-side breaking changes nobody had a mechanism to notice.

API001 holds a breaking diff to BOTH a sufficient version bump and a
`docs/UPGRADE.json` `kind: api_change` record. API002 forbids reshaping `vN`
in place — `vN+1` goes beside the frozen one, and `urls.py` must still mount
`urls_vN.py`, because a version in the schema but not in the URLconf is
documented rather than served. API003 refuses to let a version disappear
before its `x-stapel-sunset` date, or with no sunset ever declared. SCHEMA001
(warning) reports `info.version` still carrying the drf-spectacular
placeholder `"0.0.0"` instead of the package version.

Required-status is read per direction, which is the difference between a gate
people use and one they route around: optional→required breaks a REQUEST,
required→optional breaks a RESPONSE, and the opposite flip on each side is a
strengthening that stays additive. Nullability reads the same way. Enums are
open by default (adding a value is additive); `x-stapel-closed-enum` marks the
role/permission/billing vocabularies where an old client's exhaustive mapping
is a security answer, not a display glitch.

No `oasdiff` dependency: the rule set is five bullets wide, and the point is
that the classifier agrees with a written policy rather than with another
tool's idea of compatibility. Composed into `stapel-verify` (15 linters now),
which forwards `--base-sha` as the schema baseline; on the `python` surface,
so a project that turns that surface off is ungated here on the record.


## [0.50.2] — 2026-08-24

`stapel-verify`'s closing line counted linters that never ran: "All clean
across 15 linters" printed directly under "9 of 15 linters did not run" is the
exact false reassurance the per-project lint profile (0.50.0) exists to
prevent — a legacy project with most surfaces on `native`/`off` would end its
gate on a sentence claiming coverage it did not have. The line now counts what
actually ran and says so: "All clean across 6 linters that ran".

## [0.50.1] — 2026-08-24

### SUR002 asks about the displaced symbol, not about one replacement's name

`stapel-core` publishes `HasWorkspaceMandate` and `HasWorkspaceMandateIfScoped`
with an identical `instead_of` list, and which of the two a view takes is a
decision the project makes per view: the strict class for a product view, the
scoped one for a library view a single-tenant host also mounts — that class's
own docstring says exactly that.

`check_instead_of` silenced per displacing ENTRY (`entry["name"] in
seen_names`), so a project that adopted the strict sibling and documented why
it refused the scoped one was still reported for the same two displaced
symbols, by the sibling it had correctly declined. Measured on a client backend: two
SUR002 errors on views that are right as written, whose only routes to green
were a weaker gate or a silenced rule — the two outcomes the SUR family exists
to avoid.

The unit is now the displaced symbol: a symbol is answered for when the
project uses ANY published replacement for it, and a finding names every
sibling it could have taken. The incident state — a project that has never
heard of any replacement — is unchanged and still fires.

## [0.50.0] — 2026-08-24

### A legacy project can be gated by ITS OWN linters — `stapel-lint.toml`

Every linter `stapel-verify` composes encodes a *stapel* contract. Against a
project stapel generated, all fourteen are fair. Against an **imported legacy
project** none of them is: a Django shop that never heard of `stapel_core`
trips R-codes, SWAP-codes and CFG-codes in the hundreds on its first commit,
not one of which describes a defect — they describe the project not being a
stapel project. A pipeline that runs the arsenal there produces exactly one
thing: a permanently red gate the operator learns to skim past, which is
strictly worse than no gate, because it is ungated *and* unrecorded.

New `stapel_tools.lint_profile`: a project-root `stapel-lint.toml` declaring
one **mode per surface** (`python`, `frontend`, `docs`, `i18n`, `deploy`) —
`stapel` (the arsenal), `native` (the project's OWN `ruff`/`eslint`/whatever
IS the gate) or `off`. An absent file means `stapel` everywhere, so every
generated project is bit-for-bit unaffected.

The unit is a surface, not a linter, because that is the unit an operator can
reason about: "this project's Python is gated by its own ruff" is a decision;
"ADO002 off, ADO003 on" is a configuration accident waiting to happen.
Individual rules stay reachable through `[waivers]`, one id at a time, each
with its written reason — the same shape as
`STAPEL_SECURITY_CHECK_WAIVERS`.

Three rules keep it from becoming a silent kill switch:

* `off` without a `reason`, `native` without a `command`, or a waiver with an
  empty reason **raises** `LintProfileError` — the gate stops and names the
  line. A malformed profile must not degrade into "run everything" (a
  surprise red wall) or "run nothing" (a silent ungating);
* every non-`stapel` surface still emits a report line carrying its mode and
  reason, in the human table and in `--json`, next to a `profile` block —
  what was *not* checked is as visible as what was, including a waiver that
  matched nothing this run;
* a `native` command is a shell command out of the tree under inspection, so
  it runs only under the new `--run-native` flag. Studio's sandbox passes it
  (it already runs the project's own `make controls` there); a bare local run
  of an untrusted checkout does not, and reports the surface as
  declared-but-not-run rather than green-by-omission.

A native gate's exit code is the verdict and its output tail is the evidence.
stapel deliberately does not parse another tool's format — the coder loop
never needed it to, it already reads `make controls` tails the same way.

`verify.COMPOSED_LINTERS` is now the declared, introspectable composition
order (`verify_project` asserts its own list against it), and every composed
linter must carry a surface in `LINTER_SURFACES` — a linter absent from that
map would run under a profile that says the surface is off, which is the one
failure mode a switch like this must not have.

### `assemble_scaffold`'s `check` gate finally sees 0.49.0's billing hatch

0.49.0 wrote `ALLOW_UNCONFIGURED_PAYMENT_PROVIDER=1` into the DEV env and
stopped there — but the `check` gate, the one place that proves a generated
tree boots at all, read `.env` only. A studio-generated monolith selecting
billing therefore still went `SCAFFOLDING -> FAILED` on E104: the exact
outcome 0.49.0 set out to prevent, at the exact place it mattered.

The gate's env is now `.env` plus the keys `.env.local` **adds**. Additions
only, in that direction, because `.env.local` also re-declares `SECRET_KEY`
and `POSTGRES_PASSWORD` as committed dev placeholders, and letting those win
trades E104 for `stapel_core.prodguard` E001/E002 — a different false red,
not a fix. The prod guard is untouched: `.env`/`.env.example` carry no hatch,
so `deploy/check-env.sh` and a real prod boot behave exactly as before.

## [0.49.0] — 2026-08-24

### A generated project can select stapel-billing and still boot in dev

`stapel_billing.E104` is a deliberate prod guard: an unconfigured payment
provider must never boot silently and answer checkout/portal/cancel with
fabricated placeholders. The library was never the defect. The scaffold was:
a generated project that selected billing with no Stripe key could not even
run `manage.py check`/migrate locally, because E104 fires regardless of
environment — there was no dev/prod split for it to hide behind.

The fix lives entirely in env emission, not in stapel-billing. When billing
is selected with no `STRIPE_SECRET_KEY` supplied at generation time, the
generated DEV env opens stapel-billing's own escape hatch —
`ALLOW_UNCONFIGURED_PAYMENT_PROVIDER=1`, with a comment explaining it answers
with dev placeholders (W104) and must never leave a developer machine:
`.env.local` for monolith, `.env`/`.env.example` for minimal (one env file,
not a pair — the same file every other dev-only default here, SECRET_KEY and
DEBUG included, already relies on the operator to harden before
`DJANGO_ENV=prod`). The monolith/microservices PROD template
(`.env.example`) never carries that flag; it gets a commented
`# STRIPE_SECRET_KEY=` placeholder instead, so E104 still fires at prod boot
until the owner configures real keys. That split IS the prod guard.

### STAPEL_LIBS completeness: stapel-docs, stapel-forms, stapel-moderation

All three shipped with a full MODULE.md/CONFIG.MD/urls.py surface and a PyPI
release but were never added to the registry `create_project`/
`assemble_scaffold` read from — a selection naming any of them silently fell
through `assemble_scaffold`'s "unknown lib" path instead of generating a
working project. Onboarded following the second-wave shape: each mounts bare
at its own `/<mod>/` prefix (v1 canon already baked into each library's own
root URLconf), `forms` carries the same hard `attributes` dependency its
pyproject.toml already declares (a form's schema IS a list of
stapel-attributes FeatureDefs), `docs`/`moderation` depend on stapel-core
only. Their GDPR participation (`docs` on the erasure-request protocol,
`forms`/`moderation` on the in-process `GDPRProvider`) needed no registry
changes at all — `stapel_tools/_gdpr_owners.py` reads it straight from each
library's own source, by design (0.48.0).

## [0.48.0] — 2026-08-24

### The gdpr data-owner inventory is derived from the selection, not asked for

stapel-studio's scaffold-assembly task calls
`assemble_scaffold(slug, libs=[...], config=None)` — no per-module config,
because a static assembler has nobody to ask. Every selection containing
`gdpr` died there on this repo's own gate: "required module settings are
missing", `STAPEL_GDPR["DATA_OWNERS"]`. That is one e2e wall and seven unit
failures in studio, and the fault was here: the generator installed
`stapel_gdpr` plus the libraries that hold the data, and emitted no inventory
tying them together.

Asking the caller was never the answer. `DATA_OWNERS` is not an opinion — it
is a FACT about the selection, and every participating library already
publishes it. `stapel_tools/_gdpr_owners.py` reads it, and
`create_project`/`new_service` emit the map plus a dated
`DATA_OWNERS_VERSION` into the generated settings, with the law written
beside it: an erasure is only proven complete when every store listed there
returns a receipt, so a store missing from the map is never asked, never
waited for, and the closure reports DELETED while the data is still on disk.

Two participation shapes are read, both from the library itself:

* the erasure-request contract — a library that ships
  `schemas/consumes/gdpr.erasure.requested.json` and declares
  `OWNER`/`SUBJECT_TYPES` (or `GDPR_OWNER`/`GDPR_SUBJECT_TYPES`) in its
  `erasure.py`/`gdpr.py`. This is ADO005's detection exactly, IMPORTED from
  `adoption_lint` rather than forked, so the linter and the generator can
  never disagree about who an owner is;
* the in-process `GDPRProvider` — `apps.py` registers a provider class of the
  library's own and the class carries a `section`. Leaving these out is not a
  cosmetic gap: stapel-gdpr's `gdpr.E002` refuses to boot on a registered
  provider absent from the map, so a `gdpr`+`chat` project would have failed
  `manage.py check` just as surely as an empty inventory did.

Where both apply the erasure contract wins — it carries the real subject
types, and the two declarations agree on the name by design. Names are the
libraries' own and are not package names: `stapel-cdn` answers to `media`,
`stapel-profiles` to `profile`, `stapel-translate` to `translations`. A
library that plainly participates but whose constant cannot be read is a hard
generation failure naming that library — never a guessed name and never an
example placeholder, because a guessed owner is the silent-retention defect
with a different spelling. `stapel-gdpr` itself is not an owner: it registers
whatever `GDPR_PROVIDERS` names, not a store of its own.

A caller-supplied inventory is never overwritten — an operator who wrote one
knows about stores this generator cannot see (search indexes, warehouses,
third-party processors). Nothing is invented when no selected library owns a
store: an empty map is the exact state `gdpr.E001` fires on, so the
required-settings gate still refuses, with the fix attached.

`tests/test_assemble_scaffold.py::TestFourLibProof` now runs with no config
at all — studio's call shape — and its `manage.py check` gate is what proves
the derived map right.

## [0.47.0] — 2026-08-23

### Nav mirror drift closed, gdpr-react and video-react registered

`tests/test_nav_manifest_sync.py::test_the_live_mirror_is_in_sync` had gone
red: `create_project.FRONTEND_REACT_LIBS` pinned nine published pairs behind
the wave that actually shipped. Every pin now matches the live npm registry
— billing 0.7.1→0.8.0, categories/chat/listings/reviews 0.2.0→0.3.1,
cdn/search 0.2.0→0.3.0, `FRONTEND_SHELL_REACT_VERSION` 0.5.0→0.6.0,
`FRONTEND_REACT_CORE_DEPS["@stapel/core"]` 0.15.0→0.17.0, and
`FRONTEND_IMAGE_VERSION` 0.2.0→0.3.0 (auth, attributes, calendar,
notifications, profiles, recordings and workspaces were already current).

Two new pairs join the registry, each with its nav mirror copied
byte-exact from the sibling `stapel-react` checkout's `nav-manifest.json`:
`gdpr-react` 0.1.0 (`account.privacy` under the member account menu,
`admin.privacy` under the admin menu) and `video-react` 0.1.0
(`admin.usage`, call-metering usage under the admin menu). Their `default`
components (`PrivacyPane`, `PrivacyAdminPane`, `ScopeUsagePane`) take no
required props, so each gets an empty `NAV_ENTRY_MOUNTS` recipe alongside
the other zero-prop screens.

Registering gdpr as a react-paired module retired the two frontend-scaffold
regression tests that used it as their "genuinely pairless" example
(`test_only_non_react_paired_libs_produce_the_prior_clean_shell`,
`test_no_flags_no_nav_module_scaffold_is_byte_identical_to_app_tsx`) —
both now use `currencies`, which still has an empty `requires` list and no
published react pair, matching the precedent already set when
`attributes-react` shipped and the pairless-lib test moved to `vault`.

## [0.46.1] — 2026-08-23

### nginx cache/frontend-delivery lints now read `*.inc` route tables

The storefront wave's fleet read found the actual defect: `stapel-nginx-
cache-lint` and `stapel-frontend-delivery-lint` both globbed only
`service-configs/nginx*/**/*.conf(.template)`, so a fleet whose whole route
table lives in an `include`d fragment (a client fleet's
`service-configs/nginx/locations.inc`, shared verbatim between the plain-HTTP
and TLS server blocks) got ZERO coverage from either gate — every `location`
block, and the cache-canon headers on it, went unread. `stapel-verify`
printed "no issues" having checked nothing.

Both lints' `CONF_GLOBS` now include `*.inc` alongside `*.conf` and
`*.conf.template`, for every layout each gate already recognized
(`service-configs/nginx*/`, `nginx/`, and — frontend-delivery-lint only —
`deploy/nginx/`). The overlapping portion of the two gates' globs, which had
already drifted apart once (frontend-delivery-lint gained `deploy/nginx/`
and cache-lint gained the bare `nginx/*.conf` client fix, each without
the other), is now one constant: `frontend_delivery_lint.CONF_GLOBS` is
`nginx_cache_lint.CONF_GLOBS` extended with the `deploy/nginx/` patterns,
instead of a second hand-maintained copy.

Verified read-only against a real client fleet checkout: `locations.inc`
and `proxy-headers.inc` are now discovered (previously only `nginx.conf`
was), 17 `location` blocks in `locations.inc` are now parsed and checked by
`stapel-nginx-cache-lint` (previously 0) — the fleet's cache canon is
compliant, so the finding count is 0 both before and after, but the "0" now
means read-and-clean rather than never-read.

## [0.46.0] — 2026-08-23

### ADO005 — an installed gdpr data owner that cannot answer an erasure

The deletion-lifecycle wave (`tasks/deletion-lifecycle-design.md` §2) built
one machine: an erasure request fans out to every declared data owner, and
the request is only DELETED when each owner sends a receipt. The inventory
that started the wave found the failure mode this gate exists for — two
owner libraries installed, migrated and healthy in a live fleet, and
unreachable: nothing in their deploy ran a `consume_actions` process, and
one of them was absent from `STAPEL_GDPR["DATA_OWNERS"]` besides. Neither
gap fails a test, a boot, or a health probe. The first makes every request
against that owner run out its clock as a TIMEOUT; the second is worse —
the orchestrator never creates a part for an owner it does not know, so the
request reaches DELETED with that owner's rows untouched. A receipt for work
nobody did.

`stapel-adoption-lint` now reads the two obligations that make an installed
owner a reachable one, for every library in `INSTALLED_APPS` that ships
`schemas/consumes/gdpr.erasure.requested.json` (shipping the consume-contract
IS the declaration of participation — no second registry to keep in sync):

1. **A consumer runs in this service's deploy — when the service's actions
   ride a broker.** `STAPEL_COMM["ACTION_TRANSPORT"]` decides: in-process
   delivery (stapel-core's default, and every monolith) calls the handler in
   the emitting process, so no consumer process exists to look for and none
   is demanded. The toolchain's own e2e generated project was the first thing
   this rule met, and it was right to stay silent there. The compose fragment is
   located the way the rest of the toolchain locates deploy files: the
   project's own `docker-compose*.yml` for a monolith, and for a fleet
   service the sibling `<svc>.yml` next to `services.conf` — the layout
   `scripts/verify_boot_contract.sh` walks. A service's OWN fragment is the
   whole answer there; reading the root stack would let one service's
   consumer certify all the others. Commented lines do not count (the
   emitted fragment ships a commented `serve_functions` worker, and a gate
   satisfied by a comment is a gate that lies).
2. **The gdpr host lists the owner, with the subject types the library
   claims.** The owner name and its subject types are read from the
   library's own `erasure.py`/`gdpr.py` — `OWNER`/`SUBJECT_TYPES` or
   `GDPR_OWNER`/`GDPR_SUBJECT_TYPES`, both spellings live in the fleet —
   through the indirections real libraries use (`SUBJECT_TYPES` as a tuple
   of module constants, `OWNER = SomeProvider.section`). The name is never
   guessed from the package: `stapel-cdn` answers to `media`,
   `stapel-profiles` to `profile`. The host is this service when it installs
   `stapel_gdpr`, otherwise the sibling service in the same fleet that does.
   Both the 0.5.0 map and the legacy plain list (which means `["account"]`)
   are read, so an owner claiming `workspace` under a legacy list is a
   finding, not a silent pass.

Each half is skipped with a stderr note when its input is not discoverable —
no compose file at all, no service running `stapel_gdpr`, a computed
`STAPEL_GDPR`. Unreadable is not the same as missing, and this linter does
not invent findings out of what it could not parse.

Module docstring documents the rule and its parsing limits; `stapel-verify`
composes it unchanged (ADO-codes). Covered by 15 tests over a fixture fleet
(`services.conf` + `svc-app/` + `svc-app.yml` + a `svc-gdpr` host): missing
consumer, commented consumer, owner absent from `DATA_OWNERS`, subject type
not claimed, legacy list form, an owner name that differs from the package
name, both constant spellings, indirect constants, a non-owner module, the
monolith shape, and each skip note.

### The library CI template installs the extras its tests need

Two library releases were burned in one day (0.14.0 and 0.16.0 of two owner
libs) on the same defect: a beat-schedule test imported `celery`, CI had
installed the base package, and the suite failed at COLLECTION — green code,
red run, a version number spent to find out. The class fix belongs to the
template, not to the two repos that hit it:

* `_library_templates.CI_YML` — the install step no longer reads
  `pip install ".[all]" || pip install .`, which hid a genuine resolution
  failure behind its own fallback. It now asks `pyproject.toml` whether an
  `all` extra is declared and installs `.[all]` or `.` accordingly, so a
  broken extra fails loudly and a package without extras is unaffected.
* `_library_templates.TEST_PING` — the scaffold suite ships the documented
  pattern for the case that has no extra to install: a periodic callable is
  plain Python any scheduler can invoke, the `crontab` the factory builds is
  not, so the test guards it with `pytest.importorskip("celery")` rather
  than widening the package's runtime dependency to make a test pass.

**Existing libraries: re-sync your `ci.yml` install step.** The step is not
regenerated for you (most repos have since added steps of their own). Print
the canonical block and replace the `- name: Install` step with it:

```sh
python -c "from stapel_tools import _library_templates as T; \
  b = T.CI_YML.split('      # Optional dependencies')[1]; \
  print('      # Optional dependencies' + b.split('      - name: Lint')[0])"
```

Find the repos that still carry the old step:

```sh
grep -rl 'pip install .*\[all\]" || pip install' ~/Projects/stapel/*/.github/workflows/ci.yml
```

## [0.45.0] — 2026-08-23

### A public storefront container is now generated, not written by hand

`stapel-frontend-repo-init --surface public --pairs <csv>` writes the SOURCE
half of a split-repo frontend, next to the delivery half it already wrote.
Before this, a microservice fleet's frontend repository got a Dockerfile, a
publish script and a CI job — and not one line of React — so the container
(providers, route tree, access gate, nav resolution) was hand-written per
product, and every copy drifted from the pairs it mounted.

What it emits, and what each piece is FOR:

* `src/modules.tsx` — one runtime, one provider and one catalogue per pair,
  `baseUrl` `/<key>/api/v1/`, a single `<StapelProvider>` carrying every
  client. It reads an L0 pair (no client, no provider — `@stapel/attributes-react`,
  whose backend has no HTTP surface at all) off the registry's shape rather
  than off a flag someone has to set.
* `src/mandateSource.ts` — this container's `MandateSource`, so the mandate
  axis works without `@stapel/workspaces-react` (mounting the multi-tenant
  metaphor inside an anonymous marketplace to answer one boolean). Every arm
  of `MandateState` is produced by a named branch, and the arm that is NOT
  produced — `"guest"`, a principal a storefront has no way to be — says so in
  writing, because a reader has to tell "impossible here" from "forgotten".
* `src/nav.generated.ts` — the installed manifests plus the container's own
  `account.root`, resolved through `resolvePublicNav`/`resolveMemberNav`.
  Never `resolveNav(…, {audience})`: the option is optional and its default
  does not filter, so a container that forgets it mounts every member screen
  and every one of them answers 403.
* `src/routes.tsx` — `<PublicShell/>` as the layout route, public routes as
  siblings, `/account` and the absolute member routes inside `<MemberGate/>`.
* `src/MemberGate.tsx` — `matchMandate`'s five arms, each rendering something
  DIFFERENT and none of them nothing: `<Outlet/>`, `/login?next=`, a skeleton
  for the wait, and an explained error with a retry for the outage. An outage
  deliberately does not redirect to sign-in — bouncing someone to a login form
  because a backend hiccuped tells them they are logged out when they are not.
* `stapel.theme.json` + `gen:tokens`, `stapel.nav.json`, `reserved-paths.json`
  (never a bare module root — `location /listings` is a prefix match, and a
  bare rule makes a listing page answer JSON), `vite.config.ts` with the
  fleet's sub-surface proxy table, `eslint.config.js` that actually POINTS the
  two data-driven guardrails at data, and the dist-carrier delivery half.

**A declared screen the generator cannot honestly mount gets a page that NAMES
the absence** — the entry id, the component, the package and the exact prop
names — never a broken mount and never silence. Two things trigger it today:
a cross-pair slot (`ListingComposerPage` needs the chosen category's feature
schema, which lives in another pair; passing `[]` would not read as "not wired
yet", it would read as "this category has no attributes"), and a deployment
fact the generator was not told (`--doc-type`, the search doc type — a guessed
one sends every search to a type the backend refuses, from a page that looks
perfectly wired).

`--realtime` is a documented switch, not a silent one: there is no
`@stapel/realtime` package (stapel-realtime is a Python library; its browser
half is not built), so the flag turns on `@stapel/chat-react`'s OWN socket
transport and the generated README says exactly that. Without it the chat
runtime is given `realtime: { socketUrl: null }` — the WSGI answer, stated
rather than discovered.

### `stapel-new-react-lib` enrolls a pair in the nav contract from its first commit

The scaffold now writes `src/nav/manifest.ts` and `nav-manifest.json`, and
enrolls the pair in the root `gen:nav`/`gen:nav:check` aggregates —
`NAV_PACKAGES` and the enrollment are the same list, because the driver
rebuilds the monorepo's root aggregate on every run. Appending an invocation
while leaving the existing lists alone would make the aggregate depend on
which invocation ran last.

The entry list starts EMPTY, and that is the honest shape: a fresh pair ships
no `./default` subpath, so any entry would name a component that resolves at
the CONTAINER's import — two repositories from the mistake. The emitted JSON
is byte-identical to what `gen-nav-manifest.mjs` writes, so a freshly
scaffolded pair is already green under `pnpm gen:nav:check`; a scaffold whose
first act is to redden a gate is one everyone learns to run with the gate off.

### The nav-manifest drift gate was wired into nothing, and now is

`scripts/check_nav_manifest_sync.py` has been in this repo since the
scripted-navigation wave with no Makefile, no CI step and no hook calling it.
The mirror it guards had drifted accordingly: `@stapel/auth-react` pinned at
0.10.1 against a published 0.16.0, with `auth.qr_confirm` missing from the
mirror entirely — and every scaffolded project inherited the stale menu.

* `make check` (new `Makefile`) and a CI step now run it; it reads the sibling
  checkout through `$SIBLING_ROOT`, the same convention the generated `gen:*`
  invocations already spell as `${SIBLING_ROOT:-..}`.
* A registered pair whose real `nav-manifest.json` is MISSING is now a
  failure. It used to be a silent skip, which is the exact shape of the bug
  the gate exists for.

### Fixed: a CONFIG.MD recovery test that pinned a snapshot of another repo

`test_recovers_lib_list_core_first` asserted `["core"]` because core was the
only lib shipping a CONFIG.MD — and said so in a comment that added "the
mechanism generalizes the moment a lib ships its own". stapel-gdpr now does,
and the snapshot went red on a change in another repository. The assertion is
now the invariant (core first, the rest sorted, a lib comes back if and only
if it contributed a section), which cannot rot when the next lib ships one.

### `FRONTEND_REACT_LIBS` re-pinned against the live registry, and seven pairs added

`attributes`, `categories`, `cdn`, `chat`, `listings`, `reviews`, `search` join
the registry with their pinned minors and their nav mirrors; `auth` 0.10.1 →
0.16.0 (plus the `auth.qr_confirm` entry), `profiles` 0.12.0 → 0.18.2,
`notifications` 0.6.0 → 0.9.1, `billing`/`calendar`/`recordings`/`workspaces`
to their published minors, `@stapel/core` 0.11.0 → 0.15.0 (the mandate seam
and the repeated-query-key encoder the wave-4 pairs bind), `@stapel/shell-react`
0.2.0 → 0.5.0 (the minor that ships `PublicShell`; it is also published now,
so the ahead-of-npm note is gone), antd 6.6.1, tokens-antd 0.5.0,
react-router 7.18.2.

Consequences inside the monolith scaffold, both of which were latent bugs the
moment those pairs became registrable:

* an L0 pair no longer `KeyError`s the module registry — it contributes a
  catalogue and nothing else;
* the `cdn: <other>Runtime.client` stopgap (from the months when no
  `@stapel/cdn-react` existed) is not emitted when the real pair is selected,
  where it would have shadowed the real client with a borrowed one.

`NAV_ENTRY_MOUNTS` (`_frontend_templates`) is the one table saying how each
declared screen is mounted, read off the components' own prop interfaces; a
test asserts it covers every registered nav entry, so a new screen arrives as
a failing test rather than as a page saying "this build does not know about
me".

## [0.44.0] — 2026-08-22

### New gate: `stapel-exposure-lint` — a private client name must not reach a public tree

EXP001 (a private name in a tracked text file of a public `stapel-*` /
`@stapel/*` project) and EXP002 (in the message of a commit not yet on any
remote; `--commits`, what the library pre-push hook passes). The names are
private too, so the list lives outside every repository —
`~/.stapel/private-names` or `$STAPEL_PRIVATE_NAMES_FILE`; with no list the
lint notes that and checks nothing, because a runner without the file must
not pretend it did. A private project (a client fleet, a studio checkout) is
"not applicable", never a failure for containing its own name. Generated
artifacts are NOT skipped: `docs/schema.json` carries docstrings into the
published wheel, and that is the hit that matters.

Why a gate: ten public repos were found carrying a client's name in
changelogs, docstrings, test fixtures and one published schema, plus sixteen
commit messages that cannot be scrubbed without rewriting history — the
second such sweep. `stapel-verify` composes the lint; the library template's
`.githooks/pre-push` runs it with `--commits` when the tool is on PATH.

## [0.43.0] — 2026-08-22

### A generated service states its identity-trust mode instead of inheriting it

Two production outages on the same day (a client fleet, 2026-08-15..16; task
#349) were one defect: **stapel-core flipped two defaults in a minor release
and no product had ever stated them**, so every service silently changed mode
on a version bump.

* `JWT_CREATE_USERS_FROM_TOKEN` `True` → `False`. A valid token naming a
  `user_id` the local database had never seen stopped materialising the shadow
  row and started being refused as stale. Seven of eight services began
  answering 401 to every user who signed up after the deploy; the only trace
  was `JWT Auth Failed - User creation failed`, once per request.
* `SECURE_PROXY_SSL_HEADER` unconditional → opt-in behind
  `STAPEL_TRUST_PROXY_SSL_HEADER`. Behind the https proxy
  `request.build_absolute_uri()` began composing `http://`, the OAuth
  `redirect_uri` stopped matching what Google and GitHub had registered, and
  both providers refused the handshake.

Neither new default is wrong — both are the safer ones. The defect is that the
service let a library default answer a question about whose users these are.
The scaffold now answers it, by role:

* **`config/settings/base.py` always states `JWT_CREATE_USERS_FROM_TOKEN`**,
  with `False` for a service that installs `stapel_auth` (it ISSUES the tokens
  and owns the user table — an unknown subject in a token it signed itself is
  stale and must not forge an account) and `True` for every other service (it
  CONSUMES a neighbouring auth service's tokens — the local row is a shadow
  copy). Both roles are spelled out in the comment above the line, in every
  preset: monolith, microservices and minimal, through `stapel-create-project`
  and through `stapel-new-service` alike.
* **The deploy env states the proxy.** `.env`/`.env.example` carry
  `STAPEL_TRUST_PROXY_SSL_HEADER=True` with the precondition written out — only
  where the single way in is a proxy that OVERWRITES the header, which this
  stack satisfies by construction (nginx is the only container publishing a
  port and sets `X-Forwarded-Proto $scheme` on every location). The prod
  settings template no longer claims the library "already trusts" the header;
  since core 0.24 that sentence was false.
* **`OAUTH_CALLBACK_BASE_URL`** is emitted next to the OAuth credentials in the
  monolith env and read in `base.py`. A contract with a third party is
  configuration; deriving it from a request header is what broke it.

### New rule: CFG007 — identity trust must be stated, not inherited

`stapel-config-lint` (and therefore `stapel-verify`, which composes it) fails a
service that mounts Stapel JWT authentication and never states
`JWT_CREATE_USERS_FROM_TOKEN`. A mount is a star-import of
`stapel_core.django.settings` (which brings
`DEFAULT_AUTHENTICATION_CLASSES = JWTCookieAuthentication` with it — the shape
the incident actually had), `stapel_auth` in `INSTALLED_APPS`, or a
`stapel_core.django.jwt` authentication class named directly. The answer counts
from any tier of the settings package, and the message carries both roles so
the value can be picked from the error alone.

CFG007 answers **per settings package**, not per checkout: in a microservices
repo `stapel-verify .` runs at the root, and a service that stated the setting
must not answer for the neighbour that did not — that false negative is the
incident's own topology. And "installed" means a member of `INSTALLED_APPS`,
"wired" means a string inside `REST_FRAMEWORK`; a `LOGGING` block naming the
`stapel_auth` logger mounts nothing. Both were caught in review before the
first release of the rule and are pinned by tests.

The microservices `.env.example` also carries `OAUTH_CALLBACK_BASE_URL`, since
the generated `svc-auth` reads it; the emitted AGENTS/pre-commit/library texts
now say `CFG000-007`.

Unlike every other rule here, a blanket `# noqa` does NOT suppress it — a bare
one sits on the star-import of every real Django settings module (for F403),
and honouring it would switch the rule off exactly where it belongs. Only an
explicit `# noqa: CFG007` counts.

This exists as a fleet rule and not a per-product script on purpose: the same
check was written by hand in one product's `verify_boot_contract.sh` while
every other repo in the fleet stayed silent.

### Also stated: cookie transport, in the tiers that never said it

Found by sweeping the templates for the same class. `SESSION_COOKIE_SECURE`,
`CSRF_COOKIE_SECURE` and `JWT_COOKIE_SECURE` were stated only in the prod tier;
dev/local/test inherited them, and the newer stapel-core defaults them to
`True`. A Secure cookie on a plain-HTTP non-localhost origin — `dev.<slug>.local`,
which the dev tier itself adds to `ALLOWED_HOSTS`, a LAN IP, an http staging
host — is silently dropped by the browser: the admin login form 403s on a CSRF
cookie that was never stored, and a successful JWT login is followed by an
anonymous next request. All three are now `False` in the dev tier and in the
minimal preset's non-prod branch, explicitly.

## [0.42.0] — 2026-08-21

### `stapel-index-lint` — the gate against "indexed silently, read by nothing"

The legacy marketplace's search died in one boring way: fields were written
into the index and read by no query. `features_search` was built on every
publish and never queried. `description_en` was populated and never searched.
`geohash` was stored and never used for proximity. Nothing failed, and nothing
was noticed for years — because writing a field and reading a field are
different files, and nothing connected them.

`stapel-search` answers that with its index contract as DATA (`docs/index.json`:
one row per indexed field, carrying its source, the named query capabilities
that READ it, and the pytest node id that proves the round trip). This release
adds the static half of enforcing it, fleet-wide.

* **`stapel_tools/index_lint.py`** — five rules, the `surface_lint` idiom
  (rule codes, `--json`, `--strict`, exit 1):
  * **IDX001** (error) a field on an index model that `docs/index.json` does
    not account for. The map is explicit, so adding a column forces a
    decision — indexed value with a read path and a test, or bookkeeping that
    says so. "I'll wire the query later" stops being expressible.
  * **IDX002** (error) a query read path some shipped backend does not answer.
    Each backend declares `READ_PATH_IMPL = {read_path: symbol}`; the rule
    checks the promise is registered AND that the named symbol exists in that
    module. A backend may answer `capability:<name>` instead when its engine
    resolves the question natively (Meilisearch has no geohash column) — a
    declared, reviewable difference rather than a silent one. Modules setting
    `IS_STUB = True` are skipped: a rule that forces a stub to grow a fake
    implementation manufactures the defect it audits.
  * **IDX003** (error) a declared proving test that does not resolve.
  * **IDX004** (warning) a document field pulled from the source that lands in
    no index field — dead haulage. A warning, because a mapper legitimately
    reads more than it indexes.
  * **IDX005** (warning) a field `kind` outside the closed vocabulary.
* **Composed into `stapel-verify`**, so every generated project's pre-commit
  picks it up on the next stapel-tools upgrade with nothing to regenerate —
  and it is **silent by design** in a project that ships no `docs/index.json`.
* Waivers are explicit and named, never silence (the
  `adoption_checks.py:26-45` canon): `# stapel: index-waived <field> — <reason>`.
* Level follows the reader's power to act (`adoption_checks.py:53-66`): errors
  in the library that owns the index, warnings in a consuming project that
  merely installed somebody else's backend.

The boundary is SUR004's, restated because it is the same one: these rules
prove **the promise was not dropped on the floor**, not that the branch is
right. Only the round-trip suite does that.

## [0.41.2] — 2026-08-16

### Fixed — the live-circle gate stops reading a credential out of the log

`e2e_live_circle.py` got its one-time code by regex over the captured log
stream, because the mock OTP provider used to print it. stapel-auth stopped
printing it — in mock mode the code is `MOCK_OTP_CODE` by construction, so the
log line was spending a live credential to say what the setting already says.
The gate went red on a library that had just become more careful, which is the
wrong way round.

It now reads `auth_settings.MOCK_OTP_CODE` directly. The log is still captured
and still asserted on, for the thing it can actually attest: that the mock
branch is the branch that ran. Without that check a deployment with mock mode
off would sail past the gate on a code matching nothing.

### Note

0.41.1 was tagged but never published — its `e2e-generated-project` job failed
on the above. Its contents (the boot-smoke tier fixes, and the scaffold floor
moving to stapel-core >=0.29.0) ship here.

## [0.41.0] — 2026-08-16

### A library that requires a setting says so, and the scaffold reads it

`stapel_gdpr` raises the boot-fatal `gdpr.E001` when
`STAPEL_GDPR["DATA_OWNERS"]` is empty, and **both example apps in this
workspace were dead on arrival**: the scaffold installed the app and emitted
the setting nowhere. It could not have fixed that even if it had tried —
`validate_module_config` hard-rejected unknown keys, and `DATA_OWNERS` is not
an axis, so a caller supplying it was refused.

`capabilities.json` grows a **`required_settings`** section: one entry per
setting installing the module makes mandatory, with enough shape (`kind`,
`example`) for a generator to emit a correct placeholder and enough prose
(`why`, `unset_check`) for a human to know what to put there.

*Why there and not `CONFIG.MD`*: CONFIG.MD is env/vault scoped — its rows carry
a `Source` column, `get_config(key)` routes reads through it, and `config-lint`
(CFG001–CFG003) checks env keys against a project's reads. `DATA_OWNERS` is not
an env key: it is a container-shaped key in a Django settings namespace, and
stapel-core now *refuses* to read such a key from the environment at all.
Declaring it in CONFIG.MD would declare it env-sourced, which is false by
construction. `capabilities.json` is already the contract for the
`STAPEL_<MOD>` namespace — `axes` are keys in exactly that dict, and
`_module_config` already reads the file to accept or reject caller-supplied
keys — so the declaration and its reader land in one place. It is also already
emitted and drift-gated by `make contract`.

`create_project` now refuses to generate a project whose selected libraries
declare required settings the caller supplied no value for. The refusal names
each key, the check it prevents, and hands back the paste-ready
`STAPEL_<MOD> = {...}` block. It lands **before any file is written**, and it
runs with no `module_config` at all — "supplied nothing" is the failing case.
Declarations resolve from a workspace sibling *or* the installed distribution,
so the gate is not silently skipped in a plain `pip install` checkout.

### `stapel_tools.shell_python_lint` — SH001/SH002

`iron-auth/bootstrap.sh` ran a heredoc beginning `from common.django.openid
import ...`, a module deleted at the stapel migration. It failed on every boot
for months and nobody knew, because the script did not stop on error.

Full import resolution is not statically decidable — `sys.path` is assembled at
runtime and third-party distributions live in an environment no static tool can
see. The shape the incident actually had *is* decidable, and it is the common
one:

- **SH001** — an embedded payload (`python -c`, a heredoc, `manage.py shell
  <<EOF`) imports `a.b.c` where `a` is a package **in this repository** and
  `a.b.c` is not. Third-party and stdlib imports are not examined at all, so
  the rule has no false-positive story.
- **SH002** — an embedded payload whose exit status nothing reads. Accepts
  either discipline: a `set -e` flag, the per-step `require`/`optional` verbs
  the generated boot contract uses, or an explicit `|| ...` guard.

### Fixed — three things the release itself was carrying

- `stapel-shell-python-lint` is registered as a console script. The module's
  own `argparse` already announced itself under that name, but nothing put it
  on `PATH`, so the lint shipped uninvocable.
- The library scaffold emitted `stapel-core>=0.3.0,<0.4` into every generated
  `pyproject.toml` — a floor so far behind that a freshly scaffolded library
  resolved a core predating the whole mandate/scope surface. Now
  `>=0.27.0,<1.0`. The same defect class the gate this release adds exists to
  catch.
- `test_emit_errors_writes_valid_registry` asserted the exact key set of an
  error entry, so stapel-core 0.26.0 adding `owner` turned the CI red. It now
  requires the five and tolerates `owner`, because this tool reads artifacts
  from cores on both sides of that change.

### Added — a boot contract that cannot lie

The generated `bootstrap.sh` used a blanket `set -e`. Both shapes a
hand-written bootstrap ends up in are wrong: without `set -e` a failed
`migrate` is stepped over and the server starts on a schema its code does not
match (healthy container, 500s on every affected endpoint); with `set -e` a
failed `collectstatic` takes the whole API down over one asset, someone
deletes the flag, and the first shape is back.

So the scaffold now emits `scripts/bootstrap_lib.sh`, a POSIX-sh step runner
with two verbs — `require` (failure makes the service *wrong*) and `optional`
(failure makes it *ugly*) — and a closer, `bootstrap_done`, that asserts the
END STATE with `migrate --check` instead of trusting the step statuses.
Statuses get lost to a pipe, a subshell or a later edit; "bootstrap succeeded
on an unmigrated database" is no longer expressible. The classification
travels with the generator: migrations are `require`, collectstatic and the
superuser are `optional`, each with the reason on the line. Every service
Dockerfile bakes the runner in.

### Added — a deploy gate that checks the result, not the intention

`deploy/check-env.sh` and `deploy/preflight.sh` both run before `up`, so they
verify an intention. `deploy/verify-stand-state.sh` runs after and verifies
the result: healthchecks settled, nothing restarting, nothing unhealthy,
nothing dead non-zero, and no service running behind its own migrations
(`migrate --check` inside each container — the code that is actually running).
Restarts are a DELTA against a baseline the same script writes before `up`
(`--baseline`, called from `deploy.sh`); a lifetime restart counter reported
as "since this deploy" is a claim nothing measured, and without a baseline the
check says NOT ARMED rather than blaming anyone.

`deploy/smoke-services.sh` probes every declared service and makes the result
the verdict — no `set -e` to end the loop on the first unreachable service,
a probed-count assertion so a short run cannot pass as a clean one, and a
required `"schema"` key in the health body so a check whose subject is absent
cannot read as healthy.

### Added — monitoring that can say "wrong", not only "absent"

`service-configs/grafana/provisioning/alerting/rules.yaml`,
`service-configs/prometheus/prometheus.yml`, a pinned Prometheus datasource
and an opt-in `docker-compose.monitoring.yml` that reads them.

Five rules, not two. Container Down and Service Down stay exactly as they are:
an OOM kill does not crash-loop, and reachability is the only thing that
catches it. Container Restarting is keyed on `changes(container_start_time_
seconds)` — monotonic while the fault lasts, so a container coming back every
minute produces one alert instead of hundreds of threshold crossings. Schema
Behind Code reads `stapel_schema_at_head`, emitted only when the state was
determined, and Schema Probe Cannot Answer reads `stapel_schema_probe_ok`,
emitted always: two facts, two sentences, and the second never borrows the
first's words. Containers are selected by compose label rather than by a name
list, which cannot be silent about a service nobody added to it.

`noDataState` is `NoData` on every rule but one. A dead exporter must not turn
the board green (`OK`), and must not fire a rule's own summary for something
it never measured (`Alerting`); Grafana's `NoData` raises its own
`DatasourceNoData` alert. The exception is Schema Behind Code, whose series is
deliberately absent when the schema state is undetermined — there absence is
designed, and the gap is closed by the probe-blind rule.

### Added — the meta-gate

`scripts/verify_boot_contract.sh`, emitted into every containerised project
and wired as a pre-commit hook, checks each service in `services.conf`: the
runner is sourced, no blanket `set -e`, migrations are `require`, no
`manage.py` step escapes the verbs, the Dockerfile bakes the runner in, the
compose command chains `bootstrap.sh` with `&&`, and the schema probe is
present, unmodified and registered. `tests/test_boot_contract.py` runs it
against a generated project and watches every check go red.

### Added — a schema-drift probe on `/api/health/` and `/api/metrics/`

`config/schema_health.py` per service, byte-identical to
`scripts/service_schema_health.py`. Three states, not two: a bool would turn
"I could not reach the database" into "the schema is behind", so every service
would report drift during a database restart. `stapel_schema_at_head` is
emitted only when the state was determined; `stapel_schema_probe_ok` always.
Registered non-critical: a 503 on drift would pull every backend out of
rotation during a rolling migration.

## [0.40.0] — 2026-08-14

### Added — `# stapel: cutover-phase`, the second legitimate shape of a destructive migration

MIG001 knew one way for a destructive operation to be legitimate: it shipped
one release after the code stopped using the target (`# stapel:
contract-phase`). There is a second, and stapel-workspaces has one — a
deletion-driven cutover, where the same migration carries the rows out (a
`RunPython` replaying `WorkspaceAuditEvent` through the event-store facade)
and then drops the table. Code stops using the target and the target dies in
one release, so `contract-phase` on that file would assert something false;
splitting it across two releases would be ceremony around a table that has no
readers left either way.

`# stapel: cutover-phase` says what actually happens, and it has to earn
itself: the linter requires a data-carrying `RunPython` — forward code that is
not `RunPython.noop` — positioned **before** the destructive operation in the
same `operations` list. Copy first, drop second; a file that only destroys is
still MIG001 no matter what comment it carries, and so is a destructive
operation that runs before the data path. `RunSQL` is not accepted as the data
path: from the AST a copying `INSERT…SELECT` and a destructive DDL string look
identical.

What stays the author's assertion, stated plainly rather than implied: that
the `RunPython` carries *this* target's rows (the callable's body is out of
AST reach), and that the deployment is stop-the-world — old and new code never
running against the same schema at once (`docker compose up -d`, which is what
this fleet does). Under a rolling or blue/green deploy the shape is unsafe:
the old process keeps writing to a table already drained and dropped. There,
`contract-phase` and two releases remain the only correct answer. The marker
is not a synonym for `contract-phase` and not a general licence to destroy.

### Added — MIG005: both phase markers on one file is a contradiction, not a stronger claim

`contract-phase` says the code stopped using the target one release ago;
`cutover-phase` says it stops in this one. An author who writes both does not
know which claim they are making, so neither licenses anything: MIG005 reports
the contradiction and MIG001 still reports the destructive operations.

## [0.39.1] — 2026-08-11

### Fixed — `stapel-po-prune --json` emitted a human sentence after the document

The dry-run summary ("N entries would be removed") was printed to stdout after
the JSON payload, so `json.loads` on the output raised `Extra data` — found by
using the flag for exactly what it is for. Machine output is now the only thing
on stdout; the sentence goes to stderr, where it is still visible to a person
running the command by hand.

## [0.39.0] — 2026-08-11

### Added — the canonical i18n command is ours now, and it cannot silently un-translate

`makemessages` is the first thing anybody reaches for the moment they add a
translatable string, and run bare over a product tree it will demote every
entry whose source it could not find. Demotion has two forms and gettext skips
both: **obsolete** (`#~`, parked at the end of the file, at least visible) and
**fuzzy** (left *among the live entries*, still carrying its translation, still
looking translated, and dropped from the `.mo` all the same). Fuzzy is produced
by changes as small as a format-flag flip — `python-format` to
`python-brace-format`, with no edit to the msgid at all.

Measured on a client `backend/`: a bare run takes 100 live msgids to 64 per
locale, 40 obsolete and 5 fuzzy, and the one string that flips to fuzzy is the
passcode subject — after which `gettext("Your {company_name} verification code:
{code}")` under `ru` returns the *library's* default instead of the product's
branded one. Two tests caught that; the other 40 demotions per locale nobody
asserts anywhere, so the suite would have gone green on a product that had
quietly reverted to its source language.

Three commands, one rule.

**`stapel-po-lint`** — the gate. `PO001` fuzzy and `PO002` obsolete are errors
(both are entries gettext will skip); `PO003` untranslated and `PO004` unowned
are warnings. `--max-fuzzy N` / `--max-obsolete N` let a known count stand
while a sweep runs, so the gate still fails the moment the count *rises*. It is
composed into **`stapel-verify`**, which every generated project's pre-commit
already runs — so a project picks the gate up on its next stapel-tools upgrade
with nothing to regenerate, and stays silent in a project that ships no
`locale/` at all.

`PO004` states the general rule as a rule: **a catalogue is a projection of its
own sources; it is never a place to park somebody else's strings.** A library's
strings live in the library's catalogue and ship inside its wheel, where
Django's app-locale discovery merges them at load; a product translates its own
templates and its own code. The check applies only to catalogues that *are*
projections, and the discriminator is mechanical: at least one `#:` reference
resolving to a real file in the tree. A hand-authored library catalogue whose
`#:` slot holds translation keys instead (`#: notification.otp_code.subject` —
how this fleet's own catalogues are written) resolves nothing and is never
judged on ownership. `PO001`/`PO002` apply to every catalogue regardless:
gettext skips fuzzy and obsolete whoever wrote the file.

**`stapel-makemessages`** — the wrapper, so the command people reach for is
ours. It runs the extraction with the ignores Django does not apply itself,
then runs the gate on the result, and **restores the catalogues byte-for-byte
if anything was demoted**. A run that would silently un-translate strings
leaves no trace in the working tree; it leaves a report. `--accept-losses` is
the deliberate escape hatch for when strings really are being retired.

**`stapel-po-prune`** — the product-side fixer, dry-run by default. It asks
`makemessages` (run inside a scratch copy, so the real catalogues are never
touched) what the tree actually contains, and sorts every entry into `sourced`,
`shadow` (the extraction finds it, but an installed package owns the same
msgid — it survives only because something quotes the literal), `foreign` (the
extraction does not find it and a library owns it) and `dead` (nobody owns it).
Only `dead` is removed. `foreign` and `shadow` are reported *with the override
rewritten into the owning library's documented seam* — for stapel-notifications
that is `STAPEL_NOTIFICATIONS["TEXT"]`, keyed by translation key, which the
tool reads out of the library's own catalogue and key registry rather than
asking anybody to type it. Deleting them instead would hand the string back to
the library default, silently.

Asking the extractor rather than grepping the sources is the difference between
right and plausible: a `{% blocktranslate %}` msgid is not a literal anybody
typed (`{{ name }}` extracts as `%(name)s`), so a source scan calls live
entries dead. The scan survives as `--mode heuristic` for trees where Django
cannot be run, it errs toward keeping entries, and the report always names the
mode it used. `--mode extract` refuses to degrade quietly.

The rewrite deletes whole entry blocks out of the raw text, so every surviving
byte is untouched and the result reads as a plain deletion diff. The dry run
**proves** idempotence rather than claiming it: it applies to a scratch copy,
classifies again, and reports what a second apply would remove.

`make messages` / `make messages-check` are wired into the scaffold's Makefiles
(minimal preset and per-service) so a generated project is born reaching for
the wrapper instead of the bare tool.

## [0.38.0] — 2026-08-10

### Fixed — a template tag's options are grammar, not context variables

`templates.json` is derived by walking each template with Django's own lexer,
and the scanner modelled a tag's arguments as `key=expr` pairs plus the legacy
`expr as name`, with a single special case (`only`, for `{% include %}`).
Django's tags do not have that grammar. `{% blocktranslate trimmed %}` fell
through to "then it must be an expression", so the emitted contract declared a
**required context variable named `trimmed`** — a word Django binds nothing
for and no host can supply. `asvar`, `context` and `count` were misread the
same way. On a colleague's email-template branch four test failures were this,
not his templates; the product's workaround was to subtract `trimmed` from the
gate's expected set (with a guard test proving the subtraction had not neutered
the gate) and let the other three keep failing loudly rather than widen the
subtraction. Both can go.

Each modelled tag now carries **its own grammar table**, read off Django's tag
compilers rather than off the templates the fleet happens to ship —
`do_translate` / `do_block_translate` in `django/templatetags/i18n.py`,
`do_include` in `django/template/loader_tags.py`, `do_with` / `do_for` / `now`
in `django/template/defaulttags.py`. An option is one of four things:

* a bare **flag** — `trimmed`, `only`, `noop`, `reversed`: reads nothing, binds
  nothing;
* a **bind** — `asvar <name>`, `as <name>`: a local, readable after the tag,
  never something the host is asked to pass in;
* an **expression** — `context <expr>`: a real context read, including the
  variable form `{% blocktranslate context ctx %}`;
* a **kwargs run** — `with a=b c=d`, `count n=expr`, consumed exactly the way
  `django.template.base.token_kwargs` consumes it, legacy
  `expr as name and expr as name` included, ending at the first bit that does
  not fit the form so a following option word reaches the option walker.

Two more misreads of the same shape ride along: tag contents are now split the
way Django's own `Token` splits them (`context "a greeting"` is one argument,
not two), and `{% translate "x" as var %}` / `{% now "Y" as year %}` bind their
result as a local instead of demanding it from the host.

And the direction this fix must not take: an option word a tag's grammar does
not know is **refused, not guessed** — recorded like an unknown tag, which is
an abort under `strict`. Django raises `TemplateSyntaxError` on exactly those
words; a denylist of known-bad option names would have reproduced the original
defect one option later.

The gate stays **fail-closed**, which is the property a parser fix can quietly
destroy: a variable no provenance declares still aborts emission in a letter
written entirely in these option forms
(`test_a_missing_variable_still_aborts_a_template_full_of_options`), and that
test was checked against a deliberately blinded scanner — it goes red the
moment a block's reads start counting as locals. Every option form in the
table is also compiled by Django's own parser in the same test run, so the
grammar under test is Django's and not ours.

## [0.37.0] — 2026-08-10

### Fixed — the generated image now carries a decoder for every format the settings promise

stapel-cdn 0.10 removed Pillow and made libvips the single decoder on the
image path: validation and processing ask the same engine, so "declared
allowed" and "actually decodable" can no longer drift apart *in code*. What
they can still drift apart in is the **image**, and that is what
`DOCKERFILE_CDN` emits.

Measured in the built container (2026-08-10, arm64, libvips 8.16.1), one real
file per format, full pixel pass — not read off a manpage:

| ext | loader | before | after |
|---|---|---|---|
| .jpg/.jpeg | jpegload | OK | OK |
| .png | pngload | OK | OK |
| .gif | gifload | OK | OK |
| .webp | webpload | OK | OK |
| .bmp | **magickload** | OK | OK |
| .heic/.heif | **heifload** | OK | OK |
| .avif (not in the stock allowlist) | heifload | OK | OK |

So nothing was missing — and that is the finding, not a clean bill of health.
Every one of those loaders arrived as somebody else's transitive `Depends`:
`libvips42t64` → `libheif1` → `libheif-plugin-libde265`, and `.bmp` only
because libvips's ImageMagick module happens to be compiled in (libvips has no
native BMP reader at all). Nothing in the Dockerfile said we needed any of it.
A promise held by accident is held until the day it isn't, and the day it
isn't, an iPhone photo is told it is an invalid file.

The runtime stage now **names** them:

```
libvips42t64 libheif-plugin-libde265 libheif-plugin-dav1d
```

Naming them *is* the build-time gate — apt fails the build the day Debian
renames or drops one, instead of the image quietly losing a format. Whether
the assembled image honours a *host's own* `ALLOWED_IMAGE_EXTENSIONS` stays
`stapel_cdn.checks.E004`, a system-check Error at boot; verified both ways in
the container — silent for the stock allowlist, and still firing (2 findings,
`.heic`/`.heif`) once `vips-heif.so` is removed, so it has not been defeated.

Two changes ride along, for the same reason:

* **the runtime stage installs `libvips42t64`, not `libvips-dev`.** Headers,
  and the ~40 `-dev` packages behind them, are the `vips-builder` stage's
  business. Same eight formats decodable: **662 MB → 331 MB.**
* **both stages pin `python:3.12-slim-trixie`.** The floating tag moved
  bookworm → trixie under the fleet. Both releases happen to decode all eight
  (measured), but a Debian release is exactly the event that changes a decoder
  set quietly, and version-named packages need a named suite to be named
  against.

No format is recommended for removal from the stock default: `.bmp` costs
nothing extra (ImageMagick is a hard dependency of libvips itself, dropping
`.bmp` would not remove a byte), and HEIC is the format an iPhone actually
uploads.

## [0.36.0] — 2026-08-10

### Added — a generated project is born knowing when a template variable went missing

The scaffold now writes `config/settings/test.py` (`from .local import *` plus
stapel-core 0.21's `strict_template_variables(TEMPLATES)`) and points
`pytest.ini` at it. An unresolved template variable renders as a visible marker
under test instead of Django's default empty string, and the generated comment
says how to assert on it and — the part that matters — that it is the net and
not the closure: the closure for a template you override from a library is that
library's `docs/templates.json`, read with `template_contract.declared_for`.

The mechanism existed one product at a time before this. That is how the next
product starts where the last one did.

## [0.35.0] — 2026-08-10

### Added — `stapel_tools.template_contract`: the sixth artifact, for the one surface with no contract

Django templates shipped in a library are an extension surface — a host drops
a file of the same name into a directory that resolves first and the letter is
theirs. It was the only such surface in the fleet with nothing declared about
it: `capabilities.json`, `errors.json`, `flows.json`, `schema.json` and
`llms.txt` between them name not one template path and not one context
variable. So a host obtained the contract by reading the library's service
code, and the library could break that host twice over with every test on both
sides staying green:

* rename a context variable → Django's `string_if_invalid = ''` renders the
  hole as an empty string, so the mail ships with a blank where the OTP code
  was: 200 OK, no exception, nobody can log in;
* rename a template file → the host's override shadows nothing and the
  LIBRARY's letter goes out under the host's brand, while the host's guard
  ("this resolves from our folder, not site-packages") stays GREEN, because it
  asserts the name the host itself chose and that file still exists. The guard
  matches by name while the override is dead.

`build_document()` emits `docs/templates.json` — routing key → template path →
the whole `{% extends %}`/`{% include %}` chain → the context variables the
library passes, grouped by provenance. Same discipline as the other emitters:
deterministic render, `--check` drift gate, loud failure instead of a partial
artifact.

Two derivation halves, neither of them retyped by hand:

* `scan_call_site()` reads the Python AST of the module that renders. Every
  literal-key write into the context dict is a declared variable; a write
  reachable only under an `if` is `conditional` and carries the guard's source
  text; a write under a computed key is reported as `dynamic_keys` rather than
  guessed at.
* `scan_source()` / `resolve_chain()` read the templates with **Django's own
  lexer and filter-expression parser**, not a regex — so a filter argument
  (`{{ host|default:name }}` reads both) is a read, a loop variable is not a
  context variable, and an `{% include %}` sitting inside an `{% if %}`
  contributes optional rather than required reads.

It is loud where it cannot be sure: an unmodelled template tag, a template a
route names but nobody ships, a render call site whose wiring no longer matches
the declared one, or a template that reads a variable no provenance declares —
each aborts emission naming the thing. And it states its own edges in the
artifact's `limits` rather than implying completeness.

`load_contract()` / `declared_for()` are the consumer half, for a HOST project's
gate: point them at the installed dependency and assert that every template you
override still exists upstream at that exact path and that every variable your
template reads is still declared. `declared_for()` raises on an unknown path
instead of returning an empty set — an empty set passes a subset check, which
is precisely how the dead-override failure hides.

## [0.34.0] — 2026-08-09

### Fixed — the scaffold's `@stapel/core` pin builds again

`@stapel/notifications-react` 0.6.1 imports `useErrorText`, which `@stapel/core`
only exports from 0.11.0; the scaffold still pinned 0.8.1. npm installs that
combination happily — the peer range is `>=0.3.0 <1.0.0` — and the generated
frontend then fails at BUILD time on a missing export, which is what the
`e2e-generated-project` job has been red on.

### Added — SWAP004: a vendor SDK belongs to the library that owns the seam

A product carried its own copy of a LiveKit provider next to `stapel-video`'s.
It was not a bad copy — it was *ahead* of the library on two capabilities, and
that is the whole mechanism. A fork of a provider layer never starts as a fork;
it starts as one call the library did not have yet, added where the engineer
was standing. Every capability added there is one no other consumer ever gets,
and the day the library fixes something real (a rename that reaches a call
already in progress) the product with the fork cannot receive the fix at all.

`SWAP004` (error) flags a direct import of a vendor SDK a fleet library owns
the integration for, from anywhere outside that library — today `livekit`
outside `stapel_video`, from a table (`_VENDOR_SDK_OWNERS`) that gains a row
the day a library ships the capability for the fleet, not before. It is not a
dependency ban: depend on the SDK, run it in a worker. What you may not do is
*import* it, because that is the one act that puts a provider call in product
code. The fix is always the same — add the capability to the library's provider
contract and call it through the seam.

Lazy imports inside functions are flagged too (that is where a fork actually
grows); relative imports, look-alike package names, `tests/`, and
`# noqa: SWAP004` are not. Composed into `stapel-verify` with the rest of the
family.

## [0.33.0] — 2026-08-09

### Added — `stapel-readme`: README.md becomes an assembled artifact, not a hand-written monolith

Every README in the fleet was hand-written, so every README rotted, and it
rotted in the part a reader trusts most: the numbers. A hand-typed version, a
hand-copied badge row, a hand-curated list of links are all restatements of
artifacts that already exist in machine form — and restating them by hand is a
promise to restate them again on every release, which nobody keeps. The fleet
has three tracker items about exactly this failure class.

The split (#257): the **static** half — what the library is, why it exists, how
to think about it — lives in `docs/readme.md`, written by a human. The
**generated** half is assembled by `stapel-readme` from `pyproject.toml` and
`docs/{capabilities,schema,errors,flows}.json`: title, badge row, install line,
an "at a glance" facts table (version, Python/Django floors, HTTP operations,
config axes, usage surface, extension points, error codes, flows, fleet
dependencies), documentation links in every language the module ships,
cross-links to READMEs in other languages, and the licence footer.

Three properties, all of them the point:

- **A badge that cannot be true is not emitted.** Every badge of
  `docs/pending/badge-canon.md` §1.1 has its precondition checked in the
  checkout — CI iff `ci.yml` exists, coverage iff `codecov.yml` exists *and*
  the workflow uploads, `python` iff there are `major.minor` classifiers,
  `license` iff there is a `LICENSE`, `llms.txt` iff the file exists.
  Publication is the one fact a checkout cannot prove, so it is declared
  (`[tool.stapel.readme] pypi`, default true) and `--verify` checks the
  declaration against PyPI over the network — deliberately outside the
  hermetic drift gate. An unpublished module gets a `status-unreleased` badge
  and a `pip install git+…` line (canon §4.1) instead of a badge rendering
  "package or version not found".
- **Contradictory inputs stop the render.** A `capabilities.json` version that
  disagrees with `pyproject.toml` fails the emission with both numbers and
  writes nothing. That is #226 verbatim; a generator that quietly preferred the
  fresher input would leave the other free to rot forever.
- **Doc links are absolute.** README.md is also the PyPI long description,
  where a relative link is a 404 — as every hand-written README in the fleet
  currently demonstrates.

`--check` is the drift gate (byte-for-byte, same contract as
`stapel-llms-txt`); the render is deterministic; `docs/readme.<lang>.md`
produces `README.<lang>.md` with a language switch between them.

Proven end to end on `stapel-auth` (112 operations, 28 axes, 127 error codes,
4 flows, 3 error-doc languages) and `stapel-mailtrap` (capabilities only, no
schema/flows/errors) — the two extremes. Rollout plan for the rest:
`docs/pending/readme-as-artifact.md` in the workspace.

### Added — `stapel-storefront`: the public page, generated from the catalogue

We publish 26 packages and ship an `llms.txt` everywhere so agents can discover
us, while a human who follows a link sees an organisation page of bare
repository names (#259). `stapel-storefront` assembles that page — a library
table with badges, the roll-up totals, and the quickstart — from the catalogue
aggregate (`stapel_tools.catalog`, drift-gated per #184) joined with each
module's `pyproject.toml` for the badge preconditions.

No version number is typed anywhere on the page: the version and download cells
are live shields/pepy badges, so a page committed today still tells the truth
about a release made tomorrow. Badges come from `stapel_tools.readme`
unchanged — one canon, one implementation, used by both the module READMEs and
the storefront.

`--format md` writes `index.md` (the shape GitHub renders as an organisation
profile page — no hosting, no DNS, no build); `--format html` writes a
self-contained `index.html`; `--check` is the drift gate.

## [0.32.0] — 2026-08-09

### Added — SWAP003: a dotted path may point at your own things, or at what config chose. Not at somebody else's package.

`stapel-workspaces 0.19.0` asked Django's app registry whether
`stapel_profiles` ran in this process, and then resolved
`stapel_profiles.validators.validate_display_name` and a model accessor by
string. It worked in a monolith and answered a permanent 503 in a split
deployment, because **a symbol resolution has no remote form**. An audit found
it was the only cross-module symbol resolution in the fleet — the anomaly, not
the pattern; everything else goes through comm Functions, which are
topology-independent by construction.

SWAP003 flags a **hardcoded dotted-path literal whose top-level package is not
ours**, handed at runtime to `import_string`, `importlib.import_module`,
`apps.get_model` / `apps.is_installed`, `find_spec`, or `getattr` on an
imported module object. That is a hidden import across a module boundary with
none of an import's honesty: no dependency declaration, no version constraint,
no failure until runtime.

The line it draws is the whole design, and it is decided at the call site with
no index and no configuration: **where did the value come from?** A path that
arrives from configuration — `STAPEL_RECORDINGS["STORAGE"]`, `NORMALIZER`,
`PIPELINE_RESOLVER`, the GDPR provider registry, merge-registries keyed by
kind, every `get_model(KEY, default=...)` swap seam SWAP001 already guards —
never hands a string constant to the resolver, so the rule never sees it. A
literal naming your own package is likewise silent: "only to your own
overridable entities" is exactly what that means. What is left is the
undeclared reach at a peer, which is what the incident was.

"Ours" is derived, never configured, and there is no allowlist to join: every
top-level package in the tree, every `AppConfig` label, the `pyproject.toml`
name, everything the manifest pins (`[project.dependencies]`, any extra, any
`requirements*.txt` anywhere in the tree), the standard library, and `django`
itself. `stapel-workspaces` declares `stapel-core` and nothing else, so
`stapel_profiles` is foreign to it by its own manifest.

It also folds string constants and exactly ONE level of local helper. That is
not a flourish: the incident wraps the probe and the `import_string` behind
`profiles_in_process(dotted_path)` and puts every literal at the *call* sites.
An earlier draft that read only resolver arguments found a parameter, cleared
the file containing the defect, and reported zero across the fleet — a dead
rule that ships looking healthy. The 24 new tests assert both directions for
every case for the same reason.

Composed into `stapel-verify`, so every consumer gets it on upgrade.

**Measured across the whole fleet — 37 repos plus both client backends — before shipping: 34 raw hits, 3 after triage.** Each
exclusion was paid for by a class of hit that was not a defect: 11 ×
`getattr(mod, "__version__")` on a statically imported optional dependency
(a client backend); 5 × `apps.is_installed("django.contrib.*")`, which asks
whether the host turned admin on — configuration, not topology (`stapel-core`,
`stapel-recordings`); 4 × sibling repos checked into a consumer's `.vendor/`,
linted as if they were that project's code; and everything the manifest pins
(`pyvips` behind `stapel-cdn`'s `images` extra, `stapel_core.django.taskstore`
from `stapel-recordings`, `meeteval==0.4.3` from a client backend). Two more
classes need no exclusion because the design already makes them invisible, and
both are pinned by tests: dotted paths inside stapel-tools' own code templates
(generated source text, not resolution) and Django's settings strings
(`AUTH_USER_MODEL`, `MIDDLEWARE`, `DEFAULT_AUTO_FIELD`) — assignments, not
calls.

The 3 that remain are named, not silenced: `stapel-core`'s
`adoption_checks.py:124` (`is_installed("stapel_auth")`) and
`stapel_preflight.py:295` (`is_installed("stapel_workspaces")`), both
diagnostics whose subject genuinely is the deployment topology, and
`stapel-workspaces`' `_codegen_settings.py:56` (`find_spec("stapel_profiles")`),
a test harness assembling a co-mounted monolith. A `checks.py`-shaped exemption
was considered and rejected: a hole defined by file location is a hole people
learn to hide behind, whereas three `# noqa: SWAP003` lines with a reason are
greppable and reviewable. `stapel-workspaces`' four product-code hits were
fixed in that repo while this shipped; the rule fires on the committed defect
and is silent on the fix.

## [0.31.0] — 2026-08-09

### Added — R010/R011: the source is English, and homoglyphs are caught

R010 flags Cyrillic in a comment, a docstring or an identifier. It ignores
plain string literals on purpose: Russian data is legitimate (i18n catalogues,
e-mail bodies, fixtures whose Cyrillic is the thing under test), Russian prose
and names are not. Because data is exempt the rule needs no per-path
allowlist — and a rule with no allowlist is one nobody learns to silence.

R011 flags a word carrying both alphabets. Those are the expensive ones:
`miттudei` reads as Latin, greps as neither, and survives review because the
eye cannot tell the two т apart. Five such words were found across the fleet,
including a section citation `§Р13` with a Cyrillic Р.

Both rules also run on test files, unlike the layer rules — Russian names were
thickest exactly there, and pytest prints those names.

### Fixed — the release pipeline had been red since 0.29.2

A single unused `import pytest` in `tests/test_config_lint_cfg006.py` failed
ruff on every matrix branch, which took CI on main down and blocked publishing.
0.29.2 and 0.30.0 were tagged and never reached PyPI because of it; the last
published version was 0.29.1. Their contents ship here.

## [0.29.1] — 2026-08-06

### Changed — the scaffolded NATS gets headroom for a Function reply

`--max_payload 8388608`. NATS caps a single message at 1 MiB by default, and a
comm Function is request-reply over exactly that. Measured on a client backend
(2026-08-06): an `llm.complete` reply over a meeting transcript exceeded the
cap, the reply was refused inside the subscription callback, and the caller sat
until its timeout while the work had already been done. stapel-core 0.19.0 makes
that failure visible (`FunctionPayloadTooLarge`); this is the headroom half —
and only headroom: past 8 MiB the answer has to be a reference, not a bigger
message.

## [0.29.0] — 2026-08-05

### Fixed — NGX005: the cache canon cached a MISSING chunk for a year

Measured live on BOTH stands while verifying the cache policy on request:

    curl -I https://app.example.com/assets/nope-00000000.js
    -> HTTP 404 + Cache-Control: public, max-age=31536000, immutable

The `always` flag on the hashed-asset location makes nginx emit that header on
ERROR responses too. So a 404 for a chunk that is not on disk yet is cached as
`immutable` for a year: the browser will not recheck even on reload. Any deploy
window where index.html is already new and a chunk has not landed leaves
whoever hit it with a permanently broken app until they clear their cache by
hand — the same window the 0.28.0 atomic swap closes, except this one survives
the swap because it lives in the client.

The header on the entry document keeps `always` (no-cache on an error is
harmless); only the long-lived one is dangerous. Without `always` nginx still
adds the header to 2xx/3xx — 304 included, so revalidation is unaffected.
Fixed in `NGINX_CONF` and the per-frontend block, and guarded by the new rule.

### Fixed — two blind spots that made this gate report success about files it never read

* `discover_confs` looked only under `service-configs/nginx*/`. One client keeps
  its confs in a plain `nginx/` directory, so this gate had **never** checked
  that project: it printed "no nginx conf found" and exited 0. Honest wording,
  zero coverage.
* `serves_from_disk` required the location to declare its own `root`. nginx
  INHERITS `root`, and that project's `location /assets/` declares none — so both
  NGX002 and NGX005 skipped the exact block they exist to check.

With both closed, the gate finds the real defect in both products.

## [0.28.1] — 2026-08-05

### Fixed — the generated pnpm image did not build

Verified live by building a client frontend's generated Dockerfile: `pnpm
install --frozen-lockfile` exits 1 with `ERR_PNPM_IGNORED_BUILDS`. pnpm 10
refuses to run dependencies' lifecycle scripts unless the repo lists them in
`pnpm.onlyBuiltDependencies`, and a Docker build has no way to answer the
interactive `pnpm approve-builds` prompt (that repo needs them for `esbuild`
and `@tailwindcss/oxide`). The build stage now sets
`dangerouslyAllowAllBuilds` — those same scripts already run on every
developer's machine (esbuild without its postinstall has no binary and the app
does not build at all), so this REPRODUCES the local situation rather than
widening trust. A repo wanting a narrower answer declares
`onlyBuiltDependencies` and the line stops mattering.

Verified end to end after the fix: image builds, the publish step writes
`/output/<build-id>` and repoints `current`, a second run leaves the previous
build's hashed assets in place, and pruning keeps exactly
`FRONTEND_KEEP_PREVIOUS` old builds beside the live one.

## [0.28.0] — 2026-08-05

### Added — frontend delivery is one mechanism, and a gate watches the seam

Verdict `tasks/fable/frontend-delivery-split-repo.md` (tracker #237).

The §57 canon — a one-shot writer filling a volume, with nginx gated on
`service_completed_successfully` — lived only in the MONOLITH compose template.
The microservice template carried none of it: its nginx mounted only
`./service-configs/nginx`. The canon did not travel, and nothing noticed.

Live consequence on a client fleet: nginx served `root /frontend-react`, a bind onto a
host directory that both `scripts/deploy_stand.sh` and `.gitlab-ci.yml`
explicitly EXCLUDED from rsync. No build ever landed there. For months this read
as "the frontend does not update" and was repeatedly diagnosed as caching.

**`render_frontend_delivery()`** now renders the delivery shape for all three
templates from one function, driven by a `Frontend` record whose `delivery` field
is the configuration axis:

* `build` — compose builds it from a sibling directory (the monolith, unchanged)
* `image` — a dist-carrier image pinned by `${FRONTEND_IMAGE}:${FRONTEND_TAG}`;
  the split-repo answer, and the new default for `--type microservices`
* `host` — a bare bind. Legacy, permitted, and the template says out loud that
  compose has no writer for it rather than looking complete.

`depends_on` is templated into the BASE, not an overlay: several docker compose
versions refuse to override a service that arrived through `include:`, so gating
nginx from the prod overlay would work on the author's machine and fail on the
stand.

**Atomic-ish swap** replaces `rm -rf /output/* && cp -r dist/. /output/`. That
one-liner 404'd the site for the length of the copy AND deleted the previous
build's content-hashed chunks, so every tab open across a deploy broke on its
next fetch. Builds now land in their own directory, `current` is repointed, and
`FRONTEND_KEEP_PREVIOUS` previous builds stay. Honest limit: `ln -sfn` is
unlink+symlink, so the window is sub-millisecond, not zero.

**`stapel-frontend-delivery-lint` (FED001–FED006)** — the gate on the seam
"nginx root ↔ who writes to that path". FED001 resolves every disk-served
frontend root to its mount and demands a provable writer, and separately checks
that a bind source is not `--exclude`d by the deploy script or CI — that second
half is what catches that defect. FED002 refuses a mutable image tag outside the
local stack, FED003 an unpinned `FRONTEND_*` variable, FED004 a contract-digest
mismatch, FED005 anything unparseable on the delivery path (error, never a
silent skip — a conservative skip is how it went unnoticed), FED006 warns
on a bind nobody builds. Composed into `stapel-verify`, so it reaches the whole
fleet through a `stapel-tools` upgrade.

**`stapel-frontend-repo-init`** writes the publishing half into a SEPARATE
frontend repository: dist-carrier Dockerfile (not an nginx image — the project's
own nginx stays the single boundary owning reserved paths, TLS, the proxy table
and the cache canon), the publish script, and a CI job pushing an immutable
`sha-<gitsha>`.

### Fixed

`stapel-new-service` appended `- <svc>` under an nginx `depends_on` that is now a
MAPPING, producing a compose file that would not parse at all (`did not find
expected '-' indicator`). It now detects the existing shape and speaks it.

## [0.27.0] — 2026-08-05

### Changed (BREAKING for meta authors) — every module must answer the surface question

`build_surface()` used to treat a `capabilities.meta.json` with no
`surface_roots` as "no surface section" and emit nothing. That made two
opposite states look identical: a module that genuinely exposes nothing to a
product, and a module whose author simply had not got round to declaring one.
Both produced silence — and silence is what the `surface` section exists to
abolish (an agent reading `llms.txt` cannot tell "nothing here" from "not
described yet", so it writes its own copy of what the module already ships).

A meta now has to say which of the two it is:

- `surface_roots` — the module has a usage surface, and the roots select it
  (unchanged; the LOUD rule still fails emission on a selected symbol without
  an `intent`).
- `no_surface` — a **non-empty sentence** saying WHY the module exposes
  nothing. A bare `true`/`""` is rejected: that is the same silence under a
  new key.

Declaring neither is a hard `SystemExit` naming both options. Declaring both is
a hard `SystemExit` too — they contradict.

When emptiness is declared, `capabilities.json` now carries `"surface": []` —
an **empty list, not an absent key** — so downstream readers see the
declaration rather than inferring it from a missing field.

Four preset modules (`stapel-booking`, `stapel-classified`, `stapel-social`,
`stapel-shop`) were exactly the "no key at all" case and now declare
`no_surface` with a real reason.

## [0.26.0] — 2026-08-02

### Added — `stapel-catalog` emits the fleet's root `llms.txt` index

Badge-canon §3 p.5: an agent that does not yet know which module it needs
should read ONE small file, not `catalog.md` in full or all 26+ modular
`docs/llms.txt` files. `stapel-catalog` now emits `llms.txt` alongside
`catalog.json`/`catalog.md` — one line per module, its `provides` one-liner,
and a link to that module's own `docs/llms.txt` (a GitHub blob URL from the
`STAPEL_LIBS` registry, falling back to a workspace-relative path for a module
the registry doesn't carry).

Same three properties as `stapel-llms-txt`, reused rather than reinvented:
deterministic (sorted by module name), a hard token budget
(`DEFAULT_TOKEN_BUDGET`/`--llms-budget`, `EmitError` rather than truncation),
and LOUD about partial coverage — a module counts as "described" only when its
`docs/llms.txt` actually exists on disk (or in the wheel under
`--from-installed`); the rest are listed by name under "Not yet described",
never silently dropped. `--check` now also drift-gates `llms.txt`.

## [0.25.0] — 2026-08-02

### Added — `stapel-llms-txt`: the module describes itself to an agent, and the description cannot drift

`llms.txt` existed in **none of the 27 Python libraries**. The frontend has had
one per package since `scripts/gen-manifest.mjs` shipped, and it has never gone
stale for a structural reason: the file is *generated from the same artifacts as
the code* and stands under `git diff --exit-code`. Hand-written, it rots on the
first release that moves a symbol, and it rots **silently** — nothing reads it
except a model, and a model cannot tell a stale surface from a current one. The
measured cost of exactly that: the studio index listing 25 modules of 26, with
the auth version eleven releases behind.

`docs/llms.txt` becomes the **fifth per-module contract artifact** next to
`docs/{schema,flows,errors,capabilities}.json`, in the same pipeline: emitted by
`make contract`, gated by `make contract-check`, committed, shipped in the wheel.

The main section is **`surface`**. `axes` answer "what can I switch on" and
`schema` answers "what can I call over HTTP", but the question that cost six
mechanisms their adoption — a permission class, a safety gate, a published
capability field, a nav template, a loader factory, a set of error predicates —
is *"is there already something for X, and what is it called?"*. Only `surface`
answers it, and its `instead_of` line names the outside symbol a product would
otherwise reach for.

Three properties are copied from the frontend generator, not reinvented:

- **Deterministic.** Every list has an explicit sort key (axes by key, surface
  by the closed kind vocabulary then name, operations by tag then operationId,
  errors by code, flows by id); no timestamps, no absolute paths, no
  environment values. Reversing the source document's ordering produces a
  byte-identical file — asserted in the tests, because a drift gate that
  compares bytes cannot tolerate any incidental order.
- **Hard token budget**, 4000 — the frontend's `LLMS_TOKEN_BUDGET` verbatim, so
  both halves of the fleet describe themselves at the same cost. Over budget
  **fails** with a per-section cost breakdown and writes nothing at all. It
  does not drop a section, elide intents or cut the tail: a truncated context
  file reads exactly like a complete one at the point of use, which is how two
  silent truncations already survived review. The message names the trim order
  (`surface → axes → extension_points`) and the deliberate alternative,
  `--budget N` in the module's Makefile. Measured: `stapel-auth` renders at
  ~7261 tokens (operations 2027 · axes 1892 · errors 1542 · surface 1183) and
  is therefore a deliberate decision, not an accident.
- **Loud when there is nothing to say.** A module with no
  `docs/capabilities.json` (`tools`, `vault`, `runner-protocol`, `taskspecs`)
  is an error naming the module. An empty `llms.txt` is worse than a missing
  one: it answers "does the fleet have a mechanism for X?" with a confident no.
  `--skip-missing` makes it an explicit, still-loud no-op for fleet loops.

Token economy is in the rendering, not in what gets dropped: the shared mount
prefix is stated once and each operation line carries only what distinguishes
it (`GET /things/{id}/ — demo_retrieve`), error lines keep code, status,
remediation and interpolation slots while the localized prose stays in
`errors.<lang>.md`, and flows are an index rather than a transcript. Sections
whose source document is absent do not appear at all — `stapel-core`, which has
no OpenAPI surface and no axes, renders as usage surface plus seams at ~1824
tokens.

`--out` renders a checkout the caller must not write to (a foreign repo under a
drift gate); `--stdout` skips the file entirely.

## [0.24.0] — 2026-08-01

### Added — `stapel-surface-lint`: reinvention fails before the merge, not after

`stapel-adoption-lint` catches non-adoption **after the fact** — the module is
pinned, installed and simply not mounted. By then the product has already lived
without the mechanism and the finding arrives as archaeology. These four rules
read the `surface` section shipped in 0.22.0 and fail on the first CI run of the
branch that reinvents one of its entries, so the price of not looking drops from
a production incident to a single iteration. All four are composed into
`stapel-verify`, which every generated project's pre-commit already runs — a
project picks them up on its next upgrade with nothing to regenerate.

Each rule was built against the incident that motivated it and measured against
the whole fleet (26 libraries, the legacy marketplace tree, the studio slice and
two live products — 40 repositories). Numbers below are that measurement.

- **SUR001 duplicate-of-surface** — a class subclassing `BasePermission` under a
  name an installed module already publishes as a `permission_class`. **6
  findings, all in one repository**: the legacy `marketplace-common-python`
  keeps its own `IsNotAnonymousUser`, `IsStaffUser`, `IsSuperUser`,
  `IsServiceRequest`, `ReadOnlyOrStaff` and `ReadOnlyOrSuperUser` beside the six
  `stapel-core` ships. The design's broader form ("any `BasePermission`
  subclass while the index holds a `permission_class`") was rejected on
  measurement: it flags every legitimate domain permission a product must own
  (`IsWorkspaceAdmin`, `IsAdOwner`, `IsReportModerator`), and a rule that reds on
  a product's own domain gets muted wholesale.
- **SUR002 instead_of** — a symbol a module explicitly displaces
  (`IsNotAnonymousUser.instead_of = [rest_framework.permissions.IsAuthenticated]`)
  sits in `permission_classes` while the replacement is used **nowhere in the
  project**. **11 findings across 10 repositories**, one per displaced symbol.
  The per-call-site form the design sketches was measured first and dropped: 13
  findings in a single product and 67 occurrences fleet-wide, nearly all of them
  a deliberate "this endpoint is open to guests". What is never deliberate is a
  repository that has not once heard of the replacement — and `AUTH_ANONYMOUS`
  defaults to **on**, so those guest sessions are authenticated and sail
  straight through `IsAuthenticated`. Both DRF import idioms resolve
  (`IsAuthenticated` and `permissions.IsAuthenticated` — the second is the
  majority spelling, 35 view classes in one product; matching only the first
  would have been an accidental narrowing rather than a decided one).
- **SUR003 imported-but-never-called** — a `gate_function` bound by an import
  and never mentioned again. **0 findings fleet-wide**, which is the honest
  result: every live import of `redaction_gate` / `sanitize_for_rag` /
  `detect_pwned_markers` calls it. Verified by reproducing the incident on the
  real file — `iron-recordings`' `mic_stage.py` is clean with its call and reds
  naming `redaction_gate` with the call removed, which is exactly how the gate
  was lost during the lab port: the import survived, the call did not, and the
  protection became its own appearance. Four legitimate no-call shapes are
  cleared first, all of them observed in the fleet: `__init__.py`, a name in
  `__all__`, an import under `if TYPE_CHECKING:`, and any other reference to the
  bound name (a callback, a registry value, a `functools.partial` — a deferred
  call is a call).
- **SUR004 publisher-without-consumer** — a `capability_field` declaring
  `consumer: frontend` that the `-react` package reads nowhere outside its
  generated OpenAPI types. **2 gaps, reported to the 2 repositories that can fix
  them**: `email_mock` and `phone_mock` occur in `auth-react`'s
  `src/api/generated/schema.ts` and in nothing else, while every sibling field of
  the same two DTOs occurs 14–179 times in hand-written components. Typed,
  published, unread — which is how a dev deployment's screen says "code sent"
  when nothing was sent. Reporting to every repository that can merely *see* the
  gap cost 78 findings to say the same 2 things, so the rule is scoped to the
  publisher and the consumer.

**What these rules do not catch, stated in the docstrings rather than implied:**
prevention *before* the code is written (outside the studio pipeline, code is
written first and checked second — these buy one iteration, not clairvoyance);
a semantic duplicate with no structural signature (SUR001 matches the published
*name*; a reinvention called `IsRealAccount` is invisible to it, and an
AST-similarity heuristic was measured against the fleet's actual renamed
reimplementations — `IsInternalService`/`IsServiceAPIKey` beside
`IsServiceRequest` — and matched none of them while promising noise); predicates,
the genre that leaves no trace at all; a gate passed around instead of called;
and a consumer that reads a field and then ignores it.

**Inert until the contract documents ship.** The index is sourced from the
installed distributions first (`stapel-catalog --from-installed`'s machinery) and
from `--workspace` checkouts second. Today's products pin module versions built
before 0.23.0 taught the scaffold to put `docs/capabilities.json` in the wheel,
so in a product venv the linter emits one honest note and skips — and turns
itself on, per module, as modules republish.

## [0.23.0] — 2026-07-30

### Added — `stapel-catalog --from-installed`: the environment is the source

A committed catalog is a snapshot, and a snapshot without a gate rots
silently. This project proved that on itself twice: the `catalog.json` /
`catalog.md` pair committed at the repo root still described **10** modules
against a fleet of **26**, and the studio's `stack_index.json` still said
`stapel-auth@0.7.5` against `0.18.0` on disk. Both were generated once, by
hand, and never again.

`--from-installed` removes the snapshot from the loop entirely: it sources
the aggregate from the **current environment** — every installed `stapel-*`
distribution that ships `docs/capabilities.json` in its wheel — so the index
becomes a pure function of the lockfile and *cannot* lag the code that will
actually run. Two lookups per distribution: the wheel's own RECORD first,
then a `find_spec` probe of the declared top-level packages for editable
installs (resolves the path without importing the package — no Django
settings are touched). Unions with `--workspace`/paths and dedupes on the
resolved document, so an editable install cannot make a module appear twice.

The counterpart gate, `--check` (rebuild in memory, byte-compare, non-zero
exit), already existed — it just was not wired anywhere. It belongs in the CI
of whichever repo commits the artifact.

### Changed — scaffolded modules ship their contract documents in the wheel

`[tool.setuptools.package-data]` in the library/module template now carries
`docs/capabilities.json`, `docs/flows.json`, `docs/errors.json` and
`CONFIG.MD`. This is what makes `--from-installed` possible at all: a module
that keeps its contract documents repo-only publishes code no agent reading
an installed environment can see. Verified by artifact, not by config — a
built wheel contains the four files, and `--from-installed` in a clean venv
with only that wheel reproduces the module's full index entry (operations,
errors, CONFIG rows). A `tests/test_new_library.py` case now pins it so the
scaffold cannot regress into producing a mute module.

### Removed — the repo-root `catalog.json` / `catalog.md` snapshot

Deleted, not refreshed. They were a hand-run 10-module aggregate with no
consumer anywhere in the fleet (grep-verified) and no gate — exactly the
artifact shape this release argues against. `stapel-tools` deliberately
commits no catalog of its own: the artifact belongs in the repo that
consumes it, behind that repo's `--check` gate.

## [0.22.1] — 2026-07-30

### Added — `surface` reaches `catalog.md`

`stapel-catalog`'s prompt-ready projection now carries a
`**Surface (call these):**` line per module — entry names + kinds, the same
compactness the extension-point line already has. Shipping a section that no
projection reads would have reproduced the exact defect the section exists to
fix. The curated `intent` of each entry stays in `capabilities.json` /
`--index`, where an exact-layer query can afford it. Absent entirely for a
module that declares no `surface_roots`.

## [0.22.0] — 2026-07-30

### Added — `surface`: the third section of `capabilities.json` (`stapel_tools.surface`)

`axes` describe the **configuration** surface ("what can be switched on");
`extension_points` describe the **substitution** surface ("what can be
replaced"). Neither answers the question a product author actually asks —
*"is there already a mechanism for X, and what do I call?"* — so six mechanisms
in one night were built, released, and never picked up: a permission class, a
safety gate, a published capability field, a nav template, a loader factory and
a set of error predicates. Not one of them was findable by a machine reading
the fleet's contracts, and four of the six live in `stapel-core`, which had no
contract document at all — not out of neglect: the format could only describe
axes and OpenAPI operations, and the core has neither.

`surface` is that third section: the **usage** surface. One entry per symbol a
product is meant to call, subclass, mount or read —
`{name, kind, path, intent, instead_of?, consumer?}`.

- **`kind` is a CLOSED vocabulary** of exactly the six observed genres:
  `permission_class`, `gate_function`, `template`, `predicate`,
  `capability_field`, `factory`. Closed on purpose — an open one becomes a heap
  of synonyms (`helper`/`util`/`function`) and a search over it stops working.
  It grows on the seventh incident, not in advance.
- **The entry set is DERIVED, never hand-listed.** A module declares
  `surface_roots` in `docs/capabilities.meta.json` — *scopes*, not symbols — and
  four closed selectors (`permission_classes`, `functions`, `capability_fields`,
  `templates`) expand them by AST. A new export inside a declared root shows up
  by itself and demands an intent; a deleted one takes its stale prose with it.
- **LOUD, not a warning: a selected export with no `intent` fails emission,
  naming the symbol.** A warning would be read zero times. A library that
  exports a symbol it cannot explain in one line has just built the next
  mechanism nobody adopts.
- **`name` is the entry's identity inside the module and is unique.** A
  capability field keeps its class prefix (`RegistrationCapabilities.email_mock`)
  — `email_mock` lives on both the registration and the login DTO, and those are
  two different published promises to two different screens.
- **`instead_of`** names the outside symbols an entry displaces
  (`IsNotAnonymousUser` → `rest_framework.permissions.IsAuthenticated`) — the
  fuel for a duplicate-of-surface check. **`consumer`** names who is obliged to
  read a published field (`email_mock` → `frontend`) — the fuel for a
  publisher-without-consumer check. Both checks are separate work; this release
  ships the data they need.

**Opt-in per module, on purpose.** A library with no `surface_roots` emits
byte-identical output to before, so the section turns no existing CI red and
buys nobody a rush of filler intent lines. What is *not* optional is the
inside of a declared root: once a module declares one, it can never again grow
an unexplained export there.

### Added — `stapel-surface`, for modules with no OpenAPI pipeline

`stapel-surface <repo>` emits a whole `capabilities.json` from the curated meta
layer alone (the `stapel-core` shape), `--patch` injects only `surface` +
refreshed `module`/`version` into a module's existing document (the
`stapel-agent` shape, whose document is still hand-written), and `--check` is
the byte-for-byte drift gate for both.

**`operations_total` is no longer mandatory.** It is emitted only when the
module actually ships a `docs/schema.json`. The core serves no catalogued HTTP
surface, and omitting the counter says that; a mandatory `0` would have been a
claim about the module rather than about the document.

## [0.21.0] — 2026-07-30

### Added — R008 (warning): a lifecycle/security flag inside `defaults=`

`get_or_create(..., defaults={"is_active": True})` reads as an assertion about
the object and is not one: on the *get* branch the dict is never touched, so
the caller silently accepts whatever the stored row says — an account an admin
deactivated, a revoked verification, a flag another service flipped.
`update_or_create` has the mirror problem: the dict IS applied to the found
row, so the same line silently rewrites the flag. Flags checked: `is_active`,
`is_verified`, `is_staff`, and the `*_required` family.

**Warning, and permanently so.** The pattern is often exactly right (a flag
that genuinely only seeds initial state — stapel-auth's TOTP re-enrolment
resets `is_active=False` on purpose), and an error-level rule on a legitimate
idiom gets `# noqa`'d wholesale, which costs more than it saves. The rule's
text names the canon instead of demanding a local fix: the invariant belongs
on the **point of use**, once — stapel-auth gates session issuance on the live
account state, so a deactivated user cannot get in no matter which
`get_or_create` created the row.

Fleet measurement before release: 4 findings across the stapel libraries
(auth 2, currencies 1, notifications 1), 3 in the legacy marketplace
checkout, 4 more in stapel-studio's vendored copies of the same files, 0 in
the product. The most interesting one is real: `stapel_auth/sso_service.py`
creates the SSO user with `is_active: True` in `defaults` — for an existing
deactivated account that value does nothing, which is precisely why the gate
has to be at session issuance.

### Added — CFG005: a library's CONFIG.MD row must name a knob the library has

CFG003 says "a CONFIG.MD row read nowhere in the project is stale" — and then
exempts every row owned by a stapel lib, on the assumption that the lib reads
it internally. Nothing checked that assumption, and it is exactly where the
defect lived: a switch documented as "turn it off without a deploy" that was
never introduced in the owning namespace at all, so it could not be turned
off. CFG001 was the wrong class for it (it catches a read outside settings;
here there was no read *anywhere*, which is the defect).

CFG005 is that missing mirror, and it runs where the assumption is checkable —
in the **library checkout** (a `stapel-*` `pyproject.toml`, no `manage.py`).
For every row under the library's own `## stapel-<lib>` owner section, the key
must exist in the library's code: in an `AppSettings(defaults=...)` namespace
(resolved through the `DEFAULTS = {...}` module constant every lib's `conf.py`
uses, one level into nested blocks), in a `declare_config`, in a config read,
or at minimum named as a literal / setting somewhere. Docstring and comment
mentions do **not** count — a key that appears only in prose is documented,
which is the thing being questioned.

Measured on the fleet before release: 0 findings across all 20 library repos
that ship a CONFIG.MD (the strict "must be in `defaults`" formulation alone
gave 85 — all false, from keys wired through helpers, module constants or flat
Django settings; the released rule reports none of them). Verified by planting
the original offending row back into `stapel-recordings/CONFIG.MD`: it reds by
name, and goes green again when removed.

### Added — CFG000: the registry law is no longer opt-out by omission

A project with no `CONFIG.MD` had CFG002/CFG003 **silently skipped** and a
green gate — the note saying so went to stderr, and downstream pre-commit
configs simply recorded the fact and moved on ("CFG002/CFG003 skipped
anyway"). CFG000 reports the missing registry as a **warning**: visible in
every `stapel-verify` run, still not failing a build that has not done the
CONFIG.MD sweep. Raised only for a unit that has configuration to register (a
`manage.py` service, a stapel distribution, or any file that reads a config
key) — a TS package or a spec repo has no registry to be missing.

Fleet count at release: 15 stapel repos + the product + 2 service checkouts.

## [0.20.0] — 2026-07-26

### Fixed
- **`stapel-nginx-cache-lint` no longer reports "clean" about a target it never
  read.** A path with no nginx conf printed the note "nothing to check" to
  stderr and "No SPA cache-canon issues found" to stdout — and the second line
  is what a reader, or a CI log scraper, sees. It now says "Checked 0 nginx
  confs … nothing was verified". Exit stays 0 (a library repo legitimately has
  no nginx conf), but a gate that reports success on zero inputs is the same
  defect class this linter exists to catch.

### Added — `stapel-nginx-cache-lint`, the SPA cache canon made machine-checkable

The canon (owner directive, 2026-07-26) is two opposite halves: the thin,
UNHASHED entry document must revalidate on every load, and content-hashed
build artifacts must be cached long and `immutable`. The scaffold template now
emits that shape — but a template only helps a project generated after it, and
the incident happened in a hand-maintained conf. This is the enforcement layer
for projects that already exist.

The incident it encodes (a client stand): `location /` carried BOTH
`expires 1d` AND `add_header Cache-Control "public, must-revalidate"`. nginx
emits its own `Cache-Control` for `expires` and appends yours on top, so the
response carried two `Cache-Control` headers; a client combines them
(RFC 9111 §5.2) into `max-age=86400, public, must-revalidate` and honours the
max-age. A freshly deployed frontend fix stayed invisible for up to 24 hours —
and a live verification of that fix read the stale bundle and drew the wrong
conclusion.

Rules, over `service-configs/nginx*/`:

- **NGX001** (error) an entry-document / SPA-fallback location is cacheable.
- **NGX002** (error) a hashed-asset location is not `immutable` (or is cached
  for under a day).
- **NGX003** (error) a location emits both an `expires` directive and an
  explicit `add_header Cache-Control` — the double-header defect itself, on
  any location, cacheable or not.
- **NGX004** (warning) an entry document declares no cache policy at all, so a
  client may apply heuristic freshness (RFC 9111 §4.2.2).

`--live BASE_URL` additionally checks what a deployed stand ACTUALLY serves —
it fetches the entry document, asserts it revalidates, then follows the first
hashed asset the document itself references and asserts that one is immutable.
A fixed conf that was never deployed is still stale, and that is the half a
static check cannot reach.

Composed into `stapel-verify`, which every generated project's pre-commit
already runs — so an existing project picks the gate up on its next
stapel-tools upgrade, with nothing to regenerate. Models nginx's real
semantics: `expires off` emits nothing (the only value safe to combine with an
explicit header), `expires` is inherited from the enclosing block, and
`add_header` does NOT merge (any add_header in a location replaces the whole
inherited set). Deliberately silent on `proxy_pass` locations, on `/media`
(user uploads are never hashed) and on a bare `location /static/` (Django
collectstatic is content-hashed only under a manifest storage). Suppress a
justified exception with `# noqa: NGX00x` on the location line.

### Fixed — generated projects were red on their own `manage.py check`

No settings tier and no generated env file carried `FRONTEND_URL`, so every
project this generator produced failed `stapel_auth.E003` the moment it ran
with `DEBUG=False` — the monolith `check` gate, the boot-smoke tier, and a
client's very first prod boot. The check is right: every off-session redirect
the auth pair issues (SSO callback, magic link, QR account-conflict,
OTP-challenge continuation, security verification links) resolves against that
origin, and so do stapel-billing's Stripe checkout/portal returns and
stapel-notifications' links. The templates were wrong.

- `config/settings/base.py` (monolith/microservices) reads `FRONTEND_URL` from
  the environment with **no** fallback — base is what `prod.py` and staging
  star-import, and a dev default there is precisely the leak E003's hint warns
  about.
- The localhost fallback lives in `config/settings/dev.py` only; the minimal
  preset's single-module equivalent keeps it inside the existing non-prod
  branch, beside `SECRET_KEY`'s.
- `config/settings/boot_smoke.py` supplies its own gate-only value, the way it
  already seeds `SECRET_KEY` — that tier runs standalone with no env sourced.
- `.env.example`/`.env` (all three presets) carry `FRONTEND_URL` set to the
  project's declared public URL, documented; the committed dev `.env.local`
  carries the local origin.
- New gate: `manage.py check` under the **prod** tier fed the project's own
  generated `.env`, plus its negative twin — drop the key and E003 must fire
  again.

## [0.19.0] — 2026-07-22

### Added — media read-path auto-wiring (the frontend half of the descriptor)

When a scaffold wires a media source (`cdn`, or a `profiles` avatar), the
generated frontend now gets:

- `@stapel/image` as a dependency (`FRONTEND_IMAGE_VERSION`), so `<Image>` can
  render the `StapelImage` descriptor the backend denormalizes.
- An `AGENTS.md` §7 "Rendering images" rule — the one agents kept getting
  wrong: a media ref arrives as a `*_image` `StapelImage` (`avatar_image`, …);
  render it ONLY with `<Image meta={...}>` (measures the slot × DPR × aspect,
  blur-up), NEVER a bare `<img src>`/`<Avatar src>`, and never hardcode a tier
  or the 16px `preview_b64`. If a payload carries an image ref with no
  descriptor, the backend serializer is missing `stapel_core.media.image(...)`.

## [0.18.0] — 2026-07-20

### Fixed — generated monolith mismounted every feature lib (high-priority)

`new_service.py`'s `_url_include` (the function that renders each selected
Stapel feature lib's `path(..., include(<app>.urls))` row into a generated
service's `config/urls.py`) mounted EVERY lib under the hosting SERVICE's own
shared `{url_prefix}api/` (its slug, e.g. `"app/api/"` for a monolith) —
except `stapel_cdn`, hand-special-cased to its real `"cdn/api/"` mount. A
monolith combining more than one feature lib collided every one of them onto
the identical Django path; the generated frontend's api clients (`/<lib>/api/
v1/...`), the generated nginx proxy (per-lib `/<lib>/api/`) and the §57
reserved-paths canon all expected each lib at its OWN prefix, so a generated
fullstack project 404'd on every lib's API. The bug was invisible for a
dedicated single-lib microservice whenever the service's own slug happened to
equal the lib's key (the common case) — it only manifested the moment a
monolith combined libs, or a microservice's slug diverged from its lib's key.

- New `stapel_tools/_url_mounts.py` — the single source of truth for a
  lib's Django mount prefix, derived from `create_project.STAPEL_LIBS`
  (cross-checked lib-by-lib against each sibling checkout's actual urls.py/
  urls_v1.py, not merely trusted from the registry, and against the one
  hand-wired working reference, a client backend's own `config/urls.py`, for auth/
  workspaces/profiles/notifications/calendar/recordings/cdn). One documented
  outlier override (`stapel_translate`, whose own urls_v1.py hardcodes its
  full `"translate/api/v1/..."` prefix internally — mounts at the bare
  project root instead of doubling the segment).
- `new_service.make_context`'s `_url_include` now consults this map for every
  registered Stapel lib — `stapel_cdn` is no longer a hand-special-case, just
  one entry in the same general mechanism. A project-local/custom app not in
  the registry keeps the old shared-service-prefix fallback (no data to do
  better for it).
- `create_project._create_minimal`'s url-include rendering now goes through
  the same helper instead of a second, slightly different ad hoc default —
  one mechanism for monolith, microservices and minimal generation.
- Found and fixed while building the per-lib map: `STAPEL_LIBS["categories"]`
  and `STAPEL_LIBS["listings"]` declared a bare `"<mod>/"` mount (assumed to
  match calendar/video's "bakes api/ into its own urls" shape at onboarding
  time) but their own urls.py docstrings actually read like auth/cdn's — no
  internal `api/` segment, host must supply `"<mod>/api/"`. Fixed to
  `"categories/api/"` / `"listings/api/"` (this also fixed a latent,
  independent mismount in the `minimal` preset for these two libs).

### Verification

- `tests/test_create_project.py::TestMultiLibMonolithMountsEachLibUnderItsOwnPrefix`
  — a monolith with auth+profiles+calendar+cdn mounts each under its own
  prefix (not the shared service prefix), a real `django.urls.resolve()`
  reaches a view for a real operation path per lib (CI-safe auth+gdpr
  variant always runs; the fuller auth/profiles/calendar/cdn variant skips
  cleanly when those sibling packages aren't importable), and nginx-local/
  prod-nginx/Vite/`reserved-paths.json` all agree with the Django mounts.
- `tests/test_create_project.py::TestSingleAndNoLibScaffoldUnaffected` — a
  monolith with zero or one feature lib, and a standalone
  `stapel-new-service` microservice, still mount correctly (the shapes the
  bug was invisible for).
- `tests/test_registry_onboarding.py` / `tests/test_catalog_index.py` —
  updated for the categories/listings mount correction.

### Bump rationale

Minor (0.17.0 → 0.18.0): a correctness fix, but it changes generated output
(every non-cdn feature lib's url mount in a monolith with 2+ libs, plus
categories'/listings' mount in every preset).

## [0.17.0] — 2026-07-20

### Added — cdn auto-wiring

Generalizes a hand-applied client avatar fix (11 hand-edited files) into
`stapel-create-project`'s monolith scaffold: selecting `cdn` in `--modules`
now auto-wires the FULL stack instead of only installing `stapel_cdn` as a
dependency — closing the "the cdn module exists, nothing serves it" gap
(every generated project would otherwise 404 on `/cdn/api/...` and 413 on
real uploads). Everything below is conditional on `cdn` being selected; a
project without it is byte-identical to the pre-fix scaffold.

- `new_service.make_context` — `stapel_cdn`'s url mount is now the literal
  `path("cdn/api/", include("stapel_cdn.urls"))`, not the generic
  `{url_prefix}api/` pattern every other feature lib shares in a monolith.
  Matches nginx's own GENERATED `^~ /cdn/api/` proxy (already built from
  `STAPEL_LIBS["cdn"]`'s default url_prefix) — without this, nginx forwarded
  `/cdn/api/...` to a Django that only knew `{url_prefix}api/...` for it, a
  guaranteed 404.
- `create_project.create_project` — auto-injects a self-documenting
  `STAPEL_CDN = {"ASSET_TYPES": ("avatar",), "ENABLED_SUBMODULES":
  ("images",)}` block (both are stapel-cdn's own library defaults; rendered
  explicitly so the generated settings state intent instead of silently
  relying on upstream defaults) whenever cdn is selected, plus
  `STAPEL_PROFILES = {"PROFILES_AVATAR_CHECK": "comm"}` when profiles is
  ALSO selected. Never overrides an explicit `--module-config` entry.
- `create_project._append_cdn_pip_requirement` — appends
  `stapel-cdn[images]>=<pin>,<<ceiling>` to the generated service's
  `requirements.txt`, independent of whether `stapel_cdn` itself lands via
  git submodule or pip: the `[images]` extra's native dependency (pyvips)
  is never satisfied by vendoring stapel_cdn's source alone.
- `_templates.DOCKERFILE_CDN` — a multi-stage `vips-builder` → runtime
  Dockerfile (mirrors `svc-stapel-studio/Dockerfile`, the verified libvips
  container precedent) selected instead of the plain single-stage
  `DOCKERFILE` whenever the service installs `stapel_cdn`, so `import
  pyvips` resolves at runtime without a compiler in the final image.
- `_frontend_templates.render_cdn_lib_ts` — writes
  `frontend/src/lib/cdn.ts` (a documented STOPGAP — no dedicated
  `@stapel/cdn-react` client pair exists yet) exporting `avatarUrlFor(ref)`,
  wired into `ProfileSettings` (`render_routes_tsx` — the LIVE mount path,
  since profiles always carries a nav mirror — and defensively into
  `render_modules_tsx`'s `ModulesPanel`) whenever profiles-react is also
  wired. `render_modules_tsx` additionally registers a stopgap `cdn`-keyed
  client in the generated `<StapelProvider clients={{...}}>`, reusing the
  primary pair's client — mirrors the hand-applied client fix's
  `clients: { cdn: stapelClient }` — so core's `useStapelClient("cdn")` seam
  (called unconditionally by `ProfileSettings`' avatar-upload hook) never
  throws for want of a registered client.
- nginx's `client_max_body_size 50m;`/`location /media/` and the Vite dev
  proxy's `/media/` rule were ALREADY unconditional/generic (no code
  change needed) — the `/cdn/api/`+`/cdn/swagger/`+`/cdn/admin/` proxy rows
  were already GENERATED per-lib too (`_reserved_backend_prefixes`); this
  release adds explicit regression tests locking both in as this feature's
  own numeric gate.
- New tests: `tests/test_create_project.py::TestCdnAutoWiring` (8 cases —
  INSTALLED_APPS+url mount, settings block, module_config override, pip
  requirement, Dockerfile, ADO001 lint, byte-identical-without-cdn
  regression) and `tests/test_frontend_scaffold.py::TestCdnFrontendAutoWiring`
  (5 cases — client registration, avatarUrlFor wiring, cdn-without-profiles,
  nginx/vite proxy, byte-identical-without-cdn regression).
- Known follow-up (not built here): promoting `frontend/src/lib/cdn.ts`'s
  stopgap logic into a real `@stapel/cdn-react` client pair, which would
  drop the host-registered `cdn` client override entirely.

## [0.16.0] — 2026-07-20

### Added — scripted-fullstack navigation, scaffold half (Ф1)

The lib-side nav foundation (`@stapel/shell-react`'s `resolveNav`/
`<AppShell/>`, `@stapel/core`'s `NavEntry`/`PackageNavManifest` types, and
`nav-manifest.json` on auth-react/profiles-react/notifications-react)
shipped to stapel-react main but isn't published to npm yet. This release
is the SCAFFOLD half: `stapel-create-project` now generates a real
react-router v7 navigated app scriptedly (no LLM) instead of a single
unrouted `<App/>`, whenever `--auth`, `--landing`, or a selected module
with a mirrored nav surface is in play.

- `FRONTEND_ROUTER_DEPS` (`create_project.py`) — `react-router` pinned to
  the latest v7 release (`7.18.1`, verified via `npm view "react-router@^7"
  version` — the PLAIN `npm view react-router version` dist-tag is now a
  v8 major and would silently pull an incompatible one). Added to the
  generated `frontend/package.json` whenever routing is active.
  `FRONTEND_SHELL_REACT_PACKAGE`/`_VERSION` pin `@stapel/shell-react`
  ahead-of-npm (not published yet — 404s on npm today; pinned from the
  sibling stapel-react checkout's own package.json, same discipline as
  `STAPEL_LIBS`' `ahead_of_pypi` flag), added whenever a selected pair
  contributes nav entries.
- `FRONTEND_REACT_LIBS["auth"|"profiles"|"notifications"]["nav"]` — a
  manually PINNED MIRROR of each pair's own `nav-manifest.json` (auth.login
  + auth.security, profiles.settings, notifications.feed). New
  `scripts/check_nav_manifest_sync.py` — a drift gate (peer of the
  pin-verification comments) diffing the Python mirror against the sibling
  stapel-react checkout's real `nav-manifest.json` files; skips cleanly
  when that checkout isn't present.
- New generated files (`_frontend_templates.py`): `src/nav.generated.ts`
  (bakes `INSTALLED_NAV_MANIFESTS` at codegen time, computes `RESOLVED_NAV`
  by calling the real `resolveNav` against the committed
  `stapel.nav.json` at import time — the same call `<AppShell/>` itself is
  built on), `src/routes.tsx` (`createBrowserRouter` — react-router v7
  ships v6-future behaviour as its own default, no future-flags object to
  emit), `src/ProtectedRoute.tsx` (gates `/app` on
  `useActiveSessionReady`/`useAuthSessionState`, both already-published
  hooks — no auth-react change needed), `stapel.nav.json` (empty
  `{"overrides": {}}` override channel, deep-merge-over-default like
  `stapel.theme.json`), and `src/LandingPage.tsx` (`--landing` only, styled
  entirely through `cssVar("<role>")` §68 tokens, no raw hex).
- `main.tsx` mounts `<RouterProvider router={router}/>` (wrapped in
  `<ModulesProvider>` when any `@stapel/<module>-react` pair is also wired)
  once routing is active; a selection with none of `--auth`/`--landing`/a
  nav-bearing module collapses to the EXACT prior `<App/>` output, byte for
  byte (regression-tested).
- New CLI flags: `--landing` and `--auth`/`--no-auth` (default: derived
  from whether the `auth` module is selected).
- New `TestFrontendNavWiring` (`tests/test_frontend_scaffold.py`, 7 tests)
  plus 2 pre-existing `TestFrontendReactWiring` tests updated to select a
  non-nav-bearing module combo (their App.tsx/modules.tsx assertions no
  longer apply to a nav-bearing selection, which now routes instead).

Deferred to post-publish: an actual `npm ci && npm run build` against a
generated project — `@stapel/shell-react` isn't on npm yet, and
auth-react/profiles-react/notifications-react's last PUBLISHED releases
predate their `nav-manifest.json`/`NavEntry` core types. The import-graph
gate (every non-relative import resolves to a declared `package.json` dep)
covers everything short of an actual install today.

## [0.15.0] — 2026-07-19

### Fixed — monolith preset shipped no root controls surface (studio e2e-3f018cc3, R3/§44 follow-up)

Live studio runs run `make -C <assembled_root> lint/controls/test/boot-smoke`
at the generated project's ROOT regardless of preset. The minimal preset
always wrote a root `Makefile` with those targets; the monolith preset's
Django backend lives inside `svc-<slug>/` instead and never got a root
`Makefile` at all — every live monolith run failed the architect's lint gate
unfixably (the architect can't create root build files), blocking the
fullstack pipeline entirely. Closed, deletion-driven:

- New root `Makefile` for monolith (`MONOLITH_MAKEFILE`,
  `_compose_templates.py`) — `.PHONY: controls lint test boot-smoke`,
  `controls: lint boot-smoke test`, each target delegating into
  `svc-<slug>/`. Target names and `controls` semantics match the minimal
  preset's own Makefile 1:1, so the studio contract is preset-agnostic.
  Backend-only for now (a comment says so); `frontend/`'s own `npx eslint .`
  is a separate stage, not silently dropped.
- New `svc-<slug>/Makefile` (`SVC_MAKEFILE`, written by `scaffold_service` —
  also reaches every `stapel-new-service`-created service, monolith or
  microservices) exposing the same four targets standalone: `lint` runs
  `ruff check .`, `test` runs `pytest -q`, `boot-smoke` runs `manage.py
  check` under a new `config/settings/boot_smoke.py` tier.
- New `svc-<slug>/pyproject.toml` (`SVC_PYPROJECT`) — the service had NO
  ruff config before, so `ruff check .` (once the Makefile existed) would
  have run under bare defaults and flagged the Django settings tiers'
  intentional star-imports (`from .base import *`) as 25 false-positive
  F405/F403/E402/I001 errors. Selects the same rule set as the minimal
  preset (`E,F,W,I,B,UP`) with one addition: `config/settings/*.py` is
  exempted from F403/F405 (the star-import pattern is Django's own
  convention across settings tiers, not a bug).
- New `svc-<slug>/config/settings/boot_smoke.py` (`BOOT_SMOKE_SETTINGS`) —
  the monolith counterpart of the minimal preset's
  `config/settings_boot_smoke.py` (R3/§44 was minimal-only until now).
  Layers over `.base`, not `.dev`/`.local`: the dev tier adds
  django-debug-toolbar to `INSTALLED_APPS`, whose SQL panel unconditionally
  probes `django.contrib.gis` at `AppConfig.ready()` time — an environment
  fragility (observed as a raw `OSError` crash on a host with a
  broken/partial GDAL native lib, uncaught by the toolbar's own
  `except ImportError` guard) this gate must not inherit. Also seeds
  `os.environ["SECRET_KEY"]` with an insecure dev-only fallback when unset:
  `base.py` carries no fallback of its own (only `dev.py`'s does), and
  stapel_core's `config.E001` system check resolves required keys via
  `os.environ` directly — independent of any `django.conf.settings` value —
  so this gate must run standalone (no shell-sourced `.env`, no docker)
  straight after generation.
- `ruff>=0.4` added to the service's `requirements.txt` dev/test section
  (it was entirely absent — `make lint` had nothing to run against).
- Second generator defect found and fixed while getting the assembled
  monolith controls-green from birth: `BASE_SETTINGS`/`DEV_SETTINGS`
  (`_templates.py`) carried 4 extraneous f-string prefixes (F541) and 2
  import-order violations (E402); `ASGI_PY`/`WSGI_PY`/`URLS_PY`/
  `PROD_SETTINGS` carried unsorted import blocks (I001); `MODELS_PY`/
  `ADMIN_PY`/`MODULE_MODELS`/`MODULE_ADMIN` carried an always-unused import
  on a fresh scaffold (F401, silenced with an explanatory `# noqa`). All
  fixed at the template source, verified via a real `ruff check .` run
  (`All checks passed!`) against a freshly assembled monolith.
- Known residual gap: `make test`/`make controls` need a live Postgres
  (`docker compose -f docker-compose.local.yml up db` — same as any
  monolith dev workflow, not new) — not exercised by this fix's own test
  suite for that reason. microservices shares the missing-root-Makefile gap
  (confirmed: a fresh `stapel-example-microservices`-shaped assembly has no
  root Makefile either) but starts with zero services to lint until
  `stapel-new-service` is run, so it is not closed here — follow-up.

## [0.14.0] — 2026-07-19

### Added — frontend wiring: scaffold the selected `@stapel/<module>-react` pairs (owner directive, frontend-wiring gap)

The generated `frontend/` used to be a generic Vite+React shell that never
wired a project's selected feature libs' React counterparts, even when a
published `@stapel/<module>-react` pair existed for one. Closed, data-driven:

- New `FRONTEND_REACT_LIBS` registry (`create_project.py`) maps each
  `STAPEL_LIBS` key with a published pair (`auth`, `billing`, `calendar`,
  `notifications`, `profiles`, `recordings`, `workspaces` — versions pinned
  against both the sibling `stapel-react` checkout AND live
  `npm view @stapel/<name>-react version`, identical for all seven) to that
  pair's `create<Module>Runtime`/`<Module>Provider`/`register<Module>I18n`
  exports and, where genuinely zero-required-prop, its `/default` antd-skin
  top-level component (`AuthPanel`, `NotificationFeedList`,
  `ProfileSettings` — read off each pair's own prop interfaces, not
  guessed; `workspaces`' `/default` components all require a `workspaceId`
  the scaffold can't fabricate, so it stays provider-only).
- `frontend/package.json` gains the selected pairs' deps + `@stapel/core` +
  `@tanstack/react-query`, plus `antd`/`@stapel/tokens-antd` IFF a selected
  pair mounts a `/default` skin — never for a headless-only selection
  (billing/calendar/recordings ship no antd peer dep at all).
- New generated `frontend/src/modules.tsx` — the data-driven registry: one
  shared `<StapelProvider>` (first selected pair as the default client,
  every other pair via `clients={{ "<mod>": ... }}`, the exact multi-pair
  composition `@stapel/core`'s own README documents) wrapping one
  `<XProvider>` per selected pair (`ModulesProvider`), plus `ModulesPanel`
  mounting every selected pair's zero-config default component wrapped once
  in antd's `<ConfigProvider theme={toAntdThemeConfig("light")}>` (§68
  bridge). Regenerating this file is "change the module selection", never a
  hand-edit — adding a pair later is data, not code.
- `frontend/src/App.tsx` switches to a second, still-STATIC template
  (`APP_TSX_WITH_MODULES`) that imports `ModulesProvider`/`ModulesPanel`
  from `./modules.js` whenever the selection has >=1 react-paired module;
  a selection with none gets the byte-identical prior clean shell (no
  `modules.tsx`, no package.json churn — regression-tested).
- `tests/test_frontend_scaffold.py::TestFrontendReactWiring` — exact
  dependency-set assertions, version pins, provider/runtime wiring per
  selected pair, the zero-config-vs-provider-only default-component split,
  the import-resolves-to-a-declared-dep "compiles conceptually" gate, and
  the clean-shell regression for a selection with no react-paired module.

### Added — scaffold `stapel.theme.json` + `stapel-tokens`-bin pre-commit hook (§68 Ф5, color-token-matrix)

§68's neutral colour-role dictionary now reaches the `stapel-create-project`
monolith scaffold, so a freshly generated frontend starts with a real,
themeable colour source instead of hardcodes — and the generator is called
through `@stapel/tokens`' own published bin, never vendored:

- `frontend/stapel.theme.json` — the neutral role dictionary (`surface*`/
  `text*`/`border*`/`brand*`/`link*` + `success`/`warning`/`error`/`info` ×
  `{base, -bg, -border, -on}`), seeded with a sensible bluish `brand` and
  standard status colours, light+dark, in `_frontend_templates.THEME_JSON`.
- `frontend/package.json` gains the `@stapel/tokens` devDependency and
  `gen:tokens`/`gen:tokens:check` scripts calling the published
  `stapel-tokens` bin directly (`--targets core` by default — the default
  studio delivery is antd, self-sufficient; Tailwind stays opt-in, and if a
  project does add it the bin's `tailwind@4` `@theme` adapter is the target,
  never the legacy v3 RGB-triplet one).
- New `.pre-commit-config.yaml` hook `tokens-check` (frontend projects
  only) — `npm run gen:tokens:check` in `frontend/`, same
  regenerator-of-everything-that-can-be-regenerated shape as
  `config-manifest-check`/`reserved-paths-check`/`gen-client-check`; fails
  the commit on drift, auto-fix is `npm run gen:tokens` (no `:check`).
- `AGENTS.md`'s generated §5 (generated-artifacts table) and §6 (frontend
  rules) now spell out, in the generated project's own AGENTS.md, that
  colours live in `stapel.theme.json` → semantic roles, that **the default
  button colour is the `brand` role**, and how to re-theme (edit
  `ramps`/`core` → `npm run gen:tokens` or just commit — the pre-commit
  hook regenerates and gates drift).
- No forked/vendored copy of the generator anywhere in the scaffold
  templates — the exact `gen-tokens.mjs`/`tokens-lib.mjs` failure mode the
  color-token-matrix spec diagnosed in a live host is closed by
  construction (regression-tested: `TestThemeJsonScaffold::
  test_no_forked_generator_vendored_into_scaffold_templates`).

## [0.12.0] — 2026-07-17

### Added — `stapel-gen-client` + `stapel-docs`: the regenerator-of-everything pre-commit surface (owner directive)

Owner directive: "в pre-commit должен быть регенератор ВСЕГО, что можно:
клиентов (если был оверрайд), CONFIG.MD с полной сводкой энвов, документация
по api/флоу — в идеале двуязычная." CONFIG.MD/reserved-paths/PRESENTERS.MD
regeneration already existed (§57); this release closes the other two:

- **`stapel-gen-client`** — tier 2 of the two-tier answer to "our profile
  is overridden, its frontend pair needs to handle that"
  (`docs/pending/profile-fields.md` "Дополнение владельца" §17.07): a
  universal, non-library-specific command that regenerates a typed TS
  client from a PROJECT's OWN `schema.json` into
  `frontend/src/api/generated-override/<module>/schema.ts`, reusing
  openapi-typescript (the exact engine stapel-react's own
  `scripts/gen-api.mjs` already uses) via `npx` rather than reimplementing
  it. Gated on `override_active()` — a non-empty `STAPEL_SWAP = {...}`
  anywhere in the project, or an explicit `stapel.override.json`
  `"clientOverride"` flag — so the `gen-client-check` pre-commit hook is a
  silent no-op on every project that hasn't overridden anything yet, and
  comes alive automatically the day one does. `--check` is the drift gate,
  `--force` bypasses the gate for manual runs.
- **`stapel-docs`** — bilingual `docs/api.en.md` + `docs/api.ru.md`
  generation from a project's `schema.json`/`flows.json`/`errors.json`
  (endpoints + DTO fields sourced from backend docstrings, R004 canon; flow
  user-stories; error catalog). Where a module already ships a Russian
  translation (`translations/flows.ru.json`/`translations/errors.ru.json`
  — the stapel-translate precedent) it's used verbatim; otherwise the
  English text is shown with an honest `(en)` marker, never fabricated.
  Supports the monolith `codegen/generated/` aggregate (re-split into
  per-module sections by path prefix), per-service/vendored `docs/`
  checkouts, and the literal `<mod>/api/v1/schema.json` shape. `--check`
  is the `api-docs-check` pre-commit drift gate; a project with no
  `schema.json` yet is a graceful no-op.
- New shared discovery module `_docgen_scan.discover_modules()` — the one
  scanner both commands key off, so a project's doc sections and its
  client-override folders always agree on module names.
- `.pre-commit-config.yaml` template gains `api-docs-check` (every project
  type) and `gen-client-check` (frontend-carrying project types); AGENTS.md
  template gains a "Generated artifacts" table naming every regenerator and
  its source, plus a frontend bullet on the generated-override seam;
  README "Checks" section templates and this repo's own README document
  both new commands.

## [0.11.5] — 2026-07-17

### Added — `stapel-catalog --index`: the full machine index (agent-knowledge-base.md §64 "Волна 1")

`docs/pending/agent-knowledge-base.md` §64 found the catalog aggregator's
mechanism complete but its artifact never materialized on disk, and flagged
it as the cheapest unblock for the ADVISOR exact-layer (stapel-studio's
`studio_cto.advisor_index`, which already documented the consumer shape it
expects — this release is the producer side.

- `build_index()` extends `build_catalog()`'s per-module aggregate with,
  per module: `flows` (verbatim `docs/flows.json`, `[]` if the module hasn't
  documented any — an honest gap, not fabricated narrative), `errors`
  (verbatim `docs/errors.json`), `config_md` (CONFIG.MD table rows, key
  omitted for a module without one yet), `stapel_libs` (the
  `STAPEL_LIBS` registry's `url_prefix`/`requires`/`pin` for that module,
  omitted for an unregistered module) and, when a matching `-react` sibling
  package exists, `components` (operations/hooks/demos projected from its
  `manifest.json`).
- New CLI surface: `stapel-catalog --index -o catalog.json [--workspace W]
  [--react-root R]` emits the single-file full index; `--check` drift-gates
  either mode (index or the classic catalog.json+catalog.md pair) without
  writing.
- `catalog.json`/`catalog.md` are materialized at the repo root as a real
  snapshot of the current workspace (10 modules with a swept
  `capabilities.json` today) — the artifact existed only as an unrun
  mechanism before this release.

## [0.11.4] — 2026-07-17

### Fixed — ADO001 false positive on stapel-tools' OWN generated monolith

Three v0.11.x tags in a row (0.11.1/0.11.2/0.11.3) failed their own release-
gating `e2e-generated-project` CI job at the `stapel-verify` step:
`stapel-adoption-lint` reported `ADO001` ("module 'stapel_auth' is installed
and ships a urlconf but is not mounted") for every HTTP-capable feature lib
in a freshly generated monolith — even though `config/urls.py` genuinely
mounts each one (`path(f"{url_prefix}api/", include("stapel_auth.urls"))`,
this canon's own mount idiom — see `_templates.URLS_PY` /
`new_service.make_context`; the prefix is a runtime `settings.URL_PREFIX`
value, so the route is written as an f-string, not a plain string literal).

Root cause was in the linter, not the generator: `adoption_lint._route_literal`
only recognized `ast.Constant` route arguments, so an f-string route parsed as
neither a constant nor anything else it handled — `_walk_patterns` bailed via
its `raw_route is None` guard *before* ever inspecting the `include(...)`
target one argument over, silently dropping the mount from `ADO001`'s
`mounts` set.

- **`_route_literal` now also renders `ast.JoinedStr`** (f-string) routes:
  literal segments kept verbatim, each dynamic `FormattedValue` replaced with
  a `"{}"` placeholder (same normalization `re_path` regex groups already
  get) — enough for `ADO001`'s mount detection, and a reasonable
  best-effort route for `ADO002`'s duplicate-route check too.
- New regression coverage: `tests/test_adoption_lint.py` (mount via an
  f-string route) and `tests/test_create_project.py`
  (`TestGeneratedMonolithPassesAdoptionLint`) — the latter drives
  `create_project()` for real (monolith + `auth`) and asserts
  `stapel-adoption-lint` reports zero `ADO001` findings, so this specific
  generator/linter interaction can't silently regress again.

Verified locally end to end (assemble → `stapel-verify` 0 errors → live OTP
circle → frontend build → nginx circuit), including inside a clean
`python:3.12-slim` container mirroring the CI job, before retagging.

## [0.11.3] — 2026-07-17

### Fixed — reserved-prefix canon: a module's bare root belongs to the frontend

Live-run collision (owner report): a generated nginx/Vite rule reserved a
selected lib's ENTIRE prefix (`location /calendar/ { proxy_pass ...; }`),
silently swallowing an identically-named frontend SPA page (`/calendar` —
the calendar view). Root cause: `_reserved_backend_prefixes` reserved a
module's bare root defensively ("so a future root-mount lands already
proxied"), which is exactly what a frontend router also needs.

- **Reservation narrowed to named sub-surfaces**: `/<mod>/api/`,
  `/<mod>/swagger/`, `/<mod>/schema.json`, `/<mod>/admin/` — the sub-surfaces
  our canon's generic per-service URLconf (`URLS_PY`) would mount if that lib
  became its own service — never the bare root or an arbitrary sub-path
  (both stay the frontend catch-all's). `admin`/`staticfiles`/`media`/the
  project's own slug keep their full-subtree reservation (unchanged — those
  genuinely own their whole namespace today). Applies to all three
  consumers: local-nginx (`^~`/`=` locations on the sub-surface), prod-nginx
  (same), and the Vite dev proxy.
- **New `reserved-paths.json`** at the generated project root — the single
  source every consumer above renders from, schema agreed with
  `@stapel/eslint-plugin`'s `no-reserved-backend-route` rule:
  `{"reservedPathPrefixes": [...]}`, a flat array of `/`-leading prefixes.
  The generated `frontend/eslint.config.js` points
  `settings.stapel.reservedPathsFile` at it; `@stapel/eslint-plugin` +
  `eslint` are now frontend devDependencies.
- **New `stapel-reserved-paths` CLI** (`--check` for the pre-commit drift
  gate, no-flag to regenerate) — wired into a monolith's
  `.pre-commit-config.yaml` as `reserved-paths-check`, next to
  `config-manifest-check`/`presenter-catalog-check`.
- **AGENTS.md**'s reserved-namespace rule reworded: a lib's bare `/<mod>`
  root is the frontend router's; only its named sub-surfaces are the
  backend's.
- **CI**: the live nginx circuit (`ci.yml`/`publish.yml`) now asserts a
  module's bare root resolves to the frontend (200, not a redirect into the
  backend reservation) and its `/api/` sub-path still resolves into the
  (down, in this nginx-only circuit) backend reservation (502 — proves
  routing, not content).

## [0.11.2] — 2026-07-17

### Changed — env/deploy canon revision (owner decisions after the live run)

- **`.env.local` is COMMITTED** (renamed from `.env.dev` — "dev" reads as the
  dev STAND; this file is strictly the local machine). Deterministic,
  recognizably dev-marked values only: `django-insecure-dev-*` SECRET_KEY/JWT
  (the prefix stapel-core's prodguard already refuses at prod boot — no new
  core mechanics), `POSTGRES_PASSWORD=stapel` (refused by guard_db_password),
  admin/admin superuser, and an explicit `STAPEL_LOCAL_ENV=1` flag. Clone →
  `docker compose -f docker-compose.local.yml --env-file .env.local up` works
  with zero manual config. The stand names `.env.dev`/`.env.stage`/`.env.prod`
  are RESERVED and gitignored (generated per stand, never committed).
- **`deploy/` scripts generated with a hard gate** (`deploy/deploy.sh` +
  `deploy/check-env.sh`, monolith + microservices): deploy refuses any env
  carrying dev markers (`STAPEL_LOCAL_ENV`, `django-insecure-*`/
  `dev-insecure-*`/`change_me*` secrets, `DEBUG=true`, default passwords,
  `*_PROVIDER=mock`, non-prod `DJANGO_ENV`) with a clear "сгенерируйте боевой
  env" error. The same values are refused at boot by core's prodguard —
  script fails BEFORE containers restart, guard covers bypasses.
- **Compose naming scale**: local stack = `docker-compose.local.yml` (was
  .dev); dev/stage/prod compose names reserved for stands (prod stays
  `docker-compose.yml`). nginx-local dir + FRONTEND_LOCAL_UPSTREAM renamed to
  match.
- **`docker-compose.local.yml` is SELF-CONTAINED** (no `include:` of base) —
  root fix for the v0.11.0/0.11.1 CI failures: several compose versions
  reject overriding an included service ("services.nginx conflicts with
  imported resource"). Local volumes are `-local`-suffixed; local nginx
  mounts its envsubst template (`default.conf.template` — must have exactly
  that name to overwrite the image's default site) at /etc/nginx/templates
  only, defaults to port 8080.
- **nginx canon (owner, live-run root-causes)**: `proxy_set_header Host
  $http_host` (not `$host` — strips the port), `absolute_redirect off;` in
  every generated server block (nginx's own /admin → /admin/ redirect bakes
  in the internal port 80 and loses the external mapping; port_in_redirect
  does not fix it), and deferred upstream resolution (`set $stapel_backend
  …; proxy_pass $stapel_backend;` — a literal host refuses to START while
  the backend container is down).

### Added — §55 presenter discipline in the generators

- `new-library`/`new-module` scaffold `presenters.py` (default presenter +
  `declare_swap()` + `get_<x>_presenter()`; DTO instantiated ONLY there);
  view templates go through `get_presenter` — a generated project passes
  stapel-verify (SWAP001/SWAP002 included) from scratch, proven by test.
- `create_project`/`assemble_scaffold` generate the project-root
  `PRESENTERS.MD` through stapel-core's exported `write_presenters_md()`
  hook (best-effort with a manual-command note when core isn't importable);
  new `presenter-catalog-check` pre-commit hook (`manage.py
  presenter_catalog --check`) keeps it fresh.
- AGENTS.md §2: imperative CORRECT/WRONG snippet pair (get_presenter vs
  direct DTO in a view).

### Added — generative prefixes + the E2E "оно едет" CI gate

- nginx locations (local + prod) and the Vite proxy table are GENERATED from
  the selected libs (STAPEL_LIBS url_prefixes + slug + admin + static/media)
  — one list, three surfaces; the "forgot /calendar in the proxy" bug class
  is unrepresentable.
- New CI job `e2e-generated-project` (ci.yml + publish.yml, release-gating):
  stapel-assemble monolith (auth+notifications) with green gates →
  stapel-verify=0 → live circle via `scripts/e2e_live_circle.py` (migrate →
  register → OTP code read from the LOG (mock canon) → verify → REGISTERED →
  authenticated /me 200) → `npm install` + vite build of the generated
  frontend → compose config validity → live nginx circuit (`/e2e` without a
  slash → 301 with a RELATIVE Location — the redirect-port regression,
  pinned forever).
- Fix found BY the e2e circle: the scaffold never generated
  `config/celery.py`, so every `@shared_task` in an installed lib bound to
  Celery's default unconfigured app (amqp://localhost) — stapel-auth's
  login-notification `.delay()` 500'd the login. Now: standard celery app
  module + `config/__init__.py` binding (all presets) +
  `CELERY_TASK_ALWAYS_EAGER` in dev/minimal settings (no broker needed
  locally).
- Fix (studio-integration finding, root): `assemble_scaffold`'s check gate
  hardcoded manage.py at the project root — every `--type monolith` assembly
  was `result.ok=False` by construction. The gate now resolves cwd by
  project type (svc-<slug>/, config.settings.base, project .env loaded);
  studio's local workaround can be removed.
- CFG004 (warning): CONFIG.MD row with an empty Purpose column;
  `stapel-config-manifest` CLI (--check/regenerate) + `config-manifest-check`
  pre-commit hook (both landed with the 0.11.x wave, documented here).

## [0.11.1] — 2026-07-17

### Fixed
- Retried the 0.11.0 PyPI publish: the tag build failed on a resolver
  conflict (installs `stapel-gdpr`/`stapel-auth` from git main alongside
  `stapel-core` from git main; `stapel-gdpr`'s pyproject still pinned
  `stapel-core<0.11` at the time). Cleared now that the 0.11 fleet re-pin
  has landed on `stapel-gdpr` main (0.3.8) and `stapel-auth` main. No
  functional change.

## [0.11.0] — 2026-07-17

### Added — §57 dev/prod compose + nginx canon, entrypoint canon, AGENTS.md, pre-commit README canon, dev-env canon, CONFIG.MD regeneration hook

Live-run postmortem, owner directive package. New generator surfaces for
`stapel-create-project --type monolith` (the "recommended" preset — scope
for this pass; microservices/minimal frontend wiring is a tracked follow-up).

- **Dev/prod compose + nginx (§57 item 1).** `frontend/` — a real Vite +
  React + TypeScript scaffold (`stapel_tools/_frontend_templates.py`) — is
  now generated alongside the backend. `docker-compose.dev.yml` starts the
  Vite dev server (`frontend`, hot reload, logs visible) + the Django
  backend (now actually booting `config.settings.dev`, not the baked-image
  prod default — see the entrypoint-canon fix below) + a dev-nginx that
  proxies the reserved backend namespace (`/<slug>/`, `/staticfiles/`,
  `/media/`) to Django and everything else to Vite. `docker-compose.yml`
  (prod) gains a one-shot `frontend-build` service that populates a
  `frontend-dist` volume the main nginx serves as static files (SPA
  fallback). Proxy targets are env vars with compose-network defaults
  (`BACKEND_UPSTREAM`, `FRONTEND_DEV_UPSTREAM`), overridable via `.env`/
  `.env.dev` for a native run — nginx's own envsubst-on-templates feature
  renders `service-configs/nginx-dev/nginx-dev.conf.template`.
- **Static/media collision check (§57 item 2, answered).** No collision:
  monolith already namespaces `STATIC_URL`/`MEDIA_URL` per service slug
  (`/staticfiles/<slug>/`, `/media/<slug>/`), and every backend route lives
  under its own `/<slug>/` prefix — a frontend router must simply not claim
  those reserved prefixes, which nginx enforces by prefix-match specificity
  (documented in `NGINX_CONF`'s comments and the generated `AGENTS.md` §3).
- **Entrypoint canon (§57 item 3).** `bootstrap.sh` now runs
  `createsuperuser --noinput` (Django's own env-driven flow —
  `DJANGO_SUPERUSER_USERNAME/EMAIL/PASSWORD`) between migrate and
  collectstatic — no project-specific Python, no model imports (closes the
  live-run defect: a hand-rolled entrypoint importing a since-deleted model).
- **`AGENTS.md` (§57 item 4).** `create_project` emits a base OSS
  coding-rules file at every project root (`_agents_template.py`):
  StapelResponse/ERR_*/@flow_step (R001-R007), get_model/get_presenter
  indirection (SWAP001/002), config-in-one-place + purpose (CFG001-004),
  URLField max_length (URL001), and — for a monolith's `frontend/` — the
  `@stapel/eslint-plugin` rule set (no raw colours/fetch/storage, typed
  events, i18n-key existence).
- **Pre-commit README canon (§57 item 5).** Every project type (plus
  `new-library`) gets a `.pre-commit-config.yaml` (`_precommit_templates.py`)
  running `stapel-verify` (+ `eslint` for a monolith's frontend) and a root
  README "Checks" section documenting `pip install pre-commit && pre-commit
  install`.
- **Dev-env canon (§57 item 7 — owner follow-up).** `.env.dev` is generated
  with real secrets (not placeholders): DB/comm-bus (inline by default, never
  assumes Kafka), `DJANGO_SUPERUSER_*` for the entrypoint canon, Vite/backend
  proxy targets. On a local stand, **mock providers are on by default**:
  stapel-notifications already defaults `EMAIL_PROVIDER`/`SMS_PROVIDER` to
  `"mock"`; when stapel-auth is selected, `config/settings/dev.py` now also
  sets `STAPEL_AUTH["USE_MOCK_SMS_OTP"/"USE_MOCK_EMAIL_OTP"] = True` (booleans
  in stapel-auth's `no_env` list — only settable this way), so OTP codes are
  logged, never sent — registration/login is completable by reading the
  service log. A new `--env-preset` (`standalone` default, `studio`) picks
  the channel-origin preset; `studio` adds DOCUMENTED STUB keys (generic
  email sender, "Login via Stapel Studio" OAuth) with `TODO(§57 studio
  preset)` markers — no sender/studio-OAuth infrastructure exists yet, this
  is only the shape of the future preset. Threaded through
  `create_project`/`assemble_scaffold`.
- **CONFIG.MD regeneration hook (§57 item 8 — owner follow-up).**
  `stapel-config-manifest` (new CLI, `config_manifest.py`) regenerates a
  project's root `CONFIG.MD` from its libs' own registries — `--check` fails
  (drift) without writing, no flag regenerates + exits 0 for `git add`.
  Wired into every generated `.pre-commit-config.yaml` as
  `config-manifest-check`. New **CFG004** (warning, `config_lint.py`): a
  `CONFIG.MD` row with an empty Purpose column — closes the "documented in
  name only" gap CFG001-003 didn't cover; promotes to error once the
  per-lib CONFIG.MD sweep completes (DOC001's posture).
- Bug fix found auditing the above: `stapel-new-service`'s compose-file
  containment check false-positived against the monolith/microservices
  templates' own commented example (`"  # svc-app:"`), silently leaving a
  project's first/default backend service never actually wired into
  `docker-compose.yml`/`docker-compose.dev.yml`. Fixed to match a real
  service key line, not a substring.
- Bug fix: `assemble_scaffold`'s static gates (`manage.py check`/boot-smoke)
  now load the generated project's own `.env` into the subprocess
  environment — needed since stapel_core's newer `config.E001` system check
  resolves `required` CONFIG.MD keys (e.g. `SECRET_KEY`) against the actual
  process environment, independent of any settings.py fallback.

## [0.10.4] — 2026-07-16

### Added — v1 canon in the scaffolds (§60, api-versioning.md §2)

- `new-library` (module kind) now scaffolds `urls_v1.py` from day one: the
  root `urls.py` is a thin `api/v1/` mount, the actual URL set lives in
  `urls_v1.py`, the ping example serves at `/<slug>/api/v1/ping`. No bare
  `/<mod>/api/...` variant exists — canon, not a choice.
- `new_module` (service-embedded app) scaffolds the same split:
  `urls.py` mounts `api/v1/` → `urls_v1.py`.
- `new-react-lib` default `path_prefix` → `/<module>/api/v1/`
  (`MANIFEST_TAGPREFIX` follows).
- (also shipping in this release: the §55 SWAP001/SWAP002 + DOC001 lints and
  the STAPEL_LIBS composite registry entries listed under their own headings
  below — committed on main since 0.10.3.)

### Added — SWAP001/SWAP002 + DOC001: the §55 anti-lock-in lints

- New `stapel-swap-lint` (`stapel_tools/swap_lint.py`), two error-level rules
  (`docs/pending/extensibility-presenters.md` §1/§6 — the django-oscar #3232
  bug class):
  - **SWAP001** — direct import (or import-and-instantiate) of a class that
    is registered as the `default=` of a `get_model()`/`get_presenter()`
    call anywhere in the scanned tree (`stapel_core.django.swappable`,
    STAPEL_SWAP registry). Registry is built statically in one AST pass
    (every accessor call's dotted `default` string literal), violations
    found in a second pass over `from X import Y` bindings — no Django
    execution. A stray direct import silently defeats a host's config-swap
    for that call site; this makes the discipline machine-checked.
  - **SWAP002** — a `views.py` instantiating a `@dataclass` DTO imported
    from a `dto.py` module directly, bypassing the presenter
    (`get_presenter(...)` → `.present(...)`). Only cross-module `dto.py`
    imports are in scope (a local view-only dataclass is not the presenter
    contract); `tests/` and `test_*.py` are excluded for both rules
    (fixtures/factories legitimately build concrete classes).
  - False-positive posture: unresolvable imports (`import pkg.mod` +
    attribute access) resolve toward NOT flagging — opposite of URL001's
    default, because a false positive here blocks a legitimate
    definition/consumer file, not a width choice. `# noqa: SWAP001`/
    `# noqa: SWAP002` escapes supported.
- New `stapel-doc-lint` (`stapel_tools/doc_lint.py`):
  - **DOC001** (warning, the spec's "DOC-FIELD") — a Django model field with
    neither `help_text=` nor a `#` comment on the line above. Warning, not
    error: the legacy surface is large (74 findings on stapel-core alone at
    introduction), same W-before-E rollout as R100. Undocumented fields are
    a silent gap in the presenter auto-catalog (§4) and generated OpenAPI
    schema (§2). `@dataclass` DTO docstrings stay R004's job (`lint.py`) —
    DOC001 never scans `dto.py`. `--strict` flips warnings to exit 1.
- Both wired into `stapel-verify` as sections 6 and 7 (`run_swap_lint`,
  `run_doc_lint`); console scripts `stapel-swap-lint` / `stapel-doc-lint`
  registered.
- Tests: `tests/test_swap_lint.py` (registry build, direct import, direct
  instantiation, accessor-path clean, tests-dir exclusion, noqa, SWAP002
  positive/negative incl. local-dataclass and non-views exclusions),
  `tests/test_doc_lint.py` (help_text pass, preceding-comment pass, noqa
  forms, FK/relation fields, manager/constant non-fields, dto.py exclusion,
  migrations skip), `tests/test_verify.py` extended to 7 linters.

## [0.10.3] - 2026-07-16

### Added — `stapel-verify`: one gate running the whole lint arsenal

- New `stapel-verify <project_root> [--workspace ROOT ...] [--base-sha SHA]
  [--json]` CLI (`stapel_tools/verify.py`). Pure composition — reuses each
  existing linter's own public entrypoint (`lint.scan_paths`,
  `adoption_lint.lint_project`, `url_lint.lint_paths`,
  `config_lint.lint_project`, `migration_lint.lint_paths`) and adds no new
  checking logic of its own.
- Motivation: a project's CI can be green on a generic linter while R006
  (`StapelResponse({...})` raw dict, skipping the serializer) and ADO002
  (a hand-rolled route shadowing an operation the installed module already
  ships) sit unexercised — not because the rules don't exist, but because
  nothing wires all the linters into the pipeline that actually runs.
  `stapel-verify` is the mechanical answer: one command, the entire arsenal,
  exit 1 if any of them found an error.
- Output: a summary table (linter → errors/warnings), full findings from
  every linter, and a machine `--json` form (per-linter errors/warnings/
  findings) for agents/CI. `--workspace`/`--base-sha` are forwarded to the
  sub-linters that accept them (adoption-lint, migration-lint).
- Console script registered in `[project.scripts]`.
- Tests (`tests/test_verify.py`): a fixture project with a deliberate
  violation for every composed linter (R006, ADO001/ADO002/ADO004, URL001,
  CFG001, MIG001) asserting each linter contributes to the aggregate report,
  a clean-project all-zero case, CLI exit codes (0/1/2), `--json` shape, and
  `--workspace` forwarding.
- **Fixed a latent bug found by this integration**: `adoption_lint.py`'s
  ADO002 findings stored a `Path` object (from the `urlconf_by_route` map)
  as `.path` while every other rule stores a `str` — `findings.sort()`
  crashed with `TypeError: '<' not supported between instances of
  'PosixPath' and 'str'` whenever ADO001 and ADO002 both fired on the same
  project, a combination its own test suite never exercised together.
  One-line fix: `str(uf)` at the point of insertion.

## [0.10.2] - 2026-07-16

### Fixed — CI: `TestAuthSubfeatureAxes` depended on a workspace sibling not present in an isolated checkout

- `test_unknown_auth_axis_is_a_hard_error_not_silently_passed_through` (and
  its siblings in `TestAuthSubfeatureAxes`, `tests/test_assemble_scaffold.py`)
  validated `STAPEL_AUTH` config keys against the real
  `stapel-auth/docs/capabilities.json`, resolved via
  `_module_config._default_workspace_root()` as a sibling directory of this
  repo's own checkout. That sibling exists in the shared dev workspace but
  not in the publish-workflow's isolated single-repo checkout (`stapel-auth`
  is pip-installed there for importability, which does not recreate the
  sibling *directory* layout the validator looks for) — so
  `known_config_keys` silently fell back to its warn-and-pass-through path
  and the hard-error assertion never raised, failing the gate that blocked
  `v0.10.1`/`v0.10.2` publishing.
- Fixed the test design, not the check it exercises: `TestAuthSubfeatureAxes`
  now carries an autouse fixture that builds a tmp fixture mini-registry
  (`stapel-auth/docs/capabilities.json` with exactly the axes the class
  references) and monkeypatches `_default_workspace_root` to it, so
  validation is genuinely exercised — unknown axis still a hard error —
  without depending on any sibling checkout. Same pattern already used
  correctly by `test_create_project.py`'s `TestModuleConfigValidation`.
- Audited `tests/` for the same disease (absolute/`../` paths, sibling-repo
  reads outside `tests/fixtures/`); no other instance found — every other
  `stapel-*` string reference in the suite is either a `tests/fixtures/`
  file, a hardcoded registry-pin/rendered-content assertion, or already
  workspace-fixture/`pytest.skip`-guarded.
- Verified packaging: `url_lint`/`config_lint`/`config_manifest`/
  `assemble_scaffold` (and every other `stapel_tools/*.py` module) land in
  the built wheel — `stapel_tools` is a flat package with no subpackages, so
  `[tool.setuptools.packages.find]`'s package-level discovery isn't exposed
  to the explicit-subpackage-list-lags-behind class of bug that hit
  `stapel-core`'s `projections`.

## [0.10.1] - 2026-07-14

### Fixed — CI: `v0.10.0` tagged but never published (pre-existing gap)

- `v0.10.0`'s publish run failed: `test_minimal_with_auth_still_resolves_to_stapel_user`
  and two `assemble_scaffold` auth-axis tests assemble a project with the auth
  module and import `stapel_auth` in a subprocess — only importable on this
  dev workspace (every stapel-* module editable-installed as siblings), never
  in CI's isolated checkout, which installed `stapel-core` but not
  `stapel-auth`/`stapel-gdpr`. Confirmed pre-existing (same failure on
  `ci.yml` since before 2026-07-09). Added both to the `Tests` step's install
  line, same pattern already used for `stapel-core`.

## [0.10.0] - 2026-07-14

### Added — `stapel-url-lint`: bare Django `URLField()` gate (library-standard.md §3.8)

- New `stapel-url-lint [paths...]` CLI (`stapel_tools/url_lint.py`), in the
  `stapel-migration-lint` / `stapel-config-lint` idiom (rule codes, `--json`,
  `--strict`, exit 1 on any error).
- **URL001 (error)** — `models.URLField(...)` (Django ORM field, including a
  bare `URLField(...)` bound to `django.db.models` via `from
  django.db.models import URLField`) with no explicit `max_length` keyword.
  Django's implicit default is `varchar(200)`, which real external URLs
  (OAuth avatar, IdP SSO/OIDC discovery, webhooks) routinely exceed —
  degrading from a validation-time problem to a `StringDataRightTruncation`
  500 on INSERT (incident: OAuth signup crash on a Google avatar URL > 200
  chars; fixed in `stapel-core` 0.10.1 + `stapel-auth` 0.5.5). Suppress a
  deliberate exception with `# noqa: URL001`.
- `rest_framework.serializers.URLField` (and other DRF field classes) are
  excluded by design — a `CharField` with no implicit `max_length` and no
  backing DB column, so the truncation bug this rule guards against cannot
  occur there. Detection is import-alias based; a `URLField(` bound to an
  unrecognized qualifier defaults to flagged rather than silently passing.
- Migrations directories are skipped (the model source is the single place
  to fix; flagging the generated migration too would duplicate the finding).

### Added — `stapel-adoption-lint`: honesty gate for stapel-module adoption (BACKLOG §26/§30/§32, §35)

- New `stapel-adoption-lint <project_dir>` CLI (`stapel_tools/adoption_lint.py`),
  in the `stapel-migration-lint` idiom (rule codes, `--json`, `--strict`, exit 1
  on any error). It fails the ways a module gets "adopted" on paper but not in
  fact.
- **ADO001 (error)** — a stapel module is installed (in `requirements*.txt` or
  `INSTALLED_APPS`) and ships a urlconf, but its urls are not mounted in the
  project's ROOT_URLCONF (no `include("stapel_<mod>.urls")`); its endpoints
  don't exist. Deliberate headless use is declared with a file-level
  `# stapel: headless <mod>` marker (short or full package name) in the urlconf
  or a settings file. Library-only modules (no `urls`) are never flagged.
- **ADO002 (error)** — a project-owned urlpattern duplicates an installed
  module's operation: its route, normalized (so `<int:pk>` ≡ `{id}`), equals a
  path the module publishes in `docs/schema.json` (OpenAPI). The finding names
  the shadowed operation(s). Schemas are read next to the installed package
  (`importlib` spec — editable/dev installs and the neighbour-repo workspace
  layout) or a sibling `stapel-<mod>/docs/schema.json`; when none is discoverable
  the check is skipped for that module with a note (never a false error).
- **ADO003 (warning)** — a `STAPEL-MIGRATION.md` records *done* work but the
  current git branch is neither `main`/`master` nor merged into it (a finished
  migration lingering off `main`). Git-only, no network.
- **ADO004 (warning)** — a `requirements` pin is never imported anywhere in the
  project (dead pin; canonical case `PyJWT`, correctly resolved to its `jwt`
  import via `packages_distributions()` + a small alias table). stapel modules
  (referenced by dotted string), a small entry-point-only runtime/tooling
  allowlist (servers, DB drivers, test/lint tools), and packages configured by
  string in settings (INSTALLED_APPS/backends) are exempt.
- Deliberate parsing limits are documented in the module docstring: mounts are
  recognised only from literal `include("<pkg>.urls")` strings and inline-list
  includes (opaque/dynamic includes need the headless marker); custom routes are
  gathered from the ROOT_URLCONF file(s), not from app-level urlconfs reached via
  a string include; `re_path` regexes are normalised best-effort; ADO004 judges
  only dists whose import names resolve, and sees only the project's own tree (a
  dep used solely transitively by a module reads as a dead pin — don't pin your
  dependencies' dependencies). Covered by `tests/test_adoption_lint.py` (mounted
  / unmounted / headless-marker / inline-include; duplicate-route + param
  normalization + no-schema skip; dead pin + imported/stapel/settings-string/
  runtime-only/unresolvable exemptions; the git branch gate; CLI/JSON/exit codes).

### Added — `stapel-catalog`: module-catalog aggregator (BACKLOG §33 p.1)

- New `stapel-catalog` CLI (`stapel_tools/catalog.py`) that aggregates every
  module's `docs/capabilities.json` (the fourth contract artifact) into two
  catalog artifacts: `catalog.json` — the full machine aggregate (every source
  document verbatim + roll-up totals + curated recipes) — and `catalog.md` — a
  compact, prompt-ready projection (header roll-up, then per module: name,
  version, `provides` one-liner, an axis table `key | default | ops gated`,
  extension-point names, requires).
- Inputs are explicit module repo paths (or direct `capabilities.json` paths)
  and/or `--workspace <dir>`, which scans `stapel-*/docs/capabilities.json`.
  A source with no artifact, malformed JSON, or no `module` field is skipped
  with a warning — never a crash; a partial catalog still emits.
- Curated **recipes** (composite projections — a marketplace = N modules) are
  read from a separate `--recipes <file>` and rendered as their own catalog.md
  section. The minimal recipe schema (a restricted, dependency-free YAML
  subset — `recipes:` list of `{name, summary, modules, notes}`) is documented
  in the module docstring; a malformed recipes file is a loud error (curated
  input, not a discovered artifact).
- Both artifacts are deterministic (modules sorted by name, axes by key, no
  timestamps) so `catalog.md` is stable enough to commit into other repos'
  system prompts. Covered by `tests/test_catalog.py` (fixture capabilities of
  every shape — full / minimal / broken JSON / absent; byte-for-byte
  determinism across two runs).

## [0.10.0] — 2026-07-10

### Changed — generated-project layout aligned with the community canon (BACKLOG §29)

**Breaking for generated projects** (the scaffolders' output changes; the CLI
surface is unchanged). Regenerate, or rename by hand in existing projects.

- **Settings package `core/` → `config/`** across every preset (minimal,
  monolith, microservices). `ROOT_URLCONF`, `WSGI_APPLICATION`,
  `DJANGO_SETTINGS_MODULE`, the WSGI/ASGI modules, `Dockerfile`/compose
  `gunicorn`/`celery` targets, `manage.py`, `pytest.ini`/`pyproject`, and the
  isort `known-first-party` list all now point at `config`. Matches
  cookiecutter-django / HackSoft / Two Scoops, and drops the name collision
  with the `stapel-core` package. The monolith/microservices settings split
  keeps its existing file set (`base`/`dev`/`local`/`prod`) — only the package
  name moved.
- **User modules live under `apps/` uniformly, as a regular package.** Every
  scaffolded app — the starter module in a service AND anything added by
  `stapel-new-module` — is now `apps/<module>` with `apps/__init__.py` present,
  `INSTALLED_APPS = ["apps.<module>"]`, and `AppConfig.name = "apps.<module>"`
  (full dotted path, Django ticket #24801). Fixes the layout bug where a
  monolith's first module was created top-level while `stapel-new-module`
  placed later ones in `apps/` (incompatible paths in one fresh service), and
  where the minimal preset's `apps/` had no `__init__.py` (namespace-package
  edge case). `stapel-new-module` now also writes `apps/__init__.py`
  defensively. Follows the wemake-django-template pattern.
- The minimal preset keeps its single `config/settings.py` (deliberate — the
  falco / Adam Johnson camp for a small, no-Docker project); only larger
  presets get the settings split.

## [0.9.3] — 2026-07-10

### Fixed
- CI/publish gate: two more real test deps (psycopg for generated-project boot
  tests, pytest-django for the generated harness run) — verified against a
  clean venv this time, full suite green. 0.9.2 never reached PyPI.

## [0.9.2] — 2026-07-10

### Fixed
- CI/publish install stapel-core from git main: the generated templates depend
  on prodguard/SecretProvider not yet in a PyPI core release (templates
  themselves install core from git). 0.9.1 never reached PyPI (gate failure).

## [0.9.1] — 2026-07-10

### Fixed
- CI/publish workflows install the real test deps (django, DRF, stapel-core) —
  the 0.9.0 publish gate failed at test collection on a bare `pip install pytest`.

## [0.9.0] — 2026-07-09

### Added — release-management R-1: migration-lint + release.json manifest (release-management.md §1/§3/§8)
The OSS mechanism layer of release management (platform models/UI are R-2,
private):
- **`stapel-migration-lint`** (`stapel_tools/migration_lint.py`) — AST-based
  expand/contract gate over Django migration files (no Django boot needed, so
  it runs on customer checkouts at cut time AND on stapel-* module repos in
  CI). Rules: MIG001 destructive op (RemoveField/DeleteModel/Rename*/narrowing
  AlterField) requires `# stapel: contract-phase`; MIG002 `--base-sha`
  verifies the previous release no longer references the destroyed target
  (grep-level via `git show`, new-since-base migrations only); MIG003
  RunPython/RunSQL without reverse requires `# stapel: irreversible` (lowers
  the app's reversible_floor); MIG004 NOT NULL AddField without
  default/db_default on an existing model (breaks N-1); MIG101/MIG102
  warnings. `--json`, `--strict`, exit 1 on errors.
- **`stapel-release-manifest`** (`stapel_tools/release.py`) — builds the open
  `release.json` (schema_version 1): release r\<N\>, git_sha (verified against
  HEAD), images, per-app migration watermarks (max migration FILE at the sha —
  describes the artifact, not a DB), reversible_floor (shared analyzer, latest
  irreversible migration or "zero"), contracts (stapel-* pins: vendored
  checkout pyproject > ==pin > git tag > spec verbatim), config_digest
  (sha256 over `STAPEL_<MOD>` settings blocks), gates (migration_lint
  computed, prodguard/handover_scan recorded via `--gate`), created_at
  (SOURCE_DATE_EPOCH-aware). Byte-deterministic output (sorted keys) — the
  codegen drift-gate discipline.
- **Minimal scaffold Makefile** grows `migration-lint` and `release-manifest`
  targets (the seam the R-2 bake step calls); generated `.gitignore` excludes
  `release.json`. Container bake itself is R-2, deliberately not built.
- Tests: 65 new (every rule incl. a throwaway-git-repo base-sha fixture, floor
  computation, manifest determinism, scaffolded-minimal end-to-end).

### Added — contract artifact freshness gate in release-manifest (process-gap §26)
Caught in production: the stapel-calendar 0.2.3 and stapel-recordings 0.1.3
release bumps raised `version` in `pyproject.toml` but did not regenerate
`docs/capabilities.json` — the tag went out with a stale version baked into
the artifact and the contract tests red. `stapel_tools.release` now catches
this BEFORE the tag:
- **`check_contract_freshness()`** — compares each `docs/*.json` contract
  artifact's own embedded TOP-LEVEL `version` against the repo's
  `pyproject.toml`. REL001 (error): an artifact's version is behind
  pyproject — `build_manifest`/the CLI aborts, no manifest is emitted.
  REL002 (warning): `docs/capabilities.json` is missing while the repo has a
  `make contract` Makefile target — printed, non-fatal. Only
  `capabilities.json` is ever actually flagged by REL001: `schema.json`'s
  OpenAPI version lives nested under `info` (a drf-spectacular placeholder,
  never wired to the module version) and `flows.json`/`errors.json` are bare
  lists with no envelope — looking only at the top level correctly skips
  both without special-casing filenames.
- Unlike `gates.migration_lint` (recorded, not fatal — the pipeline is the
  actual gate), this check is fatal to the manifest build itself.
- Tests: 9 new (clean match, stale capabilities.json, schema.json's nested
  placeholder never checked, missing artifact with/without a contract
  target, no pyproject.toml, `build_manifest` abort/pass-through).

### Added — codegen emits the Gherkin feature bundles (flow-system.md §3)
`stapel_tools.codegen.generate()` now also runs stapel-core's
`generate_flow_features` into `<out>/features/`: one bundle per project
language (localized `.feature` files + the playwright-bdd step library over
the codegen typed client), byte-stable like the three JSON artifacts — the
same drift-gate discipline. New `emit_features()`; the CLI summary reports
the feature-file count. Tests: bundle layout per language, byte-stability,
`generate()` summary.

## [0.8.3] — 2026-07-06

### Changed — generators write the service-navigation registry as env-JSON (admin-suite AS-4)
The service list feeding the admin/Swagger "Services" menu moved out of
framework code (`stapel_core.core.config.STAPEL_SERVICES`, now removed) into a
deploy-config env-JSON. The generators own it:
- **`stapel-create-project`** seeds `STAPEL_SERVICES` in the project `.env` /
  `.env.example`: a monolith gets its single service
  (`[{"name": "<Title>", "prefix": "<slug>"}]`, "All Services" collapses); a
  microservices project gets an empty `STAPEL_SERVICES=[]` for `new-service`
  to fill.
- **`stapel-new-service`** now appends `{"name", "prefix"}` to that env-JSON
  (idempotent by prefix) — the same discipline as `STAPEL_BUS_ROUTES` —
  instead of patching a project-owned `config.py`'s `STAPEL_SERVICES` list
  (the old, largely-dormant behavior, removed).
- Tests: `TestStapelServicesEnv` (monolith seed, microservices empty-then-
  append, idempotent re-registration).

## [0.8.2] — 2026-07-06

### Fixed — three scaffold defects (generated output was dishonest / uncollectable)
- **`stapel-new-service` / `stapel-new-module` app-label collision.** A service
  or module named after a hosted Stapel app (`auth`, `profiles`, `notifications`,
  …) took the bare app label and clashed with `django.contrib.auth`
  (label `auth`) or the hosted `stapel_<x>` module (which sets `label="<x>"`),
  so `django.setup()` raised `ImproperlyConfigured: Application labels aren't
  unique` and **no test could even collect**. The scaffolded `AppConfig` now
  carries an explicit, collision-proof `label = "<module>_local"` (keeps the
  Python `name`; the `_local` suffix marks it the service's OWN app vs. the
  hosted module, and mirrors `core.settings.local`). Safe for existing users:
  the templates never shipped an explicit label and a fresh scaffold has no
  models/migrations, so the label has no `db_table` history to migrate.
- **`stapel-new-react-lib` dishonest `data-analytics="flow"` marker.** The demo
  `DemoButton` hardcoded `data-analytics="flow"` even for a pair with zero flow
  machines — a lie (the button steps no auto-instrumented flow). The scaffold now
  reads the unified `flows.json` (the same source `gen:flows` reads) and picks
  the marker HONESTLY from the module's flow count: `data-analytics="flow"` when
  it owns flows, else `data-analytics="none" data-analytics-reason="no-flow-machines"`.
- **`stapel-new-react-lib` `@stapel/core` peer floor too low.** The floor was the
  monorepo core's current minor, which could sit below `0.3.0` — the minor that
  first re-exported the `createFlowMachine`/`useFlow` primitive every pair
  re-exports. The floor is now `max(0.3.0, current-minor)`, so a pair can never
  advertise a core range (`>=0.2.0`) that lacks the symbol it imports.

## [0.8.1] — 2026-07-06

### Fixed
- `stapel-new-service` / `stapel-create-project` (monolith & microservices)
  generated `LOGIN_REDIRECT_URL = "/{{SLUG}}/admin/"` — a root-relative path
  that 404s once the service is mounted under a prefix. Now emits the URL
  *name* `"admin:index"` (house convention, stapel-core MODULE.md → "URL
  mounting"), same as the example-monolith etalon (`ca64fa7`).
- The scaffolded `AUTH_SERVICE_PREFIX` setting didn't match the name
  `stapel_core.django.mounts` / `AdminLoginRedirectMiddleware` actually read
  (`STAPEL_AUTH_SERVICE_PREFIX`) — every generated service silently had two
  disconnected "is there a dedicated auth service" toggles. Renamed to the
  canonical `STAPEL_AUTH_SERVICE_PREFIX` in both `core/urls.py` and
  `core/settings/base.py` templates. Added `TestMountConventions` regression
  coverage in `tests/test_create_project.py`.


## [0.8.0] — 2026-07-06

### Changed — `stapel-new-react-lib` re-etalon (auth-react after `ebc8f6c`/`4524a53`/`2b1449f`/`8f6b999`)
The React-pair scaffold predated the G1–G8 guardrails contract; this brings it
back to the confirmed etalon. Eight deltas closed:

1. **Typed-event registry** — the pair is wired into `gen:events` /
   `gen:events:check` (root), and `src/analytics/generated/events.json` is a
   generated, drift-gated surface (documented in README/MODULE.md).
2. **Demo layer** — `demo/_harness.tsx` (mock-`fetch`, token chrome via
   `cssVar()`, `demo.*` i18n keys, `data-analytics="flow"`, `run` prop) plus a
   starter `<Camel>.demo.tsx` that covers the starter headless export
   (`<Camel>Provider`), so the `gen:demos` completeness gate passes on a fresh
   scaffold; `tsconfig.demo.json` compiles demos as first-class code.
3. **`@stapel/showcase`** (and `@stapel/tokens`) added as **devDependencies**
   only — never runtime/peer.
4. **`manifest.backend.contract`** — `gen:manifest` wired with
   `MANIFEST_BACKEND_PYPROJECT` so the manifest states the backend semver range
   it was generated against (a backend minor bump reddens the gate).
5. **Etalon test family** — `demos.test.tsx` (glob smoke-render),
   `prodBundlePurity.test.ts` (real `npm pack --dry-run` ground truth),
   `errorsBundle.test.ts` (en-fallback coverage), `flowsContract.test.ts`
   (registry integrity) — replacing the single `pair.test.ts` (a slim residual
   retains query-key + drift-gated manifest self-description).
6. **Peer policy** — `@stapel/core` peer is a pinned floor
   `>=<current-core-minor>.0 <1.0.0` (read from the monorepo core package.json at
   scaffold time), not `workspace:^` — stops changesets force-majoring the pair
   on an out-of-range core minor. The local link stays `workspace:^` (devDep).
7. **Root `gen`/`gen:check` enumeration** — matching the etalon (pairs own NO
   `gen:*` scripts; the drivers live at the root and are listed per package), the
   scaffold now **idempotently patches** the monorepo root package.json,
   appending one env-parametrized invocation per driver
   (flows/errors/events/demos/manifest) to each `gen:*` and `gen:*:check`. Falls
   back to printing the exact edits when the root shape is unexpected.
8. **CSS guardrail** — README documents `lint:css`/stylelint alongside the
   ESLint plugin.

Fork-free preserved: the scaffold WIRES the etalon's env-parametrized
`scripts/gen-*.mjs` drivers (via `FLOW_MODULE`/`ERRORS_*`/`EVENTS_PKG_DIR`/
`DEMOS_PKG_DIR`/`MANIFEST_*`), never copies driver logic. Also fixed a latent
pre-contract bug: the old per-pair `gen:errors` used a nonexistent env knob
(`AUTH_ERRORS_SOURCES`) pointed at `errors.py`; the driver reads
`AUTH_ERRORS_JSON` (a backend `docs/errors.json`).

Smoke-validated end-to-end on a throwaway `notifications-react` in stapel-react
(install + all 5 gens + build + lint + lint:css + test 14/14 + size 720 B; the
completeness gate fails closed when the starter demo is removed).

## [0.7.0] — 2026-07-06

### Added — i18n doc-link lint rule + seed export (i18n-shipping wave 0)
- **`stapel-lint` R100** (WARNING) — when a repo carries i18n artifacts, its
  README must link the docs in *each* language (i18n-shipping.md §4): if
  `docs/flows/` exists, a link per flow-doc language (en + ru at minimum); if
  `docs/errors.json` or any `docs/errors.<lang>.md` exists, a link per error
  language. Emitted at warning level — the convention is rolling out (W→E after
  the sweep), so `stapel-lint` now exits non-zero only on *error*-level
  violations; warnings are printed but non-blocking. `Violation` gained a
  `level` field (`"error"` default). Repo-level checks (README ↔ artifacts) run
  once per directory root, alongside the existing per-file AST rules.
- **`stapel-i18n-seed`** — one-shot export of a `translate_catalogs` seed from
  the curated `stapel-translate` builtin fixtures
  (`fixtures/builtin/<lang>.json`): `--fixtures DIR --domain {errors,notifications}
  --lang X [--out FILE]` projects the flat corpus, filtered to the domain's key
  prefix, into a byte-stable seed file (sorted keys, matches
  `stapel_core.i18n.dump_catalog`). This is how the first ru of a module's
  errors is *copied* from the paid-for corpus rather than re-translated
  (i18n-shipping.md §5, requirement "clients don't spend tokens").

## [0.6.1] — 2026-07-06

### Fixed
- `stapel-codegen`'s `generate()` now also emits `errors.json` alongside
  `schema.json`/`flows.json`, wired onto stapel-core's `generate_error_keys`
  management command (the mechanism landed in stapel-core `08b6c40` but was
  never plumbed into the orchestrator). Same byte-stable re-normalisation and
  drift-gate invariant as the other two artifacts; format matches
  stapel-auth's `docs/errors.json` (`code`/`status`/`params`/`remediation`/`en`).

## [0.6.0] — 2026-07-06

### Added — `stapel-analytics-report` (frontend-guardrails §3.3, task G5)
- New CLI `stapel-analytics-report <workspace-dir>` (+ `--package DIR`,
  repeatable, for a single package/app). Generates the typed-analytics summary
  report across a pnpm workspace of `@stapel/*-react` pairs and/or a customer
  app, from STATIC generated artifacts only (§3.3): `events.json` /
  `manifest.events` (defineEvent catalog + auto-instrumented flow funnels),
  `flows.json` (canonical backend flows, prose + endpoints), `manifest.machines`,
  and a syntactic scan of TS/TSX for call sites (`tracked()`/`trackedSubmit()`/
  `track()` emit points, `data-analytics="flow"/"none"` markers with reasons,
  `eslint-disable … -- description` escape hatches).
- Two always-separate slices — **app** (customer code) and **library**
  (`@stapel/*` pairs) — reported summarily and split, classified by package name.
- Outputs: machine-readable `report.json` (for the Studio project passport,
  user decision Q13) plus presentable human-readable `report.md` and self-
  contained (CSP-safe, theme-aware) `report.html`. `--out DIR` writes all three;
  otherwise `--format {json,md,html,all}` prints to stdout.
- Per event: description, typed props (types + options + descriptions), emit
  sites (`file:line` + enclosing component), and the linked backend flow when
  declared. Flow funnels list their documented steps. The canonical flow report
  joins backend `flows.json` (prose title/description, actors, endpoints) with
  frontend coverage (covering pairs, funnel event, name-matched machine, linked
  app events) and renders a `[gated: <ENV>]` badge from the `gated_by` field
  (placeholder for task G6 — absent field means always-on). Coverage summary
  counts clickable outcomes by static marker (tracked / flow / untracked /
  disabled).
- Cross-file (and `import { X as Y }` alias) call-site → event resolution reuses
  the events.json TS-AST catalog (produced by `scripts/events-lib.mjs`) as the
  authoritative event set — not the intentionally conservative in-file lint
  resolver. Missing `events.json` degrades to source-derived bindings and the
  `manifest.events` fallback; a package with no catalog at all is flagged, never
  crashes. `--capabilities` is reserved for the §3.4 env-aware mode (ignored).
- Pure Python, zero new dependencies (no Node runtime): the heavy TS-AST work is
  already done by the workspace's drift-gated `gen:events` and consumed here.

## [0.5.0]

### Added
- `stapel-new-react-lib <module>` — scaffold a headless `@stapel/<module>-react`
  pair into a stapel-react monorepo, from the auth-react etalon (frontend-standard
  §9, frontend-core-architecture §4 checklist). Emits the full layer stack
  (`api → model → flows → headless → i18n`), namespaced query keys, the
  `create<Module>Runtime`/`<Module>Provider` wiring, the module-scoped
  `toFlowError`/i18n bundle, an errors map with `explain<Module>Error`, a vitest
  smoke suite, and package hygiene (ESM, `sideEffects:false`, `isolatedDeclarations`,
  src-in-tarball, size-limit, exports for `manifest`/`llms.txt`). The
  `createFlowMachine` primitive is IMPORTED from `@stapel/core`, never copied.
  Fork-free: the generated `package.json` wires the etalon's env-parametrized
  monorepo drivers (`scripts/gen-{flows,errors,manifest}.mjs`) via env knobs
  (`FLOW_MODULE`, `ERRORS_*`, `MANIFEST_*`) rather than duplicating codegen — a
  pair owns three per-package drift gates (`gen:{flows,errors,manifest}:check`);
  `gen:api` stays core-owned. Usage: `stapel-new-react-lib notifications
  [--backend stapel-notifications] [--path-prefix /notifications/api/]
  [--react-dir <stapel-react>]`.

## [0.5.1] — 2026-07-06

### Added — settings hardening + generated secrets (SEC-4/SEC-6)
- **prod settings tier (monolith/microservices `core/settings/prod.py`):**
  `SECURE_SSL_REDIRECT=True`, a conservative `SECURE_HSTS_SECONDS=86400`
  (no `include_subdomains`, no `preload` — both one-way doors, left for the
  deploying team to decide; ramp to `31536000` once HTTPS is verified
  stable), `SECURE_CONTENT_TYPE_NOSNIFF=True`, and `JWT_COOKIE_SECURE=True`
  alongside the existing `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE`
  (security-programme.md gaps B1/B3). Also ships a report-only
  Content-Security-Policy (Django's native CSP middleware, Django>=6; a
  `default-src 'self'`-based policy) — report-only because a strict enforced
  policy can break django-admin/Vite inline scripts without per-project
  tuning (gap B7, §8.4 open question); the CSP block is skipped gracefully
  (`try`/`except ImportError`) on Django<6.
- **`stapel_core.django.prodguard` (new in stapel-core 0.8.1-unreleased)**
  wired into prod settings: `guard_secret` rejects an empty, `change_me*`-
  or `django-insecure-`-prefixed, or under-50-character `SECRET_KEY`/
  `JWT_SECRET_KEY`; `guard_db_password` rejects the shipped
  `POSTGRES_PASSWORD` placeholder/dev-default (`change_me`/`stapel`). The
  previous inline guard only caught an empty or `django-insecure-`-prefixed
  `SECRET_KEY` — the actual `.env.example` placeholder
  (`change_me_to_a_long_random_string`) sailed straight through (gap B2/B6).
- **Minimal preset now has a prod profile** (previously none at all, gap
  B8): `core/settings.py` gains a `DJANGO_ENV` switch (default `local`,
  unaffected DX — `DEBUG`/`ALLOWED_HOSTS` behave exactly as before) and a
  `DJANGO_ENV=prod` branch applying the same `SECURE_*`/HSTS/CSP-report-only
  hardening and `guard_secret` check as the monolith/microservices tiers.
  `.env.example`/README now carry a "NOT FOR PRODUCTION by default" banner.
  The hardcoded insecure `SECRET_KEY` fallback is gone — it only applies
  outside `DJANGO_ENV=prod`, same shape as the monolith/microservices dev
  fallback.
- **`stapel-create-project` now generates `.env` (with a fresh random
  `SECRET_KEY`) for the minimal preset too** (SEC-6) — previously only
  monolith/microservices got generated secrets; minimal fell through to the
  hardcoded dev-only fallback with no `.env` at all. `.env.example` keeps
  the placeholder (safe to commit); `.env` is gitignored, as before.
- Fixed the post-generation guidance for monolith/microservices: it used to
  print `cp .env.example .env  # fill in secrets`, which — followed
  literally — would overwrite the already-generated random secrets with the
  committed placeholders right back. Now states `.env` was already created
  with generated secrets.

### Changed
- `stapel-new-library` artifact hygiene (top-tier packaging): the generated
  `tests` package is no longer listed in `[tool.setuptools] packages`, so test
  files and `conftest.py` no longer ship inside the built wheel/sdist (the
  flat-layout editable install still resolves `<pkg>.tests.urls` for the test
  `ROOT_URLCONF`, so the scaffold suite stays green). Generated `pyproject.toml`
  now carries a full `[project.urls]` block, completed trove classifiers
  (`License :: OSI Approved :: MIT License`, Python 3.13, `Typing :: Typed`,
  `Intended Audience`, `Operating System`, `Development Status`,
  `Python :: 3 :: Only`) matching the CI matrix, and a `[tool.ruff]` section
  single-sourcing the lint config the git hooks/CI pass on the CLI. Generated
  `.gitignore` now also covers `.ruff_cache/`, `.mypy_cache/`, `coverage.xml`,
  `junit.xml`, `.DS_Store` and `*.err`.
- Dropped an unused `pytest` import in `tests/test_codegen.py` (ruff F401).

### Fixed
- `stapel-create-project --modules <mod>` on **minimal** projects now wires each
  chosen module into `INSTALLED_APPS` and mounts its urls under `/<mod>/api/`,
  not just into `requirements.txt` (G10). A module installed but absent from
  `INSTALLED_APPS` was dead weight; url includes mirror how
  stapel-example-monolith mounts per-module urls. (Monolith already wired
  modules via the service scaffold — covered by new regression tests.)
- Generated **minimal** `requirements.txt` now pins framework ranges
  (`django>=6,<7`, `djangorestframework>=3.14,<4`) — the Django line every
  stapel suite is actually validated on (the source codebases and the
  workspace venv run Django 6; 5.1/5.2 has never been tested) — instead of
  the stale `django>=4.2,<5.0` floor that let a fresh project ride an
  untested Django (G11, version skew). Note: stapel-core still declares
  `Django>=5.1`, an untested claim tracked in
  docs/module-extension-gaps.md.

## 0.3.1 — 2026-07-04
### Added
- `stapel-new-library` — scaffolds a standalone `stapel-*` package repo
  implementing the library standard (workspace `docs/library-standard.md`):
  flat-layout packaging, `STAPEL_<NAME>` conf namespace, comm surface with
  JSON schemas (ping example), serializer seams, MODULE.md skeleton,
  community files, codecov ratchet/floor policy, CI/publish workflows,
  ruff git hooks. Two kinds: `module` (service-capable Django app) and
  `library` (importable L1 package). Generated repo's own tests pass
  out of the box.

## 0.3.0 — 2026-07-03

### Added
- Generator test suite; template/generator refinements.

### Fixed
- Committed bytecode removed from tracking and ignored.


## 0.2.0 — 2026-07-02

- (see git log — changelog discipline starts here; add entries with each PR)
