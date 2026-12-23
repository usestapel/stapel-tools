# stapel-tools

[![CI](https://img.shields.io/github/actions/workflow/status/usestapel/stapel-tools/ci.yml?branch=main&logo=github&label=CI)](https://github.com/usestapel/stapel-tools/actions/workflows/ci.yml?query=branch%3Amain)
[![coverage](https://img.shields.io/codecov/c/github/usestapel/stapel-tools?branch=main&logo=codecov&label=coverage)](https://app.codecov.io/gh/usestapel/stapel-tools)
[![pypi](https://img.shields.io/pypi/v/stapel-tools?logo=pypi&logoColor=white&label=pypi)](https://pypi.org/project/stapel-tools/)
[![downloads](https://static.pepy.tech/badge/stapel-tools/month)](https://pepy.tech/project/stapel-tools)
[![python](https://img.shields.io/pypi/pyversions/stapel-tools?logo=python&logoColor=white)](https://pypi.org/project/stapel-tools/)
[![license](https://img.shields.io/github/license/usestapel/stapel-tools)](https://github.com/usestapel/stapel-tools/blob/main/LICENSE)

CLI scaffold and linting tools for Stapel/Django projects.

## Install

```bash
pip install git+https://github.com/usestapel/stapel-tools.git
```

Or as a dev dependency in your project:

```bash
pip install -e path/to/stapel-tools
```

## Commands

### `stapel-create-project` — interactive project wizard

```bash
stapel-create-project                          # full wizard
stapel-create-project my-app --type monolith   # skip some wizard steps
stapel-create-project my-app \
    --type monolith \
    --title "My App" \
    --url https://myapp.com \
    --company-name "ACME" \
    --company-email hello@myapp.com \
    --modules auth billing              # fully non-interactive
```

Project types: `monolith` (recommended), `microservices`, `minimal` (no Docker, SQLite).

Composition parameters (monolith; `--auth-model`/`--posture` also minimal):

```bash
stapel-create-project shop --type monolith --title "Shop" --url https://shop.example \
    --company-name "Acme" --company-email hi@shop.example \
    --modules workspaces billing notifications \
    --auth-model public --auth-kinds phone,email,password \
    --theme ocean --landing --no-submodules
```

- `--auth-model none|anonymous|public|internal` — who gets an account; renders
  stapel-core's deployment posture and decides the SPA's `/login` + `/app` gate.
- `--auth-kinds` — sign-in methods (`phone,email,password,oauth,magic,sso,passkey,qr`).
- `--posture prototype|live` — stage of the inherited settings (default `live`);
  local settings are always `prototype`, where OTP is mocked and logged.
- `--theme default|ocean|forest|crimson|graphite|amber|<path>` — colour theme.
- `--allow-unreleased` — accept modules with no PyPI release yet (`--help`
  lists them); they install from the sibling workspace checkout
  (`-e ../stapel-<name>`), so the project builds only inside the workspace.

A companion brick (promotions, delivery, inventory, courses next to orders)
wires itself: when its target is selected too, the generated settings merge
its `preset.SETTINGS_DEFAULTS` with the composite presets, under any explicit
value. `stapel-config-lint` CFG011 flags a companion installed with no
registration, or a registration naming a comm Function no installed app
provides.

The generated frontend carries its gates: `npm run lint` (every stapel rule at
error), `npm test` (nav gate), `npm run build`, `npm run gen:tokens:check`.

#### Mobile app (`--mobile kmp`)

The same invocation also generates `mobile/`: one Kotlin Multiplatform app
(Android, iOS, desktop JVM) on the [stapel-kmp](https://github.com/usestapel/stapel-kmp)
libraries, next to the backend (minimal and monolith projects).

```bash
stapel-create-project shop --type minimal --title "Shop" --url https://shop.example \
    --company-name "Acme" --company-email hi@shop.example \
    --modules auth --auth-model public --auth-kinds phone,email,password \
    --mobile kmp --mobile-offline --mobile-maven-repo local
cd shop/mobile && make check        # every proof gate the machine can run
```

- `--mobile kmp` — the installed bricks that have a stapel-kmp library, the
  web's theme byte for byte, environments per platform (the Android emulator
  reaches the host at `10.0.2.2`), the project's own backend module wired to
  the codegen plugin (`make contracts` once it has endpoints). Selected modules
  with no KMP library are listed as `pending` in `mobile/stapel.composition.json`
  and printed. Sign-in kinds the mobile client cannot complete yet (oauth,
  magic, sso, passkey, qr) are left out and named; a selection with none it
  can complete is refused.
  Install rules: `profiles` needs `auth` with a sign-in model (`ProfilesBrick`
  owns no session) — refused otherwise; it is emitted as `ProfilesBrick()`
  with no picker.
- `--mobile-offline` — the durable cache (`stapel-cache-room`) and its one
  `offline(...)` line.
- `--mobile-avatar-upload` — the profiles avatar change: adds `cdn` (its
  uploader's backend) to the modules; the app passes its picker,
  `ProfilesBrick(picker = …)`. Reference-data seeds (`sync_languages` for
  profiles) run in a monolith's `bootstrap.sh` and after `migrate` in a
  minimal project's README and `make run`.
- `--mobile-id`, `--mobile-name`, `--mobile-shell AdaptiveTabs|Stack` —
  application/bundle id (default from `--url` and the name), display name,
  shell template.
- `--mobile-maven-repo local|DIR` — required while the stapel-kmp train is not
  on Maven Central: mavenLocal or a staging repository directory.

`mobile/scripts/mobile-check.sh` (`make check`, root `make mobile-check`) runs
the codegen and token drift gates, the nav gate (JVM and iOS simulator),
`assembleDebug`, a desktop launch smoke, an Xcode build + simulator launch and
deep-link smoke, and — with `WALK_BASE_URL` — the sign-in walk against the
running backend. Each gate prints PASS, FAIL or NOT RUN (missing tool); `STRICT=1`
fails on NOT RUN. `mobile/README.md` is the owner's checklist before a store
build (signing identities, bundle ids, the deep-link association files the
monolith's nginx serves at `/.well-known/`). The stapel-kmp data the emitter
reads is vendored and digest-pinned (`python -m stapel_tools.composition.kmp.vendor`).

### `stapel-nav-plan --svg` and `stapel-shell-lint` — the navigation, before and after

`stapel-nav-plan [create-project flags] --svg DIR [--labels labels.json]` prints
every platform's resolved navigation and writes one wireframe per platform,
audience and size class (`react-guest-compact.svg`, …): header slots, the carrier
with the destinations it shows and its "More", the guest's sign-in entry. Drawn
from the plan alone — deterministic, no browser.

`stapel-shell-lint [PROJECT] [--baseline FILE] [--write-baseline FILE]` checks a
scaffolded project statically: NAV001 a route outside the shell layout route,
NAV002 a page module nothing binds or routes, NAV003 an `stapel.app-nav.json`
entry without an `app.pages.ts` binding (or the reverse), NAV004 a generated nav
file that differs from its recorded hash, NAV005 no `navigation.resolved` (or a
sign-in with no account slot). A baselined finding is a warning. It cannot see a
route tree built at run time (the generated vitest gates walk the router) nor
mobile screens (NAV006, queued).

### A project's own pages, labels, search control and home

- **A screen of your own:** one entry in `stapel.app-nav.json` (project root),
  one binding in `frontend/src/app.pages.ts`, its label text in
  `frontend/src/app.labels.json` (`{"en": {"app.nav.parts": "Parts"}}`), then
  `make nav-regenerate`. The two `.ts`/`.json` files are the project's and are
  never regenerated; `src/app.labels.generated.ts` registers the labels. An own
  page without a label is NAV-E11 under `--strict` and shows
  `app.<id> (no label in src/app.labels.json)` otherwise.
- **Who sees what:** `navigation.guest.memberDestinations` is `hide` for a
  storefront archetype and `wall` elsewhere; `guest.wall` / `guest.hide` list
  per-destination exceptions. Under the storefront header the admin section is
  the `staff` audience's (`resolved.audiences.staff`, a member whose session
  says `is_staff`). `destinations.hidden` on a parent hides its subtree.
- **The header search:** `slots.search` takes the search pair's `search.box`
  embed (`auto`) or an own component, `"app.<id>"`, bound in `app.pages.ts`
  like a page; once filled, `/s` is reached from it and no longer pending.
- **Reachability:** every destination of every audience is reachable at every
  size class (NAV-E10). `@stapel/shell-react` 0.20.1's dock has no "More", so a
  default or preset `island` past its cap of five becomes the drawer (the dock
  still floats under it) and `resolved.notes` says why; an explicit one is refused.
- **The home page** (`--pitch "…"`, composition key `pitch`): the title, the
  pitch, the sign-in entry for a guest and a link to each top destination of
  the visitor's menu — read from `nav.generated.ts`. Nothing to link is an
  empty state, never instructions. Account and admin indexes list their screens.
- `stapel-nav-plan --app-nav FILE --assume-bound` (or `--bound id,id`) plans,
  under `--strict`, the own pages a change is about to add; `--app-labels FILE`
  reads their labels.

### Project provenance (`stapel.composition.json` → `provenance`)

A control plane can check what generated a project, and whether its files are
still what the scaffold wrote, with nothing but sha256:

| Field | Meaning |
|---|---|
| `schema` | `stapel.provenance/1` |
| `tool`, `version` | `stapel-tools` and the release that generated the project |
| `recipe` | the composition's `recipe` object (e.g. `{"name": "shop", "version": 2}`), or `null` |
| `hash` | `sha256` — lowercase hex of the file's bytes as written |
| `files` | `{project-relative path: hash}` for every file under `frontend/` and `mobile/` at generation |
| `regenerated` | the subset `stapel-nav-regenerate` owns: it rewrites them, updates their hashes and sets `regeneratedBy` |
| `regeneratedBy` | the release of the last regenerate, when there was one |

A file in `regenerated` whose hash differs was edited by hand (the generated
gate fails on it too); any other listed file is the project's after
generation, so a difference there is the project's own work, not drift.

### `stapel-new-service` — add a service to an existing project

```bash
stapel-new-service auth
stapel-new-service auth --title "Auth Service" --prefix iron-
stapel-new-service blog --celery
stapel-new-service blog --dry-run
```

### `stapel-new-library` — scaffold a standalone stapel-* package repo

For contributing a new reusable package to the framework (or building your
own to the same standard). Materializes the Stapel library standard: flat
layout, `STAPEL_<NAME>` settings namespace, comm surface with JSON schemas,
serializer seams, MODULE.md, community files, CI with the codecov
ratchet/floor policy, ruff git hooks. The generated repo's own test suite
is green out of the box.

```bash
stapel-new-library search                                 # L2 service module
stapel-new-library attributes --kind library              # L1 importable lib
stapel-new-library support-chat --title "Support chat" --dir ~/Projects
```

Kinds: `module` (default — Django app with models/views/comm surface;
modules never import each other) and `library` (importable package without
service identity, like stapel-attributes).

### `stapel-new-react-lib` — scaffold a headless `@stapel/<module>-react` pair

The frontend counterpart to `stapel-new-library`: materializes a headless
React/TS pair from the auth-react etalon (frontend-standard §9,
frontend-core-architecture §4 checklist) into a stapel-react monorepo
(`packages/<module>-react`). Emits the layer stack `api → model → flows →
headless → i18n`, namespaced query keys, the `create<Module>Runtime` /
`<Module>Provider` wiring, a module-scoped i18n bundle + errors map, a vitest
smoke suite, and full package hygiene (ESM, `sideEffects:false`,
`isolatedDeclarations`, src-in-tarball, size-limit, `manifest`/`llms.txt`
exports). The `createFlowMachine` primitive is imported from `@stapel/core`,
never copied.

```bash
stapel-new-react-lib notifications                        # → @stapel/notifications-react
stapel-new-react-lib billing --title "Billing"            # backend defaults to stapel-billing
stapel-new-react-lib profiles --react-dir ~/Projects/stapel/stapel-react
```

Fork-free: the generated `package.json` wires the monorepo's env-parametrized
codegen drivers (`scripts/gen-{flows,errors,manifest}.mjs`) via env knobs
rather than duplicating them. Each pair owns three per-package drift gates
(`gen:{flows,errors,manifest}:check`); `gen:api` is core-owned. After
scaffolding: `pnpm install && pnpm --filter @stapel/<module>-react gen build
lint test`.

### `stapel-new-module` — add a Django app to a service

```bash
cd svc-auth/
stapel-new-module users
stapel-new-module billing --title "Billing Plans"
```

### `stapel-remove-service` — remove a service

```bash
stapel-remove-service auth
stapel-remove-service auth --prefix iron- --yes
stapel-remove-service auth --dry-run
```

### `stapel-codegen` — emit the frontend codegen source artifacts

Runs *inside* a configured all-modules Django instance (e.g.
stapel-example-monolith on sqlite) and emits the three language-agnostic backend
artifacts the frontend TS client is generated from (docs/done/flow-system-v1.md §0.1):

- `schema.json` — the unified drf-spectacular OpenAPI for every installed
  module (same document the instance serves at `/schema/`, produced offline via
  the `spectacular` management command — no server, byte-stable).
- `flows.json` — the `generate_flow_docs` machine artifact.
- `errors.json` — the `generate_error_keys` machine artifact: every
  `error.<status>.<name>` key the instance can raise, with its HTTP status,
  `{param}` slots, remediation hint and canonical English text
  (stapel-core's `stapel_core/django/api/errors.py`).

All three use a byte-stable JSON encoding, so regenerating without a code
change yields zero diff — the invariant a drift gate rests on.

```bash
DJANGO_ENV=local DJANGO_SETTINGS_MODULE=config.settings.codegen \
    python -m stapel_tools.codegen --out codegen/generated
```

In stapel-example-monolith this is wrapped as `make codegen` (regenerate) and
`make codegen-check` (drift gate). The generated `schema.json` then feeds
`stapel-react`'s `pnpm gen:api` (openapi-typescript → typed `@stapel/core` API).

### `stapel-analytics-report` — typed-analytics summary report

Generates the analytics/flow report (frontend-guardrails §3.3) across a pnpm
workspace of `@stapel/*-react` pairs and/or a customer app, from static
generated artifacts (`events.json`/`manifest.events`, backend `flows.json`,
`manifest.machines`) plus a syntactic scan of TS/TSX call sites
(`tracked()`/`trackedSubmit()`/`track()`, `data-analytics="flow"/"none"`
markers, `eslint-disable … -- description`). Two slices are always separated:
**app** (customer code) and **library** (`@stapel/*` pairs).

```bash
# machine-readable report.json to stdout
stapel-analytics-report path/to/stapel-react

# report.json + report.md + report.html into a dir, with canonical backend prose
stapel-analytics-report path/to/stapel-react \
    --backend-flows path/to/monolith/codegen/generated/flows.json \
    --out ./analytics-report

stapel-analytics-report ./my-app --package packages/web --format md
```

Outputs `report.json` (for the Studio project passport), `report.md`, and a
self-contained `report.html`. Per event: description, typed props, emit sites
(`file:line` + component), linked flow. The flow report joins backend flows with
frontend coverage and renders a `[gated: <ENV>]` badge (from `gated_by`, task
G6 — absent means always-on). `--capabilities` is reserved (§3.4 env-aware).

### `stapel-catalog` — module-catalog aggregator

Aggregates every module's `docs/capabilities.json` (the fourth contract
artifact) into a catalog for stack advisors and CTO prompts. Emits
`catalog.json` (the full machine aggregate — every source document verbatim
plus roll-up totals and curated recipes), `catalog.md` (a compact,
prompt-ready projection: header roll-up, then per module a `provides`
one-liner, an axis table `key | default | ops gated`, extension-point names and
requires) and `llms.txt` (the fleet's own **root index**, badge-canon §3 p.5:
one line per module — its `provides` one-liner and a link to that module's
own `docs/llms.txt`, the fifth contract artifact from `stapel-llms-txt`
below). `llms.txt` is what an agent that does not yet know which module it
needs should read FIRST — one small file instead of catalog.md in full or
every modular `docs/llms.txt`. A module counts as "described" only once its
own `docs/llms.txt` actually exists on disk (or in the wheel, under
`--from-installed`) — a module without one yet is listed by name under "Not
yet described", loudly, never silently dropped. All three outputs are
deterministic (modules sorted by name, axes by key, no timestamps), so they
are stable enough to commit into other repos' system prompts.

```bash
# scan a workspace (repos without capabilities.json are skipped with a warning)
stapel-catalog --workspace ~/Projects/stapel --out-dir ./catalog

# explicit module repos (or direct capabilities.json paths)
stapel-catalog ../stapel-auth ../stapel-billing --out-dir ./catalog

# add curated composite recipes (marketplace = N modules) as their own section
stapel-catalog --workspace ~/Projects/stapel --recipes recipes.yaml --out-dir ./catalog

# the environment IS the source: every installed stapel-* wheel, no checkout
stapel-catalog --from-installed --index -o ./stack_index.json
```

#### Freshness is a property, not a chore

Two rules keep a catalog from becoming a lie:

1. **`--from-installed`** sources the aggregate from the *current
   environment* — every installed `stapel-*` distribution that ships
   `docs/capabilities.json` in its wheel (modules ship `capabilities.json`,
   `flows.json`, `errors.json`, `CONFIG.MD` and — once a module adopts
   `stapel-llms-txt` — `llms.txt` as package-data, so an installed-sourced
   index is not a degraded one; the root `llms.txt`'s "described" count comes
   from the same wheel-shipped files). The result is a pure function of the
   lockfile: it cannot drift away from the code the product actually runs, no
   matter whose discipline lapses.
2. **`--check`** is the drift gate for a *committed* catalog: it rebuilds in
   memory and compares byte-for-byte against the artifact on disk, exiting
   non-zero on any mismatch. A committed aggregate without this gate in CI is
   a snapshot that will go stale silently — that is not a hypothesis, it is
   how both of this project's aggregates rotted. Wire it next to
   `make contract-check`.

`stapel-tools` deliberately commits **no** catalog of its own: the artifact
belongs in the repo that consumes it, behind that repo's `--check` gate.

Recipes are curated, not derived — a minimal, dependency-free YAML subset:

```yaml
recipes:
  - name: marketplace
    summary: Two-sided marketplace — accounts, profiles and listings.
    modules: [stapel-auth, stapel-profiles, stapel-listings]
    notes: reviews live in a separate target-generic module
```

### `stapel-docs` — bilingual API/flow documentation

Renders `docs/api.en.md` + `docs/api.ru.md` at a generated project's root
from artifacts it already ships: `schema.json` (endpoints, DTO fields —
descriptions sourced straight from backend docstrings, R004 canon),
`flows.json` (flow/step user stories) and `errors.json` (every
`error.<status>.<name>` code). Where a module has already shipped a
Russian translation (`translations/flows.ru.json` /
`translations/errors.ru.json` — the stapel-translate precedent), the
Russian doc uses it verbatim; where it hasn't (yet), the English text is
shown with an honest `(en)` marker instead of a fabricated translation.
Supports three schema layouts: a monolith's `codegen/generated/schema.json`
aggregate (grouped back into per-module sections by path prefix), a
per-service/vendored-lib `<service>/docs/schema.json`, or a literal
`<mod>/api/v1/schema.json`.

```bash
stapel-docs .              # write docs/api.en.md + docs/api.ru.md
stapel-docs . --check      # drift gate (pre-commit's api-docs-check)
```

A project with no `schema.json` generated yet is a graceful no-op, exit 0.

### `stapel-gen-client` — project-owned typed API-client override

Tier 2 of the answer to "if we override a module's backend, its frontend
pair must handle that" (`docs/pending/profile-fields.md` "Owner
addendum"): regenerates a typed TS client from the PROJECT'S OWN
`schema.json` (not the library's upstream one) into
`frontend/src/api/generated-override/<module>/schema.ts` — reusing
openapi-typescript (the same generation core stapel-react's own
`scripts/gen-api.mjs` uses) via `npx`, not a reimplementation. A pair's api
layer can point at this file instead of its own bundled types once a host
has overridden that module.

Only does anything once the project actually HAS an override — a
non-empty `STAPEL_SWAP = {...}` anywhere in the project, or an explicit
`stapel.override.json` with `"clientOverride": true`:

```bash
stapel-gen-client .              # no-op without an override signal
stapel-gen-client . --check      # drift gate (pre-commit's gen-client-check)
stapel-gen-client . --force      # generate even without a detected override
```

### `stapel-verify` + `stapel-lint.toml` — the arsenal, and the switch a legacy project needs

```bash
stapel-verify .                    # every composed linter, human table
stapel-verify . --json             # machine output (profile + per-linter)
stapel-verify . --run-native       # also execute the profile's native gates
```

Every linter `stapel-verify` composes encodes a **stapel** contract, which is
a fair gate only against a project stapel generated. An imported legacy tree
trips hundreds of them on its first commit, none describing a defect — and a
permanently red gate is a gate that is off, minus the record.

`stapel-lint.toml` at the project root is that record. One **mode per
surface** (`python`, `frontend`, `docs`, `i18n`, `deploy`):

| mode | meaning |
|---|---|
| `stapel` | run the stapel arsenal for the surface (the default — an absent file means this everywhere, so a generated project is unaffected) |
| `native` | the project's **own** linter is the gate; `command` is mandatory |
| `off` | the surface is not gated; `reason` is mandatory |

```toml
# stapel-lint.toml
[surface.python]
mode = "native"
command = "ruff check ."

[surface.frontend]
mode = "native"
command = "npm run lint"

[surface.docs]
mode = "off"
reason = "reference docs live in Confluence, not the repo"

[waivers]
SWAP002 = "presenters are the app's own; see ADR-7"
```

Three rules keep it from becoming a silent kill switch, all borrowed from
`stapel_core.django.check_guard`'s waiver canon:

* `off` without a `reason`, `native` without a `command`, or a `[waivers]`
  entry with an empty reason is an **error in the profile** — the gate stops
  and names the line, it never degrades into "run nothing";
* every non-`stapel` surface still emits a report line carrying its mode and
  its reason, in the table and in `--json`, so what was *not* checked is
  visible next to what was — including a waiver that matched nothing;
* a `native` command is a shell command out of the tree under inspection, so
  it does not run without `--run-native`. Studio's sandbox passes it (it
  already runs the project's own `make controls` there); a bare local run of
  an untrusted checkout does not.

A native gate's **exit code is the verdict** and its output tail is the
evidence — stapel deliberately does not parse another tool's format, and the
coder loop never needed it to: it already reads `make controls` tails the
same way.

### `stapel-lint` — project-specific static linter

```bash
stapel-lint                        # scan current directory
stapel-lint svc-auth/              # scan specific service
stapel-lint --stats                # show per-rule counts
stapel-lint --ignore R002          # skip a rule
```

Rules: R001 bare `Response()`, R002 `serializers.ValidationError`, R003 undocumented `@action`,
R004 `@dataclass` without docstring, R005 hardcoded error string, R006 `StapelResponse(dict)`,
R007 documented endpoint without `@flow_step`, R008 (warning) lifecycle/security flag in
`get_or_create(defaults=…)`, R009 synchronous `call()` of a long-running operation,
R010/R011 Cyrillic and mixed-script identifiers, R012 `handle_exception` branching on a
`rest_framework.exceptions` type, R013 a list endpoint answering a hand-built, unbounded page
envelope.

**R012** — that refusal belongs to the fleet's `EXCEPTION_HANDLER`
(`stapel_core.django.api.errors.stapel_exception_handler`, which since core
0.61.0 answers 401/403/404/405/406/415/429 with the localizable envelope and
the headers DRF set). A view that converts one of those types itself gives one
endpoint a different body and recomputes numbers DRF already computed —
stapel-cdn 0.20.0 answered a throttle wait one second past the `Retry-After`
on its own response. Converting the module's **own** exception type there is
correct and is never reported (stapel-workspaces' `BillingSeamMixin` →
`BillingUnavailable` → 503): the rule only resolves names that reach
`rest_framework.exceptions`. It does not read `django.http.Http404` or
Django's `PermissionDenied`, and it does not see a refusal intercepted in
`dispatch()` or a middleware. The settings half of the same closure —
a deployment whose effective `EXCEPTION_HANDLER` is not core's — is
`stapel_core.error_envelope.W001` (stapel-core 0.61.1), a Django system check,
because only a booted process knows the effective value.

**R013** — a `get`/`list` of a view class without a `pagination_class` (on the
class or a base in the same module) builds `{"results": …}` or `{"items": …}`
by hand, and nothing in the method bounds the rows (no slice, no `limit`,
`anchor`, `cursor`, `page_size` or `paginat…` name). It looks paginated on the
wire and returns the whole table. The canon is `AnchorPagination`
(`stapel_core.django.api.pagination`). It cannot see a bound applied inside a
service the view calls (say so with `# noqa: R013` and the reason, on the
reported line or the `def`), and it does not report a bare `many=True` list:
vocabularies and per-parent lists are legitimately unpaginated.

Suppress per-line: `# noqa: R001`. R012 also takes a method-scoped
`# stapel: owns-refusal` for a view that genuinely owns a DRF refusal — write
the reason next to it.

### `stapel-migration-lint` — expand/contract gate for Django migrations

```bash
stapel-migration-lint                        # lint every app under .
stapel-migration-lint svc-app/ --json        # machine output (+watermarks/floors)
stapel-migration-lint . --base-sha <sha>     # verify against the previous release
stapel-migration-lint . --strict             # warnings become errors
```

Static (AST) analysis — no Django settings needed, so it runs on customer
project checkouts at release cut AND on `stapel-*` module repos in CI.
Rules: MIG001 destructive op (`RemoveField`/`DeleteModel`/`Rename*`/narrowing
`AlterField`) requires a phase marker on the file (see below); MIG002 with
`--base-sha` the destroyed target must not be referenced by the app's code at
the previous release's sha; MIG003 `RunPython`/`RunSQL` without a reverse
requires `# stapel: irreversible` (lowers the app's `reversible_floor` in
release.json); MIG004 a NOT NULL column the database cannot fill: an
`AddField` on an existing model without `db_default` or `null=True` (a
Python `default=` is not in the column, so the previous release's INSERTs
fail during migrate→swap and after a rollback), or an `AlterField` null → NOT
NULL with no `default`/`db_default` and no data-carrying `RunPython` before it
(existing NULL rows abort the migration). A later `AlterField` adding
`db_default` fixes a published AddField forward; tables created in the same
file (or, with `--base-sha`, since the base) are exempt; escape with
`# noqa: MIG004` on the line the call opens on. MIG004 grades only migrations
written after it: the fleet's already-published cases are listed inside
stapel-tools, and any other project records its history once with
`stapel-migration-lint . --write-baseline`, which writes
`[tool.stapel.migration_lint] mig004_baseline = { "<app_label>" = "<number>" }`
to pyproject.toml (migrations numbered at or below it are not graded; no git
needed; run it on the published main, not on a branch carrying a fresh
defect). Unreported history is still a rollback risk: those columns have no
database default until the library ships an `AlterField` adding
`db_default`.

*What MIG004 does not see:*
- A field or `null=` held in a variable, or built by a helper. The AST
  reads only literal keyword arguments, so an unknown `null` is not graded.
- Columns added or altered with `RunSQL`.
- A later migration that removes the `db_default` a fix-forward added.
  The fix-forward still counts.
- Whether a `RunPython` really backfills the tightened column. Any
  data-carrying `RunPython` before the `AlterField` is accepted as the
  backfill.

MIG005 both phase markers on one file
(contradictory claims — neither licenses the destructive op).

**Two phase markers, two different claims** — pick one, never both:

| marker | claim | machine-checked |
|---|---|---|
| `# stapel: contract-phase` | the code stopped using the target one release AGO (expand rN → contract rN+1); the target is already dead code when this migration runs | nothing beyond the marker — pure assertion |
| `# stapel: cutover-phase` | deletion-driven cutover: THIS migration carries the data out and then removes the target, in one release | a data-carrying `RunPython` (forward code is not `RunPython.noop`) must appear **before** the destructive op in the same `operations` list |

`contract-phase` is the default shape and the only one safe under a rolling
deploy. `cutover-phase` is safe only where a deployment never runs old and
new code against the same schema at once — a stop-the-world deploy
(`docker compose up -d`, what this fleet does); under rolling/blue-green the
old process would keep writing to a table already drained and dropped. It is
not a synonym for `contract-phase` and not a general licence to destroy: a
`cutover-phase` file whose destructive op has no data path before it is still
MIG001. What stays the author's assertion: that the `RunPython` carries THIS
target's rows (the callable's body is out of AST reach) and that the deploy
is stop-the-world. `RunSQL` does not count as the data path — from the AST a
copying `INSERT…SELECT` and a destructive DDL string look the same.

### `stapel-api-lint` — HTTP surface versioning gate (§60)

```bash
stapel-api-lint .                            # diff against the newest reachable v<semver> tag
stapel-api-lint . --base-ref v0.6.2          # diff against a specific release
stapel-api-lint . --json                     # machine output
stapel-api-lint . --strict                   # warnings (SCHEMA001) become errors
```

Diffs the committed `docs/schema.json` at a baseline git ref against the one
in the working tree and classifies the diff as additive or breaking, per
`docs/pending/api-versioning.md` §3. The contract pipeline's drift gate
already tells you the schema *changed*; nothing until now decided whether the
change breaks a caller — the author did, from memory, at release time.

Canon: `/<mod>/api/v1/…`, the version segment right after `api/`, one counter
per module. **Breaking** = an endpoint removed/renamed; a field removed,
renamed or retyped; a required-status flip in the direction that hurts
(optional→required in a REQUEST, required→optional in a RESPONSE — the
opposite flip on each side is a strengthening and stays additive); a response
status code disappearing; an operation's auth contract changing; an enum value
removed (always), or added to an enum marked `x-stapel-closed-enum`. Enums are
OPEN by default: adding a value is additive and clients must ignore what they
do not know.

| rule | level | what it holds |
|---|---|---|
| API001 | error | a breaking diff must be carried by BOTH a sufficient version bump (pre-1.0 minor, post-1.0 major — library-standard §1.4) AND a `docs/UPGRADE.json` record of `kind: "api_change"` for the new version |
| API002 | error | a breaking change may not land in place: `vN+1` must appear beside the frozen `vN`, and `urls.py` must still mount `urls_vN.py` — a version in the schema but not in the URLconf is documented, not served |
| API003 | error | a `vN` present at the baseline may not disappear before its `x-stapel-sunset` date (or with no sunset ever declared — a window that never opened cannot have closed) |
| SCHEMA001 | warning | `docs/schema.json`'s `info` block must follow the fleet convention (below): the drf defaults `info.version: "0.0.0"` + empty `info.title` are clean; a lib that writes its package version there, or any other `info` shape, is flagged |

**The `info.version` convention.** `info.version` is *not* the contract's
version. Every lib leaves `SPECTACULAR_SETTINGS` unset in its
`_codegen_settings.py` so its emitted triad stays byte-identical to the
monolith aggregate's slice — and the aggregate runs on drf defaults, which
emit `info.version: "0.0.0"` with an empty `info.title`. That pair is the
correct state and SCHEMA001 is silent on it. The version a consumer pins
lives in `pyproject.toml` and in the pair's `manifest.json`
(`backend.contract`). SCHEMA001 therefore fires on *divergence from* the
convention — most usefully when a lib passes `package=`/`version=` to
`get_spectacular_settings` and quietly stops matching the aggregate.

No baseline (no git repo, no `v<semver>` tag, or no schema at that ref) means
API001-003 do not run, and the linter says so in a note rather than inventing
a "before". A repo with no `docs/schema.json` has no HTTP contract to check
and is silent. Composed into `stapel-verify`, which forwards its `--base-sha`
as the baseline ref.

### `stapel-authz-lint` — the "credentials verified, authorization never asked" gate

```bash
stapel-authz-lint .                          # lint the project in .
stapel-authz-lint . --json                   # machine output
stapel-authz-lint . --strict                 # AUTHZ003 (warning) becomes an error
stapel-authz-lint . --probe                  # AUTHZ007's runtime half (needs DJANGO_SETTINGS_MODULE)
stapel-authz-lint . --probe --cookie-name app_jwt
```

On 2026-08-24 stapel-core shipped five security releases (0.38.0-0.43.0) for
one defect class wearing five costumes: every place where the code proved
*who you are* and then never asked *what you may have*. `JWTCookieLoginView`
is the admin login view, but named no `authentication_form`, so Django used
the plain `AuthenticationForm` — `is_active` and nothing else — and
`form_valid()` then called `login()`, `create_tokens()` and
`set_jwt_cookies()` with no staff check on that path. Any active account's own
password minted a fleet-wide JWT pair. The file *did* read `is_staff` three
times; all three sat in `dispatch()`'s already-authenticated branch, so every
file-level grep called it safe.

Every one of the five was found by a human reading code. None was found by a
test, because each component's suite was green: the login view did log people
in, the refresh endpoint did return a token, the blacklist did blacklist. The
defect lived in what was **not** written, and nothing in the fleet read for
absence.

| rule | level | what it holds |
|---|---|---|
| AUTHZ001 | error | a `LoginView` subclass defining `form_valid` must either name an `Admin*` authentication form (class attribute or `get_form_class`) or read authorization (`is_staff`/`is_superuser`/a permission call) inside `form_valid`'s own body — a gate in a sibling method is not on the minting path |
| AUTHZ002 | error | `create_tokens`/`set_jwt_cookies` in a function that also calls `login()` or `form.get_user()` needs an authorization read **earlier in the same function**. A token outlives the request that minted it, so a check after the mint is a log line |
| AUTHZ003 | warning | an explicit `refresh_access_token(x, None)` re-mints from the presented token's own claims (up to `JWT_REFRESH_TOKEN_LIFETIME`, 7 days), resurrecting revoked flags. Since core 0.39.0 the django-layer default is the database loader, so the bare call is the safe form and only the typed-out `None` is flagged — it must be a decision, not an omission |
| AUTHZ004 | error | a `get_user()` **method** override returning `objects.get()` needs an `is_active`/`user_can_authenticate` check. `get_user` resolves `request.user` on every request after the one that authenticated, so dropping it lets a deactivated account keep a live session for the life of the session cookie |
| AUTHZ005 | error | a revocation/blacklist entry read or written through `django.core.cache.cache`. Django builds the real key from *this deployment's* `KEY_PREFIX`, so `auth` wrote `auth:1:jwt_blacklist:<jti>` while `profiles` read `stapel_profiles:1:jwt_blacklist:<jti>` — use `stapel_core.core.revocation_store.revocation_cache()` |
| AUTHZ006 | error | a view or `@action` reachable **without authentication** (`AllowAny`, an empty `permission_classes`, `IsAuthenticatedOrReadOnly` on a read) that reads a **filter-bypassing manager** (`all_objects`, `_base_manager`, `with_deleted()`, `all_with_deleted()`, `only_deleted()`) and answers with **identity or moderation state** (`owner`/`owner_id`/`user_id`/`created_by`, `moderation_*`, or the `status` of a row the default filter hides). Each half is ordinary; together they are an enumeration oracle |
| AUTHZ007 | error | a **host-defined** authentication class listed in `REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"]` whose `authenticate()` **raises** an authentication failure — directly, or through a same-module helper it does not catch. A default authenticator runs before EVERY view, including an `AllowAny` one, so a raise is a 401 no permission class gets to override. Return `None` for a credential you cannot use (stapel-core's own `JWTCookieAuthentication` does) and log the reason |

Suppress with `# noqa: AUTHZ00N` on the reported line; a written reason after
the code on the same line is read fine, and is the point. AUTHZ007 has a second,
class-scoped escape — `# stapel: strict-authenticator` in the class body — for
an authenticator that is meant to be a verdict; write the reason next to it.

**AUTHZ006 — the second defect this family was paid for.** On 2026-08-28
`stapel-listings` shipped 0.8.0 for a hole none of AUTHZ001-005 could see,
because nothing on the path minted a credential or overrode `get_user`:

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
and soft-deleted rows included.

The rule keys on **the missing decision**, not on the permission and not on the
manager, because the shipped fix changed neither: 0.8.0 is still `AllowAny`,
still `all_objects`, still the same serializer in the schema. Deleting the
endpoint or locking it to services was the *wrong* fix and was tried first — a
real browser client (`@stapel/listings-react`'s `ListingDetail`) needs the
probe to tell "removed" from "never existed", since `GET /{pk}/` 404s
identically for a deleted row and a made-up id. **Keep the capability, remove
the disclosure:** full view for a fleet service and for the row's own owner,
one boolean for everyone else — a signed-in stranger included, or the oracle
costs an attacker one free account. A branch on ownership or permission in the
handler (or a named predicate in the same module) is what silences the rule,
because that branch *is* the fix.

**AUTHZ007 — the inverted member: authentication answering *for*
authorization.** Every other rule in this family is about a check that is
missing. This one is about a check that happens too early and too widely. On
2026-09-07 a client backend (MR !16) had, in `accounts/auth.py`, a class wired as the
deployment's only `DEFAULT_AUTHENTICATION_CLASSES` entry:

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
reachable with a dead access token — but a raising authenticator answers 401
before any view runs, so the one call that repairs an expired session was the
one call an expired session could not make. And the window is guaranteed, not
rare: the browser keeps sending the access cookie for seconds after the token
inside it dies, because the cookie's `Max-Age` is counted from when the
*browser* received it and the token's `exp` from when the *server* minted it.
Every continuously signed-in user was thrown to the login screen once an hour
and let back in three seconds later, when the credential rotted enough for the
browser to drop the cookie.

DRF's own convention leaves room for both — return `None` when the request
carries no credential of this kind, raise when it carries one that is invalid —
and that room is safe for an `Authorization` header, which a caller attaches
deliberately. It is not safe for a **cookie**, which the browser attaches to
every request whether the caller meant to assert anything or not, and it is
never safe for a class in the **default** list, which runs on views its author
has never seen. So stapel-core's `JWTCookieAuthentication` returns `None` — "no
opinion, ask the next authenticator, then ask the permissions" — for a
blacklisted, expired or invalid token, and that is the contract this rule
holds. **Nothing is loosened by returning `None`:** an unusable token granted
nothing either way, and a protected view still answers 401, through
`IsAuthenticated` plus `authenticate_header()` instead of through an
exception.

So the rule reads the *settings* for which classes are the fleet-wide default,
keeps only the ones the **host** defines (a `stapel_*` or vendor dotted path
never enters the index — the class that *defines* the contract is never scanned
against it), and reads `authenticate()` for a raise. Keeping the raising helper
is fine and is what the fix did: `try/except AuthenticationFailed` → log →
`return None` silences the rule, because that shape *is* the repair.

```bash
stapel-authz-lint backend --probe    # DJANGO_SETTINGS_MODULE=config.settings.local
```

`--probe` is the runtime half, and it exists because the static half cannot
resolve a base class: it hands every configured authenticator a request
carrying a garbage `stapel_jwt` cookie and asserts `authenticate()` returns
`None`. Four outcomes, and only two of them fail: `ok`, `raised` (AUTHZ007
observed rather than inferred), `returned` (authenticated *somebody* off a
garbage token — worse than the rule it was written for) and `inconclusive`
(the class could not be built, or blew up on something that is not an
authentication verdict — never counted as a pass). It is opt-in and is **not**
composed into `stapel-verify`, which stays static and boots nothing.

**What these rules cannot catch, stated plainly** — a rule that pretends to
cover more than it does is worse than one whose edge is written down:

- Recognition is syntactic. There is no import resolution, no cross-module
  call graph, no dataflow. An authorization helper **imported from another
  module** reads as absence; only same-module predicates are followed (one
  fixed-point hop, so `form_valid` → `has_admin_access` → `is_staff` passes).
- AUTHZ001 keys on a base class whose name ends in `LoginView`. A credential
  view built on `APIView`, `View` or a bespoke base is invisible to it —
  AUTHZ002 is the net underneath, and it only fires where `login()` or
  `form.get_user()` appears.
- AUTHZ002 does not fire on a mint with no credential call in the same
  function: a DRF flow that mints for an account some service already verified
  (password reset, OTP promotion — ~15 such call sites in stapel-auth) is the
  intended grant, not this class. The cost of that precision is that a genuine
  bypass **split across two functions** is not seen.
- "Before the mint" is source order, not execution order. A read inside a
  branch that never runs, or a helper whose refusal is a logged warning rather
  than a return, satisfies the rule.
- AUTHZ003 sees a literal `None`, never a value. `loader or None` and a
  variable that happens to be `None` at runtime both pass.
- AUTHZ004 covers `objects.get()`. `objects.filter(...).first()`, a manager
  method, a cache lookup or a raw query in a `get_user` override are not
  matched.
- AUTHZ005 decides "is this about revocation?" from the enclosing function
  name, the enclosing class (name and class-level constants), and identifiers
  and string literals **inside the call itself**. Deliberately not from prose:
  a docstring mentioning the blacklist next to an unrelated `cache.clear()` is
  how a rule earns its first blanket suppression. A revocation key built from
  a constant imported from elsewhere and named nothing revocation-ish is
  missed.
- AUTHZ006 reads **statically declared** response fields: serializer class
  attributes, `Meta.fields`/`read_only_fields` string lists, the literal dict a
  hand-written `to_representation` returns, and a literal dict built in the
  handler itself. It does **not** see a serializer chosen at runtime, a
  response assembled from `**kwargs` or a comprehension, `fields = "__all__"`
  (no model resolution, and guessing would be its first false positive), or a
  disclosing column aliased to an innocuous name. Silence from AUTHZ006 is not
  proof a response is clean, and the message says so on every hit.
- AUTHZ006's serializer index is keyed by **bare class name** across the
  project — no import resolution, so two same-named serializers in different
  apps merge. Linting a single file indexes that file's own directory; linting
  a project indexes the whole tree.
- AUTHZ006 reads permissions only from a **list literal** — `permission_classes
  = PUBLIC_PERMS` or a computed list is "not declared", and with nothing
  declared anywhere the project's `DEFAULT_PERMISSION_CLASSES` decides, which
  is a setting this linter does not resolve. Undeclared means silent, not
  assumed-open.
- AUTHZ006 treats any ownership/permission decision in the handler as the fix,
  without checking that the disclosing branch is the guarded one. A handler
  that branches on `owner_id` and then returns the full serializer from *both*
  arms passes. Source-order and branch-reachability are outside every rule in
  this family.
- AUTHZ007 reads the class the settings *name*. An `authenticate()` **inherited
  from a base class** is not resolved (no base-class resolution anywhere in this
  family), a raise out of a helper in **another module** is invisible, and a
  per-view `authentication_classes` is deliberately not read — it is scoped to
  views whose permissions the same author wrote. `--probe` is what covers the
  first two, against a booted deployment.
- AUTHZ007 matches a declaration to a class by dotted **module path**, so two
  same-named authenticators in different apps stay distinct. A settings string
  rooted at a `sys.path` entry the linter cannot see resolves to no file, and
  then the declaration widens to the bare class name — a wider match rather
  than a rule that silently does not run.

Composed into `stapel-verify` (surface `python`), so a project picks the gate
up on its next stapel-tools upgrade with nothing to regenerate.

### `stapel-sibling-lint` — the suite imports what nothing declares

```bash
stapel-sibling-lint .                        # lint the repo in .
stapel-sibling-lint . --json                 # machine output
stapel-sibling-lint . --strict               # SIB004/SIB005 (warnings) become errors
```

On 2026-08-24 three releases died of one defect within hours of each other —
stapel-chat 0.5.0, stapel-core 0.44.0, stapel-notifications 0.17.0. All green
on a laptop, all red on the runner, all at test *setup* with
`ModuleNotFoundError`, all re-released the next morning with no product change.
The mechanism: this fleet develops in ONE virtualenv that has every sibling
installed, so a test may import `stapel_moderation` while `pyproject.toml`
never says the suite needs it. Nothing in the repo disagrees — pytest is happy,
ruff is happy, review is happy, because a reader cannot see an absence. The
runner, which installs only what is declared, is the first machine to find out.

| rule | level | what it holds |
|---|---|---|
| SIB001 | error | a suite file imports a top-level `stapel_*` package that pyproject declares in neither `dependencies` nor the `test` extra. Imports are collected at any depth — function bodies, fixtures, `try` blocks — because that is where the ones that shipped were hiding |
| SIB002 | error | a suite file names an undeclared `stapel_*` package in an `INSTALLED_APPS` list. There is no `import` token on that line and it imports all the same: `override_settings` fires `setting_changed`, Django reloads the app registry, and every label is loaded for real (stapel-core 0.44.0, verbatim) |
| SIB003 | error | `pytest.importorskip("stapel_*")` — or the `requires`/`installed` seam from `tests/siblings.py` — naming an undeclared sibling. A skip is not a declaration; it is a decision to run nothing, taken silently, on every machine that lacks the package — which on CI is every machine |
| SIB004 | warning | a **declared** sibling behind a skip guard (`importorskip`, or `try: import … except ImportError: skip`) in a repo whose workflows never set `STAPEL_TEST_STRICT_SIBLINGS=1`. On CI the extra IS installed, so a skip means the install step did not do what the workflow says, and the run stays green having asserted nothing |
| SIB005 | warning | the `test` extra declares a `stapel-*` sibling no suite file imports or names (a `requires("stapel_x")` counts — the seam speaks in strings) — the other direction, so the extra cannot rot into a wish list |
| SIB006 | error | a committed `docs/errors.json` entry whose `owner` is neither this module nor `stapel_core`. The codegen reads the error registry of the interpreter it runs in, so a workspace virtualenv holding every sibling emits keys this package does not own while CI emits fewer: the artifact then describes the machine that generated it, and its drift gate flips depending on who ran it last |

**The `STAPEL_TEST_STRICT_SIBLINGS` contract** (what SIB004 asks for). Every
stapel library's suite honours one environment variable: **a DECLARED sibling
that is not installed is a FAILURE, never a skip.** Unset — a laptop, a fork,
someone who ran `pip install -e .` — a missing sibling skips with a named
reason. Set (CI, always), it fails, because CI installed `.[test]` two steps
earlier and a skip there is the install step lying. The seam is three names in
`tests/siblings.py` (`STRICT`, `installed(module)`, `requires(module, …)`), and
`stapel-new-library` now scaffolds it along with the `test` extra, the CI step
that installs it and the flag on the pytest step. The linter never runs your
suite, so it checks the two things it can see: that the declaration exists, and
that a skip-guarded suite is not shipped with CI silent about strictness.

Suppress with `# noqa: SIB00N` on the reported line, and write the reason.

**What this rule cannot catch, stated plainly:** it is not a dependency
resolver. A module maps to a distribution by the fleet's convention
(`stapel_foo` → `stapel-foo`); a distribution shipping a top-level module under
another name reads as undeclared. It does not follow transitive dependencies
either, on purpose — transitivity is not a contract, and "it worked because
something else pulled it in" is what this class is made of. The one expansion
it performs is a self-referential extra (`stapel-notifications[realtime]`
inside notifications' own `test` extra), because that is this file talking
about this file.

Composed into `stapel-verify` (surface `python`).

### `stapel-command-lint` — one command name, two apps

Django has one namespace for management commands: when two installed apps ship
the same name, `manage.py <name>` runs the one whose app is listed first in
`INSTALLED_APPS` and the other stops running with no sign.

```bash
stapel-command-lint .                    # a project, or a stapel library repo
stapel-command-lint . --fleet --workspace ~/ws   # every visible stapel-* pair
stapel-command-lint . --strict           # exit 1 on warnings
```

CMD001 (warning) two `stapel_*` packages ship one command name. CMD002
(warning) a host app and an installed `stapel_*` package do. Both name the two
commands and the two apps. Library commands carry a module prefix
(`billing_grant_credits`).

The check is static: Django's registry is keyed by name, so the losing command
is already gone from it. A project "installs" its `requirements*.txt` pins,
the `stapel_*` entries of `INSTALLED_APPS` and the members of an installed
composite. A package is identified by its `pyproject.toml` name, so a second
checkout of one library is not a second library.

A library keeping an old command name as an alias that hands over to any other
app's command declares it in that file, and is then not reported:

```python
__stapel_defers_to_host__ = "billing_grant_credits"  # the canonical command
```

The declaration counts only when that other-named command ships beside it.

Every run states what it compared (`compared N commands from M stapel packages
and K host commands`); with nothing to compare against it says so.

What it cannot see: the alias declaration is trusted (the linter does not
execute the hand-over, the library's tests must); a package neither installed
nor checked out nearby; an app added to `INSTALLED_APPS` by code; collisions
with third-party commands or between two host apps; app order.

A deliberate override says `# noqa: CMD002 - <why>` on the `class Command`
line (or the line importing `Command`). Composed into `stapel-verify`
(surface `python`).

### `stapel-adoption-lint` — honesty gate for stapel-module adoption

```bash
stapel-adoption-lint .                       # lint the project in .
stapel-adoption-lint proj/ --json            # machine output
stapel-adoption-lint proj/ --strict          # warnings become errors
stapel-adoption-lint proj/ --workspace ~/ws  # extra root for sibling module repos
```

Catches modules "adopted" on paper but not in fact (a dependency without a
mount, a route re-implemented over one the module ships, a done migration off
`main`). ADO001 (error) a module installed (`requirements`/`INSTALLED_APPS`)
and shipping a urlconf but not mounted in ROOT_URLCONF — declare intentional
headless use with `# stapel: headless <mod>`; library-only modules are exempt.
ADO002 (error) a project-owned urlpattern whose route (params normalized, so
`<int:pk>` ≡ `{id}`) duplicates a path in an installed module's
`docs/schema.json`. ADO003 (warning) `STAPEL-MIGRATION.md` records done work
but the branch is not `main`/`master` nor merged into it. ADO004 (warning) a
`requirements` pin never imported anywhere (dead pin, e.g. `PyJWT`→`jwt`);
stapel modules, settings-configured packages, and an entry-point-only
runtime/tooling allowlist are exempt. ADO005 (error) an installed **gdpr data
owner** (a library shipping `schemas/consumes/gdpr.erasure.requested.json`)
that cannot answer an erasure: no `consume_actions` process in the service's
deploy (`docker-compose*.yml`, or the `<svc>.yml` fragment next to
`services.conf`), or the owner name the library declares in its
`erasure.py`/`gdpr.py` (`OWNER`/`GDPR_OWNER` — `stapel-cdn` answers to
`media`, `stapel-profiles` to `profile`) missing from
`STAPEL_GDPR["DATA_OWNERS"]` on the gdpr host, or listed there without the
subject types the library claims. Both halves skip with a stderr note when
their input is not discoverable.

### `stapel-surface-lint` — pre-merge gate against reinventing what the fleet ships

```bash
stapel-surface-lint .                        # lint the project in .
stapel-surface-lint proj/ --json             # machine output
stapel-surface-lint proj/ --workspace ~/ws   # extra root for sibling module repos
stapel-surface-lint proj/ --no-installed     # workspace checkouts only
```

Reads the `surface` section of every `capabilities.json` the environment and the
workspace expose (installed distributions first — the index is a function of the
lockfile) and fails the branch that rebuilds one of its entries. SUR001 (error) a
`BasePermission` subclass declared under a name an installed module already
publishes as a `permission_class` — matched on the published name, so a
product's own domain permissions stay quiet. SUR002 (error) a symbol listed in
`instead_of` sits in `permission_classes` while its published replacement is used
nowhere in the project; one finding per displaced symbol, never per call site.
SUR003 (error) a `gate_function` imported and never mentioned again — re-export
hubs, `__all__`, `TYPE_CHECKING` and any value reference are cleared first.
SUR004 (error) a `capability_field` with `consumer: frontend` that the `-react`
package reads nowhere outside its generated OpenAPI types; reported only to the
publishing module and to the consuming package. Composed into `stapel-verify`.
Silent, with a note, in an environment whose installed modules ship no
`docs/capabilities.json` yet.

Suppress SUR001-SUR003 with `# noqa: SUR00N` on the reported line, the shared
grammar (below) — a bare `# noqa` suppresses all of them. SUR004 reports
against the consuming package's `package.json`, which has no comment token to
put a noqa in; record that decision as a test pinning the choice instead.
Until 0.64.0 this linter read no noqa comment at all: a client fleet's
host carried `# noqa: SUR002` on a `permission_classes` line for two years,
and the marker suppressed nothing.

### `stapel-exposure-lint` — a private name must not reach a public repository

```bash
stapel-exposure-lint .                       # the working tree
stapel-exposure-lint . --commits             # ... and the messages of unpushed commits
stapel-exposure-lint --strict --pushed SHA [--remote SHA] [--ref NAME]   # what a pre-push hook runs
stapel-exposure-lint . --local-detail        # show the matched line; refused in CI
stapel-exposure-lint --selftest ~/.stapel/exposure-selftest              # is the list complete?
```

The names are private too, so the list is outside every repository:
`$STAPEL_PRIVATE_NAMES_FILE` or `~/.stapel/private-names`, one name per line.
`#` starts a comment and `!token` is an exception for that whole token. The parts
of an exception may be joined by `.`, `_`, `-` or nothing; a space or other
punctuation is excused only where the exception itself has it.
`$STAPEL_PRIVATE_NAMES_EXTRA_FILE` may add a second list with spelling variants.

| Code | Found |
|---|---|
| EXP000 | the list has no usable names, so nothing was checked |
| EXP001 | a name in a file, or in a file's name or path |
| EXP002 | a name in a commit message, or in the message of a pushed tag |
| EXP003 | (`--strict`) the directory is not recognised as a project |
| EXP004 | a name in the name of a branch or tag being pushed |

**Caught:** any case; separators inside the name (space, hyphen, underscore, dot,
line break); accents; full-width letters; zero-width characters; Latin, Cyrillic
and Greek look-alikes in either direction; `\uXXXX`, URL and HTML escapes. A match
written wholly in another alphabet counts only without separators the entry lacks:
otherwise ordinary prose ("no team") spells names of the other alphabet.

**Not caught:**

- transliterations and two-word names written differently, unless that spelling
  is listed; digits for letters; small capitals and other exotic look-alike
  alphabets (Armenian, Cherokee, phonetic letters);
- a name written wholly in letters of another alphabet and also split by a
  separator the listed form does not have; list that spelling if it matters;
- a one-word name both glued to a preceding word and broken by a separator; a name
  with HTML tags inside it;
- `\xNN`, `\UXXXXXXXX`, `\u{…}` and octal escapes, JSON surrogate pairs, CSS
  escapes, quoted-printable, double URL-encoding, base64, punycode domains;
- UTF-16 text without a byte order mark (its NUL bytes make it a binary file);
- commit author names; the message of a tag inside another tag; git notes, unless
  `--strict` refuses their tree as unrecognised; files that a pushed commit adds
  and a later one in the same push removes; commits already on another remote.

**Skipped:** the content of binary files (by suffix, or a NUL byte in the first
8192 bytes) and of vendored directories (`node_modules`, `dist`, ...). Their
number is in the summary line and committed ones are still checked by name.
There is no size limit: large files are read whole. A symbolic link is not
followed; its name and target are checked. What cannot be read is exit 2 with
`--strict`, `--require-names`, `--commits` and in CI. In a public project `--pushed`
and `--commits` are also exit 2 when git is missing, refuses the repository or
cannot read an object, and so is `--commits` outside a repository; in any other
repository those modes are exit 2 when git cannot say where it pushes.

**Which projects are checked.** A repository with any remote that fetches from
or pushes to the `usestapel` organisation is public, whatever its files say. For a
private repository mirrored into the organisation run
`git config --local stapel.visibility private` in the clone: its files decide
again, every run says so, and CI ignores the key. Otherwise
`.stapel-visibility`, `pyproject.toml`, `package.json` or the Gradle settings
decide, and a private project is "not applicable".

**Output.** A finding never shows the name or the line, because logs are public.
It gives the path and line, the kind of object, and the first 8 hex digits of the
SHA-256 of the list entry. A path or ref that holds a name is printed as a hash.
The entry hash confirms a guess, so do not post it either. In CI the output is
one verdict line with counts.

**Branch and tag names.** A hook does not pass them, so for a new ref every local
branch and tag at the pushed commit is checked. `--ref` names the pushed refs
instead, and is needed to see a remote name that differs from the local one.

**Without the list** `--pushed`, `--commits`, `--strict` and any CI run fail. In a
project classified as private (no remote of the `usestapel` organisation),
`--pushed` and `--commits` alone pass with a banner: the names belong there. A
contributor who does not have it sets
`STAPEL_EXPOSURE_LINT_NO_LIST=contributor`, which lets the two hook modes pass with
a banner. It is ignored when a list exists or `$STAPEL_PRIVATE_NAMES_FILE` is set,
in CI, with `--require-names`, and when any remote pushes to the `usestapel`
organisation: push from a fork, and give a remote you only fetch from another push
URL (`git remote set-url --push upstream no-push`). The generated pre-push hook
refuses the push when the command is not on `PATH`; hooks written before 0.92.4
skip the check then.

**`--selftest FILE`** proves the list sees what is known to exist. Each line of
FILE is a file, a directory, an archive (`.whl`, `.zip`, `.tar.gz`, `.tgz`), or a
release in a sibling checkout (`stapel-thing@1.2.3`, `@stapel/thing-react@0.4.0`;
siblings are looked for in `$SIBLING_ROOT`). The run fails if one of them is not
flagged, cannot be read, or if there are none. FILE tells where the names are:
keep it next to the list and never commit it. `tests/fixtures/exposure_selftest/`
has an example with invented names.

### `stapel-image-lint` — a service must inherit its base layer, not rebuild it

```bash
stapel-image-lint <repo>            # warnings do not fail
stapel-image-lint <repo> --strict   # for a fleet that HAS migrated
stapel-image-lint <repo> --json
```

Measured across two client fleets on 2026-09-13: **17 service Dockerfiles, 17
copies of the same base layer.** Each started from a bare upstream image, ran
its own `apt-get install`, and resolved the same Python closure — Django, DRF,
drf-spectacular, psycopg's bundled libpq, confluent-kafka's librdkafka,
cryptography — from PyPI, on machines that were serving requests at the time.
One fleet's own build script records the unit cost in passing: *"three minutes
into a pip layer"*.

[`stapel-images`](https://gitlab.com/stapel-studio/stapel-images) builds those
layers once, on CI, and publishes `python-base` / `media-base` / `ml-base` /
`node-build`. This linter keeps a service from drifting back off them — and,
more usefully, catches a service that is on a stapel base but the **wrong**
one, which otherwise surfaces as a missing `ffmpeg` in a worker at 3am rather
than at build time.

| rule | level | what it says |
|---|---|---|
| IMG001 | warning | the final-stage `FROM` is not a stapel base image |
| IMG002 | **error** | on a stapel base, but one that cannot satisfy what the requirements declare |
| IMG003 | warning | a stapel base pinned by its moving major tag (or none) instead of an immutable `<YYYYMMDD>-<sha>` tag or a `@sha256:` digest |
| IMG004 | warning | the service declares a Django or Python major **older** than the base image ships — the cap does not fail the build, it downgrades the framework inside the image |

**IMG001 is a warning on purpose, and temporarily.** On the day it shipped all
17 fleet services tripped it, because the migration is planned and has not run
(stapel-images/MIGRATION.md — one fleet had a demo running and the other had
just come back from an outage). A rule that turns both fleets' pre-commit red
before the work it asks for is possible is a rule people learn to skim past,
which is strictly worse than no rule; same reasoning as DOC001's warning level
while its sweep runs. `--strict` is how a fleet that HAS migrated keeps it
closed early. **IMG002 is an error from day one** and was always safe to be: it
only looks at Dockerfiles already pointing at `stapel-images`, so it cannot
fire on a project that has not migrated.

What a service needs is inferred from the requirements file its Dockerfile
installs (`stapel-recordings`, `stapel-cdn[…images…]`, `stapel-video`,
`pyvips` ⇒ media; `torch`, `onnxruntime`, `pyannote.audio`, `transformers` ⇒
ml), or declared, which wins:

```toml
# stapel-service.toml, beside the Dockerfile
[image]
base = "media-base"
```

Only the **final** stage is graded — a builder stage on a bare upstream image
is the supported pattern for an sdist-only dependency, not a violation — and
`FROM <earlier stage>` is followed back to the image it rests on, with `ARG`
defaults substituted. An `ARG` with no default resolves to nothing and is
reported as unresolvable rather than guessed at. Scope is read off what the
Dockerfile *does* (`pip install`, a requirements `COPY`, a gunicorn/uvicorn
`CMD`), never off a blocklist of base images: one fleet really does build a
Java geocoder and two node images next to its Django ones, and a linter that
offers `eclipse-temurin:21-jre` a Python base has discredited itself on the
one line a reader will check. Silent by design in a tree with no Dockerfile.

Suppress with `# noqa: IMG001` on the `FROM` line. Full table of images,
contents and sizes: `docs/reference/base-images.md` in the workspace docs.

### `stapel-schema-lint` — `docs/schema.json` is a claim, and the drift gate compares it with itself

```bash
stapel-schema-lint <repo>            # warnings do not fail
stapel-schema-lint <repo> --strict   # for a library that HAS a wire test
stapel-schema-lint <workspace>       # every library under a parent directory
stapel-schema-lint <repo> --json
```

`docs/schema.json` is emitted from the views' `@extend_schema` annotations. An
annotation is a **hand-written statement** about what a method returns, and
drf-spectacular has no way to check it against the method body — it copies the
claim into the document. Every library's `tests/test_contract.py` then compares
the committed document against a **fresh emission of the same annotations**,
which proves the file is not stale and nothing else: both sides come from the
claim.

`stapel-alerts` 0.2.0 is the worked example. `GET /alerts/api/v1/issues`
carried `responses=IssueSerializer(many=True)` — declared `Issue[]` — while the
body built `{"count": …, "offset": …, "limit": …, "results": …}` and returned
it. The drift gate was green for the whole life of the release. The frontend
pair generated a typed client from the document, read `response[0]`, and
rendered `undefined` — the defect was found by a person looking at a screen,
the most expensive place in the estate to find one. The fix's
`tests/test_contract_wire.py` is the gate the generator cannot be: it reads the
**committed** document, enumerates every operation declaring a JSON response,
performs each one against a real client, and validates the body it gets back
against the schema it was promised.

| rule | level | what it says |
|---|---|---|
| SCH001 | warning | the library publishes 2xx `application/json` bodies and **no wire test proves any of them** |
| SCH002 | **error** | a test issues client requests and validates bodies with `jsonschema`, but from a hand-picked endpoint list instead of the committed document |
| SCH003 | **error** | a method declares an **array** 2xx response (`responses=X(many=True)`) and returns an **object** it builds by hand |

A wire test is recognised by **behaviour, never by filename** — a file called
`test_contract_wire.py` that asserts `2 + 2 == 4` is not one, and a proof
written inside `tests/test_api.py` is. Four AST signals, all required: it reads
a path whose basename is `schema.json`; it subscripts the loaded document by
`"paths"`; it calls `client.get`/`.post`/… (or `getattr(client, method)`); and
it validates a **received body** (`response.json()`, `response.data`, or a name
assigned one) with `jsonschema`. The last condition is what keeps the rule
honest: half the fleet validates event-bus payloads against `docs/events/*.json`
in a module that also drives a client, and reading that as "the wire is proven"
would report a gate nobody wrote.

**SCH001 is a warning on purpose, and temporarily.** On the day it shipped, 25
of the 26 libraries that commit a schema tripped it — only `stapel-alerts`,
which wrote its wire test the day the defect was found, is clean. A rule that
turns the whole fleet red on the day it lands is a rule people learn to skim
past, which is strictly worse than no rule; same reasoning as IMG001 and
DOC001. `--strict` is how a library that HAS written its wire test keeps the
gate closed before the default flips. **SCH002 and SCH003 are errors from day
one** and are safe to be: SCH002 can only fire on a library that already wrote
such a test, and SCH003 is a contradiction at the level of *type* — an array is
not an object, whatever is inside either of them, so it needs no knowledge of
the serializer's fields, no emission and no running application.

What it deliberately does **not** catch: a declared *object* whose fields are
wrong (that needs the application, and is what SCH001 demands a test for); a
body assembled anywhere but a dict literal in the same function (following
values across functions turns a decidable check into a guess); and the
*coverage* of an existing wire test — SCH001/SCH002 grade the shape of the
proof, never how many rows it walks. A view declaring a `pagination_class` is
exempt from SCH003, and has to be: drf-spectacular wraps a `many=True` response
in that paginator's envelope before it reaches the document, so the annotation
declares `PaginatedXList`, an object, and the hand-assembled envelope in the
body is the matching body (`stapel-workspaces`' audit endpoint is exactly this,
and is correct).

A **library** is a directory containing `docs/schema.json`, so the same command
works in a library's pre-commit and over a whole workspace. Silent, with a
note, in a tree that commits no schema at all. Suppress a deliberate SCH003
with `# noqa: SCH003` on the `@extend_schema` decorator. Composed into
`stapel-verify` on the `python` surface.

### `stapel-bounds-lint` — untrusted text into a bounded column, and Postgres does not truncate

```bash
stapel-bounds-lint <repo>              # warnings do not fail
stapel-bounds-lint <repo> --strict     # BND003 included in the verdict
stapel-bounds-lint <workspace>         # every library under a parent directory
stapel-bounds-lint <repo> --json
stapel-bounds-lint <repo> --fitter shorten_for_column   # a project's own bound
```

Django validates `max_length` in **forms**, never on a write. `.objects.create()`
hands the string to Postgres, which raises `StringDataRightTruncation` rather
than truncating: the transaction rolls back and the endpoint answers 500. So a
column bound declared in a model is not a bound enforced on the path that writes
it, and every string arriving from another process — an exception message, a
stack frame, a filename, a field of a JSON body — has a length nobody promised.

On 2026-09-15 a client's alert store answered 500 on **every** report for twenty
minutes, eight of them, because a payload title longer than 255 characters
reached `title = models.CharField(max_length=255)`. The reports that were lost
were reports *about* defects. The repair is `stapel-alerts/bounds.py`, and this
linter checks the rule that module states: **no value from a payload reaches a
bounded column unbounded, and the bound is read off the field itself.** The
field table here is parsed out of each app's `models.py` (and any `models/`
package) for the same reason `bounds.py` reads `max_length_of`: a limit typed a
second time makes the next `max_length` change a silent data-loss bug.

| rule | level | what it says |
|---|---|---|
| BND001 | **error** | a payload dict is **splatted** into a model with bounded columns (`Model(**d)`, `.create(**d)`, `defaults=d`) — every key lands in a column and no field name is even visible in the source |
| BND002 | **error** | a payload subscript is assigned straight to a `max_length` field (`title=payload["title"]`, `service=data.get("service", "")`, `obj.culprit = request.data["culprit"]`) with no fitter, slice or cast in between |
| BND003 | warning | a `max_length` field is given a **call result** (or a string built from one) that nothing proves fits — the inverse burden, and the only rule of the three that reaches the frame the incident lived in |

The remedy the message names depends on the column: `bounds.fit` for prose, and
`bounds.choice_or_default` for a `choices` field, because a level that is not a
level is not a *long* value, it is a *wrong* one, and `"warninggggg"[:16]` is
not a level either.

**BND003 does not require a payload to be visible in the same frame, and that
was measured before it was chosen.** The incident's write lived in a service
function the view called with the payload already unpacked into ordinary `str`
parameters — `title=norm.title_for(trace, message=message)` — where no taint
analysis has anything left to see. Conditioning the rule on "a payload source in
scope" gives 5 findings across 23 libraries instead of 39 and is silent on the
defect it was built for. The positive/negative control is in the suite: the
pre-fix `record()` reports, the repaired one does not. `--payload-in-frame`
restores the conditioned reading for a project that wants it.

What BND003 never reports: a bare name (`create(name=name)` is most of the
fleet); a literal, or anything that folds to one that fits (`"a" * 64`); a
dotted chain (`Level.ERROR`, `settings.SERVICE`); a digest-shaped call; a
same-named field read (`title=series.title` — a column cannot overflow the
column it came out of); an f-string whose pieces are all safe; and **anything
in a test module** — a suite's fabricated `file_hash="a" * 64` is not untrusted
text, and those were 140 of the rule's first 196 findings.

What none of the three can catch, stated plainly: taint does not cross a
function boundary (BND001/BND002 stop at one, which is why BND003 puts the
burden on the write instead of guessing); a payload arriving under a name this
module does not know (a Kafka message, a Celery argument called `msg`, an LLM
response); `**kwargs` that is not *named* like a payload (`def make(**kwargs)`
is a factory, `def ingest(**payload)` is a door); whether a bound is the RIGHT
bound (`value[:64]` into a `max_length=32` column passes and still fails); and a
DRF serializer that already enforced the limit. That last family splits both
ways in the fleet and the rule assumes neither: `stapel-recordings` validates
`title` with `CharField(max_length=500)` into a 500 column (false today, and
fragile — the limit is typed twice), while `stapel-categories`'
`CategoryCommandSerializer` is a plain `Serializer` whose `name`/`slug` are
`CharField()` with **no** `max_length` over 255-char columns, so an over-long
name passes validation and 500s the write. An automatic "it came through a
serializer, it is fine" would hide the second to quieten the first; the answer
to a false one is a `# noqa: BND002` naming the serializer that bounds it.

A **library** is a distribution root that declares models, so the same command
works in a library's pre-commit and over a whole workspace; `migrations/` is
skipped because it describes history, not the current model. Silent, with a
note, in a tree with no models. Suppress with `# noqa: BND001` (etc.) on the
call or assignment line. Composed into `stapel-verify` on the `python` surface.

### The shared `# noqa` grammar, and `stapel-escape-lint` — is this escape doing anything?

Every linter above that reads a `# noqa` comment (R/AUTHZ/SIB/CFG/MIG/SWAP/DOC/
URL/SUR/NGX/EADDR/FED/SH — see each section's own "Suppress with" line) parses
the SAME grammar now, from one module (`stapel_tools.escape`): `# noqa` alone
is a blanket suppression; `# noqa: RULE[, RULE ...]` names one or more rule
ids, comma- or semicolon-separated, case-insensitive, and a written reason
after the first rule id of a chunk is read fine
(`# noqa: AUTHZ001 - storefront login, not an admin view`). A handful of
linters carry a SECOND, family-specific escape on top of this one —
`# stapel: strict-authenticator` (AUTHZ007), `# stapel: env-address-ok`
(env-address-lint), CFG007's rule that only a NAMED noqa counts, never a
blanket one — and those are untouched: this is only the common grammar
underneath.

```bash
stapel-escape-lint .              # ESC001 only (no arsenal to cross-check against)
stapel-escape-lint . --json       # machine output
```

Before 0.64.0 that shared grammar did not exist: every linter that read noqa
carried its own copy of the same dozen lines, and `stapel-surface-lint` (SUR)
read no noqa comment AT ALL — so a marker naming a SUR rule was silently
inert, and looked exactly like one that worked. A client fleet's host
(`svc-agent`) carried `# noqa: SUR002` for two years on that shape.

| rule | level | what it holds |
|---|---|---|
| ESC001 | error | a `# noqa: <RULE>` names a rule id no linter in this stapel-tools version knows at all (typo, retired rule, or a foreign code like ruff's own `F401` — never touched, since this only looks at markers already shaped like a stapel rule id), OR names a rule id a linter DOES know but never reads a noqa marker on that construct at all (most of ADO/API/IDX/PO/EXP, plus specific non-noqa rules inside otherwise-noqa-aware families — CFG002-CFG005, MIG001-MIG003/MIG005, SIB006, SUR004). Either way: this marker suppresses nothing |
| ESC002 | warning | a `# noqa: <RULE>` names a rule that IS noqa-aware, but the rule did not fire on that exact line this run — checked by re-running the composed arsenal with the shared grammar disabled and diffing against the markers found. Either the code no longer trips the rule (drop the marker) or the marker sits on the wrong line (it never suppressed what its author thinks it does) |

`stapel_tools.escape.RULE_REGISTRY` is the table both rules read: every rule
id this version ships, which linter owns it, and whether that linter's own
code actually reads a noqa marker there. ESC002 needs the REST of the
composed arsenal's raw (pre-suppression) findings, so it only runs the full
check inside `stapel-verify` — composed there LAST, since it closes over
every other composed linter's callable; the standalone CLI above runs ESC001
only and says so in a note.

### `stapel-swap-lint` — the anti-lock-in indirection gate

```bash
stapel-swap-lint .            # lint the project in .
stapel-swap-lint proj/ --json # machine output
```

SWAP001 (error) a direct import — or instantiation — of a class registered as
the `default=` of a `get_model()` / `get_presenter()` call somewhere in the
tree: one stray import silently defeats a host's config-swap for that call
site, with no error, just an override that never takes effect. SWAP002 (error)
a `views.py` filling in a DTO imported from a sibling `dto.py` by hand instead
of going through a presenter.

SWAP003 (error) **a hardcoded dotted path into another top-level package,
resolved at runtime** — `import_string("other_pkg.validators.validate")`,
`importlib.import_module("other_pkg.thing")`, `apps.get_model("other_app",
"Model")`, `apps.is_installed("other_app")`, `find_spec("other_pkg")`,
`getattr(other_pkg_module, "symbol")`. Prototype: `stapel-workspaces 0.19.0`,
which asked Django's app registry whether `stapel_profiles` ran in this
process and then resolved `stapel_profiles.validators.validate_display_name`
by string. It worked in a monolith and answered a permanent 503 in a split
deployment, because **a symbol resolution has no remote form**.

The line the rule draws — and the reason it does not outlaw the fleet's own
extension mechanism — is *where the value comes from*, decided at the call
site with no index and no configuration:

| shape | verdict |
| --- | --- |
| `import_string(settings.STAPEL_RECORDINGS["STORAGE"])` | silent — the host chose it |
| `import_string(getattr(settings, "NORMALIZER", DEFAULT))` | silent — a declared extension point |
| `get_model(KEY, default="ourpkg.models.Thing")` | silent — a swap seam waiting to be overridden |
| `import_string("ourpkg.validators.validate")` | silent — your own overridable entity |
| `apps.is_installed("django.contrib.admin")` | silent — a question about the host's config |
| `find_spec("pyvips")` with `pyvips` in an extra | silent — declared, pinned, installed with you |
| `import_string("other_pkg.validators.validate")` | **error** — nobody chose it but the author |

"Ours" is derived, never configured: every top-level package in the tree,
every `AppConfig` label, the `pyproject.toml` distribution name, everything
the manifest pins (`[project.dependencies]`, any extra, any
`requirements*.txt`), the standard library, and `django`. There is no
allowlist to add yourself to. `tests/`, `test_*.py`, `migrations/` and
`.vendor/` are out of scope; a dotted path inside a code template or a
settings assignment is data, not resolution, and is never seen. Suppress a
deliberate exception with `# noqa: SWAP003`. Composed into `stapel-verify`.

SWAP004 (error) **a vendor SDK imported outside the fleet library that owns
the integration** — today `livekit` outside `stapel_video`. Prototype: a
product carrying its own copy of the LiveKit provider next to the library's.
It was not a bad copy; it was *ahead* of the library on two capabilities, and
that is the mechanism — a fork of a provider layer never starts as a fork, it
starts as one call the library did not have yet, added where the engineer was
standing. Every capability added there is one no other consumer gets, and the
day the library fixes something the product with the fork cannot receive the
fix at all.

Not a dependency ban: depend on the SDK, run it in a worker, whatever. What
you may not do is *import* it, because that is the one act that puts a
provider call in product code. The fix is always the same: add the capability
to the library's provider contract and call it through the seam. The
owner table (`_VENDOR_SDK_OWNERS`) is explicit and tiny — a row is added the
day a library ships the capability for the whole fleet, not before. Suppress
with `# noqa: SWAP004`.

Measured across the fleet on release: 34 raw hits, 3 after triage.

### `stapel-makemessages` / `stapel-po-lint` / `stapel-po-prune` — the gettext seam

```bash
make messages                  # extract + gate (the command to reach for)
stapel-po-lint .               # the gate alone — CI, pre-commit
stapel-po-prune . --sample 20  # product-side dry run; --apply to rewrite
```

`makemessages` is what everybody reaches for the moment they add a translatable
string, and run bare it demotes every entry whose source it could not find.
gettext skips both demotions: **obsolete** (`#~`, parked at the end of the file)
and **fuzzy** (left among the live entries, still carrying a translation, still
looking translated). Fuzzy is the dangerous one — a `python-format` →
`python-brace-format` flag flip produces it with no edit to the msgid at all —
and a suite that asserts almost no strings stays green while the product
reverts to its source language.

`stapel-makemessages` runs the extraction with the ignores Django does not
apply itself, runs the gate on the result, and **restores the catalogues
byte-for-byte if anything was demoted**. `--accept-losses` keeps the result
when the demotion is the point.

`stapel-po-lint` is the gate on its own, and is composed into `stapel-verify`:

| rule | level | what |
| --- | --- | --- |
| PO001 | error | fuzzy entry — gettext skips it, the file still shows a translation |
| PO002 | error | obsolete (`#~`) entry — its translation is switched off |
| PO003 | warning | empty `msgstr` — ships the source language |
| PO004 | warning | unowned entry — no `#:` reference resolves to a file in this tree |

`--max-fuzzy N` / `--max-obsolete N` let a known count stand during a sweep, so
the gate still fails when the count *rises*.

PO004 states the rule as a rule: **a catalogue is a projection of its own
sources; it is never a place to park somebody else's strings.** It applies only
to catalogues that are projections — at least one `#:` reference resolving to a
real file — so a hand-authored library catalogue whose `#:` slot holds
translation keys (`#: notification.otp_code.subject`) is never judged on
ownership. PO001/PO002 apply to every catalogue.

`stapel-po-prune` is the product-side fixer. It asks `makemessages` — run in a
scratch copy — what the tree actually contains, then sorts every entry:

* `sourced` — the extraction found it. Kept.
* `shadow` — the extraction found it, but an installed package owns the same
  msgid; it survives only because something in the tree quotes the literal.
* `foreign` — the extraction did not find it and a library owns it.
* `dead` — nobody owns it. **Removed** on `--apply`.

`foreign` and `shadow` are never deleted blindly — deleting them hands the
string back to the library default. They are reported with the override
rewritten into the owning library's own seam (for stapel-notifications,
`STAPEL_NOTIFICATIONS["TEXT"]`, keyed by translation key, read out of the
library's catalogue and key registry), and removed only with
`--relocate-applied`.

Dry run is the default and it proves idempotence rather than claiming it:
it applies to a scratch copy, classifies again, and reports what a second
apply would remove.

### `stapel-llms-txt` — generate the module's own `docs/llms.txt`

```bash
stapel-llms-txt .                       # emit <repo>/docs/llms.txt
stapel-llms-txt . --check               # drift gate (nonzero exit, no write)
stapel-llms-txt . --out /tmp/x          # render a checkout you must not write to
stapel-llms-txt . --budget 8000         # raise the ceiling DELIBERATELY
stapel-llms-txt . --skip-missing        # a repo with no contract is a loud no-op
```

The fifth per-module contract artifact, next to
`docs/{schema,flows,errors,capabilities}.json` and under the same discipline:
emitted by `make contract`, gated by `make contract-check`, committed, shipped
in the wheel. It renders the module's surface slice for an agent's context —
header + `provides`, then **Configuration axes** (key, kind, default, business
label, gated operations and the OR-composed co-gates), **Usage surface** (the
main section: `name — path`, `instead of`, `consumer`, the curated intent),
**Extension points**, **Fits with**, then the compact `METHOD /path —
operationId` catalog grouped by tag with the mount prefix factored out, the
error codes one line each (`code [status] remediation {slots}` — localized
prose stays in `errors.<lang>.md`), and the flow index. Sections whose source
document is absent do not appear at all, so `stapel-core` — no OpenAPI, no
axes — renders as surface + seams.

Three properties, copied from the frontend's `scripts/gen-manifest.mjs` rather
than reinvented:

- **deterministic** — every list has an explicit sort key, nothing carries a
  timestamp or an absolute path, so the drift gate compares bytes without
  false reds;
- **hard token budget** — 4000 by default, the frontend's `LLMS_TOKEN_BUDGET`.
  Over budget **fails** with a per-section cost breakdown and writes *nothing*;
  it never truncates, because a cut context file is indistinguishable from a
  complete one at the point of use. The reported trim order is `surface → axes
  → extension_points`; `--budget N` in the module's Makefile is the deliberate
  alternative;
- **loud when there is nothing to say** — a module with no
  `docs/capabilities.json` is an error naming the module, never an empty
  `llms.txt`. An empty context file answers "does the fleet have a mechanism
  for X?" with a confident no.

Per-module wiring is two lines:

```make
contract:       python3 -m stapel_tools.llms_txt .
contract-check: python3 -m stapel_tools.llms_txt . --check
```

### `stapel-release-manifest` — build the open `release.json` manifest

```bash
stapel-release-manifest . --release r4 --git-sha $(git rev-parse HEAD) \
    --image app=registry/tenant/proj/app:r4 --out release.json
```

Describes one gated build (release-management.md §1): per-app migration
watermarks (max migration *file* at the sha — the artifact, not a DB),
`reversible_floor` per app, `contracts` (stapel-* version pins),
`config_digest` over the `STAPEL_<MOD>` settings blocks, and gate results
(`migration_lint` computed via the shared analyzer; `prodguard`/
`handover_scan` recorded from `--gate name=pass|fail`). Output is
byte-deterministic (sorted keys; `--created-at`/`SOURCE_DATE_EPOCH`).
The platform bake step calls this during image build and bakes the file
into the image at `/app/release.json`.

### `stapel-hooks` — the git hooks, and the fact that they are installed

```bash
stapel-hooks install          # point core.hooksPath at .githooks, verify it took
stapel-hooks doctor           # non-zero when the hooks are NOT active, or are stale
```

The hooks are the easy half. The weak spot is installation: `core.hooksPath`
lives in `.git/config`, which is **per clone and not versioned**, so a repo
that carries `.githooks/pre-push` still has no hooks in a fresh clone until
somebody runs one command — and an inactive hook is indistinguishable from a
passing one.

`doctor` closes that. It fails when `core.hooksPath` is not the repo's
`.githooks`, when the hook is missing or not executable, and when the
installed hook's version marker (`# stapel-hooks: pre-push v1`) is older than
the template this release ships — which is how a hand-maintained variant in a
consumer repo can still be told apart from one that has drifted. Wire it into
whatever a developer already runs (`make check` here) so an unhooked clone
announces itself.

**The pre-push gate it installs** refuses to push a BRANCH that does not
contain the default branch. It reads git's ref list from stdin, skips tags,
deletions and pushes to the default branch itself, fetches
`<remote>/<default>` under a hard 20 s watchdog (no coreutils `timeout`, which
exists on neither stock macOS nor Git for Windows), and demands
`git merge-base --is-ancestor`. A stale branch is refused with how many
commits it is behind and the three commands that fix it. It fails closed when
the fetch fails — unverified freshness is not a pass — and there is no
environment-variable escape hatch. The stage is POSIX sh so it runs under Git
for Windows' `sh`; `.gitattributes` pins the hooks to LF, because a CRLF
checkout makes a hook "not found" and therefore silently absent.

Why a gate at all: a branch cut from a base hundreds of commits old reverts
everything that landed in between the moment it is merged, and the merge
looks clean. The push is the last point where the person who knows both sides
is still present to resolve it.

**And why a server-side backstop is not optional.** Measured on a real clone
while rolling this out: check out a base that predates the hook's own commit
and the hook file is gone from the working tree with it — `.githooks/pre-push`
is versioned content, so an old branch simply does not have it, and the push
that most needs the gate is the one running without it. `core.hooksPath` has
the same shape of hole (per clone, unversioned). A client-side hook is
therefore a convenience that tells the truth early; the rule itself has to
live where nobody can check it out: a merge-request job that runs
`git merge-base --is-ancestor origin/<default> HEAD`.

### `stapel-disk` — build/disk lifecycle: preflight guard, tiered reclaim, ephemeral reaper

```bash
stapel-disk guard --min-free-gb 15 --for "make e2e"   # refuse BEFORE the build
stapel-disk doctor                                    # where the space went
stapel-disk reclaim [--images]                        # tier 1 [+ tier 2]
stapel-disk reap [--dry-run] [--owner studio-e2e]     # this run's own garbage
```

A build that runs out of disk does not fail cleanly. It dies mid-layer on an
opaque `ENOSPC`, and it can take the docker daemon's socket with it — after
which every shell tool on the machine fails with an EOF too. Measured on the
fleet's own workstation the night this shipped: 27.9 GB across 187 unreferenced
volumes (131 of them anonymous PGDATA directories orphaned by a test script
that removed its postgres container without `-v`), plus 12.4 GB of
unreferenced images.

**`guard`** is the preflight: put it in front of every target that builds an
image or starts a sandbox. Below the threshold it refuses with the free space,
the threshold, the shortfall and the exact reclaim command; above it, it is
silent and cheap. Threshold: `--min-free-gb`, else `STAPEL_DISK_MIN_FREE_GB`,
else 15 GiB.

**`reclaim`** is tiered:

| tier | what | how |
| --- | --- | --- |
| 1 | build cache, dangling images, stopped containers | always, safe to automate |
| 2 | unreferenced images | `--images`, opt-in |
| — | **volumes** | **refused, at every tier** |

The volume refusal is a hard rule in the tool, not a convention: a project's
repositories, its databases and its snapshots live in named volumes, and
`docker system prune --volumes` cannot tell them from build garbage. Passing
`--volumes` exits 2 and prints why. No argv this command emits can delete a
volume.

**`reap`** is the other half — the thing that creates throwaway resources must
own their death. It removes only resources that *identify themselves* as
ephemeral: the `stapel.ephemeral=true` label (the contract, stamped at
creation) or an explicit name pattern (`studio-vol-e2e-*` and friends — the
fallback for resources created before the label existed). A pattern must carry
at least four literal characters before its first wildcard, so `--pattern '*'`
is refused rather than obeyed. `--dry-run` lists matches and the count of
resources inspected and left untouched.

Wire it into a Makefile so the whole lifecycle is one target's business:

```make
e2e: disk-guard
	@set -e; trap 'stapel-disk reap --quiet' EXIT INT TERM; \
		docker compose up -d && ./run-the-suite.sh
```

The `trap` is the point: a crashed run is exactly the run that leaks, so the
reaper has to fire on failure as well as success. Generated projects inherit
`disk-guard` / `disk-doctor` targets from the scaffold.

### `stapel-fixture-lint` — the catalogue/vocabulary fixture contract

A catalogue importer turns some external classified's schema into two kinds of
file, which `manage.py load_catalog` and `manage.py load_vocabulary` apply:

```
<out>/catalog/features.json      root FeatureDefs — stapel-categories catalog_fixtures format
<out>/catalog/categories.json    the tree, parent_slug edges, per-category feature lists
<out>/vocabularies/<slug>.json   levels + terms + edges, for load_vocabulary
```

The importers themselves are specific to their source and belong to whoever
owns that source. What is here is the part every one of them shares:
`stapel_tools.catalog_fixtures` — the deterministic slug/term-code/dedup rules,
the byte-stable writer, the shipped `vocabulary-fixture.schema.json`, and the
gate over what was emitted.

```bash
stapel-fixture-lint out/                 # out/{vocabularies,catalog}/*.json
stapel-fixture-lint out/vocabularies     # or one half
stapel-fixture-lint one-fixture.json     # or one file
stapel-fixture-lint out/ --json
```

Django-free: no settings module, no database, no network. A fixture is checked
as a file, hours or weeks before anything tries to load it — which is the point,
because the alternative is the loader rejecting a 25 MB file on the stand at
term 26 420.

| Rule | What it catches |
|---|---|
| `VOC001` | not JSON, or not the vocabulary-fixture schema (through `jsonschema`, when installed; the checks below run either way) |
| `VOC002` | two terms of one level share a code |
| `VOC003` | a level's `parent` is not a level declared before it |
| `VOC004` | terms are not in canonical `(level index, code)` order |
| `VOC005` | an edge names a term the fixture does not declare |
| `VOC006` | an edge joins two levels that are not a declared parent/child pair |
| `VOC007` | edges unsorted, or one repeated |
| `VOC008` | the file's bytes are not the canonical rendering of its own content |
| `CAT001` | a catalogue half is not valid JSON or not canonical bytes |

The decisions worth knowing:

- **A term code is an identity, so `VOC002` is an error and not a warning.** It
  is what a facet, a rule and a listing's stored value all address. The
  collision that motivated the rule was three trim levels — `Exclusive`,
  `Exclusive 2` and `Exclusive+` — where the first and third both slugify to
  `exclusive` and a blind `-2` on the third hands `exclusive-2` to two different
  terms. `slug.dedup` reserves every code the data itself claims before it hands
  out a suffix, in either direction; `assert_unique_codes` is the same check as
  a raising call, for an importer that wants to stop during the build rather
  than after writing the file.
- **Byte stability is a contract, not a nicety.** Fixtures are reviewed as code:
  two runs over the same input must produce files a `diff` calls identical,
  otherwise every regeneration is an unreadable churn commit. `VOC004`,
  `VOC007` and `VOC008` are the three ways an emitter breaks it — an order that
  depends on a dict's iteration, an unsorted edge list, and a hand-edited or
  differently-serialised file.
- **A prefix namespaces one source's vocabularies.** `vocabulary_slug` takes
  one, because the slug is the vocabulary's identity in the database and two
  sources both shipping a `brands.xml` must not fight over it. The prefix is
  charged to the caller's stem budget, so it can never push the slug past the
  schema's 64-character cap.
- **The catalogue half's INNER shape is not this gate's business.**
  `stapel-categories`' loader owns that contract and checks it properly;
  `CAT001` is only about the file being parseable and canonical, which is what
  makes it reviewable.

## Project layout

Generated projects follow the mainstream Django community canon so the shape is
familiar to anyone who has used the popular templates.

- **`config/` — the settings/URLs/WSGI package.** Not `core/`. This is the
  convention of [cookiecutter-django](https://github.com/cookiecutter/cookiecutter-django),
  the [HackSoft styleguide](https://github.com/HackSoftware/Django-Styleguide),
  and *Two Scoops of Django* (`ROOT_URLCONF = "config.urls"`). It also avoids
  colliding with the `stapel-core` package name. The monolith and microservices
  presets split it into `config/settings/{base,dev,local,prod}.py`; **minimal**
  keeps a single `config/settings.py` — a deliberate choice for a small,
  no-Docker project (the [falco](https://github.com/falcopackages/falco) / Adam
  Johnson "one settings file until you need more" camp).

- **`apps/` — a regular package holding your Django apps.** Every module lives at
  `apps/<module>` with an `apps/__init__.py`, is listed as
  `INSTALLED_APPS = ["apps.<module>"]`, and sets `AppConfig.name = "apps.<module>"`
  (the full dotted path — see [Django ticket #24801](https://code.djangoproject.com/ticket/24801)).
  This is the [wemake-django-template](https://github.com/wemake-services/wemake-django-template)
  pattern, and it is uniform: the starter module and everything added later by
  `stapel-new-module` share the same import path.

```
myapp/                      # monolith / microservices service (svc-myapp/)
├── config/
│   ├── settings/{base,dev,local,prod}.py
│   ├── urls.py  wsgi.py  asgi.py
├── apps/
│   ├── __init__.py         # regular package (required)
│   └── myapp/              # apps.myapp — INSTALLED_APPS + AppConfig.name
├── tests/                  # outbox/mailtrap integration harness
└── manage.py

myapp/                      # minimal preset (no Docker, SQLite)
├── config/
│   ├── settings.py         # single file (deliberate)
│   ├── urls.py  wsgi.py
├── apps/__init__.py  apps/myapp/
└── manage.py
```

## Available modules

| Module | Description |
|--------|-------------|
| `core` | Core framework (always included) |
| `auth` | Authentication — JWT, OAuth, OTP |
| `billing` | Billing & subscriptions |
| `cdn` | File uploads & CDN |
| `notifications` | Email / push notifications |
| `profiles` | User profiles |
| `translate` | Translations & i18n |
| `workspaces` | Workspaces & multi-tenancy |
| `gdpr` | GDPR — data export & deletion |
