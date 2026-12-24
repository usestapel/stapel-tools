"""``frontend/`` scaffold templates for ``stapel-create-project --type monolith``
(BACKLOG §57 — dev/prod compose + nginx canon, owner directive from the
live-run postmortem).

A minimal, real Vite + React + TypeScript app — not a placeholder. It is
wired into:

  - ``docker-compose.local.yml`` — a plain ``node:22-alpine`` container runs
    ``pnpm install && pnpm dev`` (hot-reload, logs visible); local-nginx
    proxies everything that is not the reserved backend namespace to it.
  - ``docker-compose.yml`` (prod) — a one-shot ``frontend-build`` service
    (this dir's own ``Dockerfile``) builds the app and copies ``dist/`` into
    the ``frontend-dist`` volume; the main nginx serves it as static files
    with an SPA fallback.

Placeholders (``{{KEY}}``), filled by ``create_project._create_monolith``:
  SLUG                  project slug, e.g. "app"
  TITLE                 display name, e.g. "App"
  BACKEND_UPSTREAM_DEFAULT   compose-network default for the backend
                         (e.g. "svc-app:8000") — the *default* baked into
                         vite.config.ts's standalone dev-proxy fallback;
                         the real dev path (nginx-local) reads the same
                         default from docker-compose.local.yml's env, not
                         from this file.

Colour tokens (§68 color-token-matrix, P5): ``THEME_JSON`` is this project's
OWN ``stapel.theme.json`` — the neutral role dictionary (surface*/text*/
border*/brand*/link + success/warning/error/info x {base,-bg,-border,-on}),
seeded with a sensible bluish ``brand`` ramp and standard status colours,
light+dark. It is compiled by ``@stapel/tokens``' OWN published generator —
the ``stapel-tokens`` bin (``npm run gen:tokens`` / ``gen:tokens:check`` in
``PACKAGE_JSON`` below) — never a vendored/forked copy of the engine (the
exact forked-generator failure mode §68 closes; see
``docs/pending/color-token-matrix.md``). Editing ``stapel.theme.json``
(ramps or roles) and re-running the generator is the ONLY way to re-theme —
never hand-edit the generated ``frontend/src/stapel-tokens/`` output.
"""

import json
import re

# The route planner, moved to composition/nav.py; re-exported for callers.
from .composition import nav as _nav
from .composition.nav import (  # noqa: F401  (re-exported names)
    CONTAINER_NAV_ROOTS,
    NavContractError,
    nav_entry_surface,
    nav_wired_pairs,
    parent_roots_needed,
)

# The registry tables these renderers read, as views over the neutral brick
# registry and the React binding (composition/react/registry.py).
from .composition.react.registry import (  # noqa: F401  (re-exported names)
    COMPOSITE_PAGES,
    MONOLITH_CONTAINER_ROOTS,
    NAV_BADGE_SOURCES,
    NAV_ENTRY_MOUNTS,
    NAV_ICON_REGISTRY,
)

PACKAGE_JSON = """\
{
  "name": "{{SLUG}}-frontend",
  "private": true,
  "version": "0.0.0",
  "type": "module",
  "packageManager": "pnpm@{{PNPM_VERSION}}",
  "scripts": {
    "dev": "stapel-tokens --theme ./stapel.theme.json --out ./src/stapel-tokens --targets core && vite",
    "build": "stapel-tokens --theme ./stapel.theme.json --out ./src/stapel-tokens --targets core && tsc -b && vite build",
    "preview": "vite preview",
    "lint": "eslint . --max-warnings=0",
    "test": "vitest run --passWithNoTests",
    "gen:tokens": "stapel-tokens --theme ./stapel.theme.json --out ./src/stapel-tokens --targets core",
    "gen:tokens:check": "stapel-tokens --theme ./stapel.theme.json --out ./src/stapel-tokens --targets core --check"
  },
  "dependencies": {
    "react": "^19.1.0",
    "react-dom": "^19.1.0"
  },
  "devDependencies": {
    "@eslint/js": "^9.39.5",
    "@stapel/eslint-plugin": "^0.22.1",
    "@stapel/tokens": "^0.10.0",
    "@types/react": "^19.1.0",
    "@types/react-dom": "^19.1.0",
    "@vitejs/plugin-react": "^4.3.0",
    "eslint": "^9.0.0",
    "jsdom": "^26.1.0",
    "typescript": "^5.8.3",
    "typescript-eslint": "^8.71.2",
    "vite": "^6.0.0",
    "vitest": "^3.2.7"
  }
}
"""

TSCONFIG_JSON = """\
{
  "compilerOptions": {
    "target": "ES2022",
    "useDefineForClassFields": true,
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "isolatedModules": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true
  },
  "include": ["src"]
}
"""

# Used INSTEAD of TSCONFIG_JSON whenever the scripted-nav route tree is
# active (P1) — ``src/nav.generated.ts`` does ``import stapelNavOverrides
# from "../stapel.nav.json"`` (the deep-merge-over-default override channel,
# read again at RUNTIME by the exact same ``resolveNav`` call the shipped
# app's ``<AppShell/>`` would use — see that file's own docstring), which
# needs ``resolveJsonModule`` to type-check. A project with no routing keeps
# the plain ``TSCONFIG_JSON`` above byte-for-byte (no reason to change a
# setting nothing in the generated source uses).
TSCONFIG_JSON_WITH_JSON_MODULE = """\
{
  "compilerOptions": {
    "target": "ES2022",
    "useDefineForClassFields": true,
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "isolatedModules": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "resolveJsonModule": true
  },
  "include": ["src"]
}
"""

TSCONFIG_NODE_JSON = """\
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowSyntheticDefaultImports": true,
    "strict": true,
    "noEmit": true
  },
  "include": ["vite.config.ts"]
}
"""

VITE_CONFIG_TS = """\
/// <reference types="vitest/config" />
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Dev-canon (§57 owner directive): the PRIMARY dev path is
 * docker-compose.local.yml's local-nginx, which already splits traffic between
 * this server and the Django backend (reserved namespace: /{{SLUG}}/,
 * /staticfiles/, /media/, plus each lib's own /<mod>/api|swagger|schema.json|
 * admin (never its bare root — see reserved-paths.json and the project's
 * AGENTS.md §5). The proxy
 * config below is a FALLBACK for running `npm run dev` standalone, without
 * local-nginx in front — e.g. hitting a dockerized backend from a natively
 * run Vite. Either way the backend target is an ENV VAR with a
 * compose-network default, never a hardcoded host: set VITE_BACKEND_TARGET
 * in this dir's .env to override (e.g. to http://localhost:8000 for a
 * fully native backend run).
 */
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendTarget =
    env.VITE_BACKEND_TARGET || "http://{{BACKEND_UPSTREAM_DEFAULT}}";

  return {
    plugins: [react()],
    test: {
      // One react-router instance for the app's modules and the shell's: an
      // externalized dependency and an inlined one are two module instances,
      // and a router context does not cross between them.
      server: { deps: { inline: [/@stapel\\//, /react-router/] } },
    },
    server: {
      host: true,
      port: 5173,
      strictPort: true,
      proxy: {
        // GENERATED from the project's actual lib selection (STAPEL_LIBS
        // url_prefixes + service slug + admin + static/media) — adding a
        // stapel lib to the project regenerates its rule by construction.
{{VITE_PROXY_RULES}}
      },
    },
  };
});
"""

INDEX_HTML = """\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{{TITLE}}</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
"""

MAIN_TSX = """\
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./stapel-tokens/tokens.css";
import App from "./App.js";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
"""


def render_main_tsx(*, routing_active: bool, has_modules: bool) -> str:
    """``frontend/src/main.tsx`` — the collapse rule (owner directive, P1):
    a selection with NO routing feature active (no ``--auth``, no
    ``--landing``, no selected pair with nav entries) returns ``MAIN_TSX``
    UNCHANGED, byte for byte — the exact current clean-shell output.

    Once routing is active, ``<App/>`` is retired in favour of mounting the
    generated ``router`` (``./routes.tsx``, ``RouterProvider``) — every page
    now comes from the route tree (``LandingPage``/``AuthPanel``/the
    ``/app`` subtree), so the old single-component starter has nothing left
    to do. When the project ALSO wired ``@stapel/<module>-react`` pairs
    (``has_modules`` — ``modules.tsx``'s ``ModulesProvider``), that provider
    wraps ``<RouterProvider/>`` instead of ``<App/>``'s old content — the
    runtime/session context every route (``ProtectedRoute``, ``AppShell``,
    each mounted pair's own hooks) needs has to sit ABOVE the router, not
    inside one page of it.
    """
    if not routing_active:
        return MAIN_TSX
    lines = [
        'import { StrictMode } from "react";',
        'import { createRoot } from "react-dom/client";',
        'import { RouterProvider } from "react-router";',
        'import "./stapel-tokens/tokens.css";',
        'import { router } from "./routes.js";',
    ]
    if has_modules:
        lines.append('import { ModulesProvider } from "./modules.js";')
    lines.append("")
    lines.append('createRoot(document.getElementById("root")!).render(')
    lines.append("  <StrictMode>")
    if has_modules:
        lines.append("    <ModulesProvider>")
        lines.append("      <RouterProvider router={router} />")
        lines.append("    </ModulesProvider>")
    else:
        lines.append("    <RouterProvider router={router} />")
    lines.append("  </StrictMode>")
    lines.append(");")
    lines.append("")
    return "\n".join(lines)

APP_TSX = """\
import { useEffect, useState } from "react";

/**
 * Starter component — proves the dev/prod wiring end to end by calling the
 * backend's own health endpoint through the SAME path a browser uses (the
 * reserved /{{SLUG}}/ namespace, routed by nginx/local-nginx to the backend —
 * never a hardcoded backend origin from the browser's side). Replace with
 * your real app; keep hitting relative paths under /{{SLUG}}/api/, not an
 * absolute backend URL, so this keeps working unmodified behind either
 * nginx (dev or prod).
 */
export default function App() {
  const [status, setStatus] = useState<string>("checking backend...");

  useEffect(() => {
    fetch("/{{SLUG}}/api/health/")
      .then((res) => setStatus(res.ok ? "backend OK" : `backend HTTP ${res.status}`))
      .catch(() => setStatus("backend unreachable"));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
      <h1>{{TITLE}}</h1>
      <p>Vite dev server is up. Backend check: {status}</p>
    </main>
  );
}
"""

# Used INSTEAD of APP_TSX whenever the project's lib selection includes at
# least one FRONTEND_REACT_LIBS-registered module (create_project.py). This
# template itself is STATIC — identical regardless of WHICH modules were
# selected — because the actual per-module wiring lives entirely in the
# generated src/modules.tsx (render_modules_tsx below); adding/dropping a
# module changes that data file, never this one. See that function's
# docstring for the composition it emits.
APP_TSX_WITH_MODULES = """\
import { useEffect, useState } from "react";
import { ModulesPanel, ModulesProvider } from "./modules.js";

/**
 * Starter component — proves the dev/prod wiring end to end by calling the
 * backend's own health endpoint through the SAME path a browser uses (the
 * reserved /{{SLUG}}/ namespace, routed by nginx/local-nginx to the backend —
 * never a hardcoded backend origin from the browser's side), AND mounts the
 * project's selected @stapel/<module>-react pairs via the generated
 * `./modules` registry (`ModulesProvider` wires one runtime + provider per
 * selected pair; `ModulesPanel` mounts whichever pairs shipped a genuinely
 * zero-config `/default` top-level component — see modules.tsx's own
 * comments for exactly which and why). Replace with your real app; keep
 * hitting relative paths under /{{SLUG}}/api/, not an absolute backend URL,
 * so this keeps working unmodified behind either nginx (dev or prod).
 */
export default function App() {
  const [status, setStatus] = useState<string>("checking backend...");

  useEffect(() => {
    fetch("/{{SLUG}}/api/health/")
      .then((res) => setStatus(res.ok ? "backend OK" : `backend HTTP ${res.status}`))
      .catch(() => setStatus("backend unreachable"));
  }, []);

  return (
    <ModulesProvider>
      <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem" }}>
        <h1>{{TITLE}}</h1>
        <p>Vite dev server is up. Backend check: {status}</p>
        <ModulesPanel />
      </main>
    </ModulesProvider>
  );
}
"""


def render_cdn_lib_ts(slug: str) -> str:
    """``frontend/src/lib/cdn.ts`` — stapel-cdn URL resolution, written only
    when "cdn" is among the project's selected modules (cdn auto-wiring,
    cdn-scaffold-autowire.md — generalizes a hand-applied client avatar
    fix). A DOCUMENTED STOPGAP: no ``@stapel/cdn-react`` client pair exists
    yet (promoting this file's logic into one is a separate follow-up, not
    blocking here).

    ``@stapel/profiles-react/default``'s ``ProfileSettings`` stores/reads a
    raw CDN reference (``Profile.avatar``, ``"<type>/<hash>"`` in a
    polymorphic ``CdnRefField`` since stapel-profiles 0.24.0 — it also holds
    URLs and Gravatar hashes) but never resolves it to a
    displayable URL itself; that is the ``avatarUrlFor(ref)`` prop it takes
    (wired in by ``render_modules_tsx``/``render_routes_tsx`` below when cdn
    is selected). The served URL shape mirrors stapel-cdn's own server-side
    template, ``Image.get_variant_url`` (stapel_cdn/models.py):
    ``{MEDIA_URL}{type}/{hash}/{tier}{branch}.webp``. This project's
    ``MEDIA_URL`` is ``"/media/<slug>/"`` (``config/settings/base.py`` —
    namespaced per service slug), proxied/aliased through nginx exactly
    like ``/static/`` (``service-configs/nginx*/*``, both unconditionally
    generated already). 160 is the smallest preview tier (stapel-cdn's
    default ``PREVIEW_SIZES``) and the rung ``useAvatarUpload``'s own
    ``uploadedUrl`` resolves to (``variant_160_url``) — kept in sync here by
    construction, not by convention alone.
    """
    return f'''\
/**
 * GENERATED — stapel-cdn URL resolution (cdn auto-wiring). See this file's
 * generator, _frontend_templates.render_cdn_lib_ts, for the full rationale.
 */
import type {{ StapelImage }} from "@stapel/image";

export function avatarUrlFor(ref: string): string {{
  // `ref` is format-validated server-side (stapel-profiles'
  // validate_cdn_reference, "<type>/<hash>") before it is ever stored.
  const [type, hash] = ref.split("/", 2);
  return `/media/{slug}/${{type}}/${{hash}}/160w.webp`;
}}

/**
 * The `resolveImage` @stapel/listings-react's runtime takes: a listing's
 * `images` are opaque `<type>/<hash>` references, and only the deployment
 * knows where its CDN serves them. Same server-side template as above
 * (`Image.get_variant_url`): the 720 preview tier, w-branch, which every
 * stored photo has (stapel-cdn's default PREVIEW_SIZES). No ladder: `url` is
 * the display URL `<Image>` loads when `variants` is empty.
 */
export function listingImageFor(ref: string): StapelImage | undefined {{
  const [type, hash] = ref.split("/", 2);
  if (!type || !hash) return undefined;
  return {{
    source: "cdn",
    url: `/media/{slug}/${{type}}/${{hash}}/720w.webp`,
    mime: "image/webp",
    width: null,
    height: null,
    aspect: null,
    square: false,
    preview_b64: null,
    variants: [],
  }};
}}
'''


def _profile_settings_jsx(has_cdn: bool) -> str:
    """The JSX ``<ProfileSettings .../>`` mount — with the ``avatarUrlFor``
    stopgap prop (``render_cdn_lib_ts``) wired in when cdn is selected,
    bare otherwise (regression: no cdn -> byte-identical)."""
    return (
        "<ProfileSettings avatarUrlFor={avatarUrlFor} />" if has_cdn
        else "<ProfileSettings />"
    )


def seam_pairs(entries: list[dict]) -> list[dict]:
    """The selected entries whose registry ``seam`` can actually be emitted.

    A ``seam`` (create_project.FRONTEND_REACT_LIBS) is a cross-pair join: one
    pair exports a FACTORY, a DIFFERENT pair exports the PROVIDER that reads
    what the factory returns, and neither imports the other — they agree
    structurally, which is what keeps two L2 pairs independently releasable.
    The container is the only place the two ends meet, so the generator is the
    only thing that can write the join.

    Emission is gated on the DECLARING pair being selected too
    (``seam["provider_pair"]``): the provider is that package's export, so
    without it there is nothing to import. A selection with the implementor
    and not the declarer still gets the implementor's runtime and provider —
    it just has no consumer to hand the client to, and inventing an import
    for one would be a build error rather than a missing feature.
    """
    selected = {e["key"] for e in entries}
    return [
        e for e in entries
        if e.get("seam") and e["seam"]["provider_pair"] in selected
    ]


def _seam_import_names(seams: list[dict]) -> dict[str, list[str]]:
    """``package -> extra import names`` the seams add: the factory on the
    implementing pair's package, the provider on the declaring pair's."""
    extra: dict[str, list[str]] = {}
    for e in seams:
        for package, name in (
            (e["package"], e["seam"]["factory"]),
            (e["seam"]["provider_package"], e["seam"]["provider"]),
        ):
            names = extra.setdefault(package, [])
            if name not in names:
                names.append(name)
    return extra


def _seam_client_const(entry: dict) -> str:
    """``const <key>Client = <factory>({ baseUrl: … });`` — the one line that
    builds a seam's client, named off the registry key like every runtime."""
    return 'const %sClient = %s({ baseUrl: %s });' % (
        entry["key"], entry["seam"]["factory"], json.dumps(entry["seam"]["base_url"])
    )


def pair_base_url(entry: dict) -> str:
    """The `baseUrl` a pair's `create<Module>Runtime` is handed.

    `/<key>/api/v1/` for the fleet's majority, because a module's `urls.py`
    contributes the `api/v1/` half and the pair's api layer spells only what
    comes after it. TWO pairs are built the other way round and say so in
    their own source — `@stapel/geo-react` (`MAP_CONFIG_PATH =
    "api/v1/map/config"`, and the four geocoding paths are handed to it by
    that call's `endpoints` table) and `@stapel/currencies-react`
    (`CURRENCIES_LIST_PATH = "api/v1/"`). For those the `baseUrl` ends at the
    MOUNT, and the uniform spelling would have doubled the prefix into
    `/geo/api/v1/api/v1/map/config`: a 404 behind a screen that looks wired,
    which is exactly the class of defect this generator exists to make
    impossible. So the shape is a REGISTRY fact (`base_url`), declared by the
    pair that departs from the default, never a branch in the emitter.
    """
    return entry.get("base_url") or f'/{entry["key"]}/api/v1/'


#: modules.tsx: the chat runtime's `subjectOwner` seam, answered from the
#: listing the page shows (listings-react's own detail read).
_LISTING_SUBJECT_OWNER_TSX = """\
/**
 * GENERATED — whose listing a "message the seller" button writes to. Chat
 * cannot read listings and listings cannot import chat; the container answers
 * from listings-react's own detail read.
 */
const ListingSubjectOwner: NonNullable<ChatSlots["subjectOwner"]> = ({ subject, children }) => {
  const id = subject.type === "listing" ? Number(subject.key) : Number.NaN;
  const known = Number.isInteger(id);
  const listing = useListing(known ? id : undefined);
  return children({
    ownerId: known && listing.data?.owner ? String(listing.data.owner) : null,
    pending: known && listing.isPending,
  });
};"""


def render_modules_tsx(
    entries: list[dict], *, has_cdn: bool = False, shell_react: bool = False,
    container_i18n: bool = False, auto_anonymous_actions: tuple[str, ...] = (),
    app_labels: bool = False, locale: str = "en",
) -> str:
    """Generates ``frontend/src/modules.tsx`` — the DATA-DRIVEN registry of
    every selected ``@stapel/<module>-react`` pair (create_project.py's
    ``FRONTEND_REACT_LIBS``, filtered to the project's actual ``--modules``
    selection, in registry order). Only called when that filtered list is
    non-empty; App.tsx then switches to ``APP_TSX_WITH_MODULES`` instead of
    the plain ``APP_TSX``.

    Each ``entries[i]`` dict: ``key`` (STAPEL_LIBS/FRONTEND_REACT_LIBS key),
    ``package`` (npm name), ``provider``/``create_runtime``/
    ``register_i18n`` (the pair's own exports — see its README's "Wire the
    app once" section, reproduced here mechanically), and an optional
    ``default_component`` — the ONE ``/default`` (antd skin) export that pair
    ships with zero required props (verified by reading each pair's own
    ``src/default/*.tsx`` prop interfaces, not guessed).

    Two things this emits:

    - ``ModulesProvider`` — one shared ``<StapelProvider>`` (the first
      selected pair's client as the default, every other pair's client
      passed via the ``clients={{ "<mod>": ... }}`` per-module override —
      exactly the multi-pair composition `@stapel/core`'s own README
      documents) wrapping one ``<XProvider runtime={...}>`` per selected
      pair, nested. ``has_cdn`` (cdn auto-wiring, cdn-scaffold-autowire.md)
      additionally registers a stopgap ``cdn`` client — the primary pair's
      client reused verbatim, same as the hand-applied client fix's
      ``clients: { cdn: stapelClient }`` — so core's
      ``useStapelClient("cdn")`` seam (called unconditionally by
      ``ProfileSettings``' own avatar-upload hook) never throws for want of
      a registered client.
    - ``ModulesPanel`` — mounts every selected pair's zero-config
      ``default_component`` (if any), wrapped once in antd's
      ``<ConfigProvider theme={toAntdThemeConfig("light")}>`` themed via
      ``@stapel/tokens-antd`` (§68 bridge — the same pattern
      ``@stapel/tokens-antd``'s own README shows, and the one `AuthPanel`
      itself uses internally; nesting a second ConfigProvider inside is
      harmless). Renders nothing (but stays a valid no-arg component App.tsx
      can always import) when no selected pair has a zero-config default —
      workspaces-react's `/default` components all require a `workspaceId`
      the scaffold has no way to fabricate, so it (and every headless-only
      pair — billing/calendar/recordings, which ship no `/default` subpath
      at all) is wired provider-only here, never guessed into a broken
      mount.
    """
    needs_antd = any(e.get("default_component") for e in entries) or shell_react
    # cdn auto-wiring: the avatarUrlFor stopgap only matters where
    # ProfileSettings is actually mounted (this file's ModulesPanel).
    needs_cdn_avatar_helper = has_cdn and any(e["key"] == "profiles" for e in entries)
    # A pair with no `create_runtime` is L0 — no client, no provider, no
    # backend of its own (`@stapel/attributes-react`: stapel-attributes is a
    # library with no HTTP surface at all). It contributes a catalogue and
    # nothing else, and that is read off the registry's shape rather than a
    # flag someone has to remember to set.
    runtime_entries = [e for e in entries if e.get("create_runtime")]
    # The `cdn: <other>Runtime.client` stopgap existed because no
    # @stapel/cdn-react pair existed. It does now (0.2.0), so when cdn is
    # SELECTED the real runtime registers the real client and the stopgap is
    # not merely unnecessary, it would shadow it.
    cdn_pair_wired = any(e["key"] == "cdn" for e in entries)
    stopgap_cdn_client = has_cdn and not cdn_pair_wired
    # Cross-pair seams (`vocabularies` -> attributes' VocabularyClientProvider).
    seams = seam_pairs(entries)
    seam_imports = _seam_import_names(seams)
    # The mandate seam (@stapel/core `MandateProvider`). listings-react's
    # composer, "my listings", favourites and calendar-react's RSVP read
    # `useMandate()`, which answers `unavailable` with no provider: every
    # Publish and Save stayed disabled. workspaces-react derives the axis
    # from a workspace membership; without it a signed-in person is the one
    # member there is (src/mandateSource.ts, the storefront's source).
    keys = {e["key"] for e in entries}
    mandate_wired = "auth" in keys and "workspaces" not in keys
    # chat-react's "message the seller" embed on the listing page asks the
    # host whose listing it is (`slots.subjectOwner`). Wired when the chat
    # mirror carries that embed (the pair release with it) and listings is
    # selected; an older chat pair has no such slot, so nothing is emitted.
    chat_subject_owner = "listings" in keys and any(
        emb.get("scope", {}).get("navEntry") == "listings.detail"
        for e in entries if e["key"] == "chat"
        for emb in e.get("embeds", ())
    )
    # The elevation seam (@stapel/core `ElevationProvider`, fed by
    # @stapel/auth-react's `autoAnonymous`): a listed act mints a guest
    # session when it is taken, so a guest-keyed write (the stapel-orders
    # cart) is not a 401 for a visitor who never pressed "continue as guest".
    # The list comes from create_project._auto_anonymous_actions.
    elevation_wired = "auth" in keys and bool(auto_anonymous_actions)
    # `--locale`: the app runs in it, and every pair's real catalogue for it
    # is registered after that pair's English floor.
    localized = locale in PAIR_LOCALES
    locale_suffix = locale[:1].upper() + locale[1:]
    core_names = ["createI18n", "createStapelQueryClient"]
    if elevation_wired:
        core_names.append("ElevationProvider")
    if mandate_wired:
        core_names.append("MandateProvider")
    core_names.append("StapelProvider")

    lines: list[str] = [
        "/**",
        " * GENERATED — do not hand-edit the provider nesting below. This file",
        " * is the data-driven registry of this project's selected",
        " * @stapel/<module>-react pairs (stapel-create-project's",
        " * FRONTEND_REACT_LIBS, filtered to --modules). Add or drop a pair by",
        " * changing the project's module selection and re-scaffolding — never",
        " * by editing this file's shape.",
        " */",
        'import type { ReactElement, ReactNode } from "react";',
        f'import {{ {", ".join(core_names)} }} from "@stapel/core";',
    ]
    if container_i18n:
        # The CONTAINER's own copy — the sentences on the named placeholder
        # and the route-parameter problem, which the mount pass emits. The
        # storefront has registered this since it was written; the monolith
        # had no mount pass, so it had neither the file nor the line.
        lines.append('import { registerStorefrontI18n } from "./i18n/keys.js";')
    if app_labels:
        # The project's own label texts (src/app.labels.json) — registered here
        # once, so a coder never edits this file to label a page.
        lines.append('import { registerAppLabels } from "./app.labels.generated.js";')
    if shell_react:
        # The chrome's OWN catalogue. `<AppShell/>` draws "Open menu", the
        # admin section's staff-only reason and — from 0.10.0 — the four
        # `shell.theme.*` labels of the switch it now puts at the foot of the
        # Sider. Without this line every one of those renders as a raw key
        # (`shell.nav.admin`) on a screen every route shares: the storefront
        # container has registered it since it was written, and the monolith
        # never did, which is the asymmetry this closes.
        lines.append('import { registerShellI18n } from "@stapel/shell-react";')
    if needs_antd and any(e.get("default_component") for e in entries):
        lines.append('import { ConfigProvider } from "antd";')
        lines.append('import { toAntdThemeConfig } from "@stapel/tokens-antd";')
    for e in entries:
        names = [
            n
            for n in (e.get("create_runtime"), e.get("provider"), e["register_i18n"])
            if n
        ]
        names += [n for n in seam_imports.get(e["package"], ()) if n not in names]
        lines.append(f'import {{ {", ".join(names)} }} from "{e["package"]}";')
        if localized:
            lines.append(
                f'import {{ {e["register_i18n"]}{locale_suffix} }} from "{e["package"]}/i18n/{locale}";')
        if e.get("default_component"):
            lines.append(f'import {{ {e["default_component"]} }} from "{e["package"]}/default";')
    if localized and shell_react:
        lines.append(f'import {{ registerShellI18n{locale_suffix} }} from "@stapel/shell-react/i18n/{locale}";')
    cdn_helpers = []
    if needs_cdn_avatar_helper:
        cdn_helpers.append("avatarUrlFor")
    if has_cdn and any(e["key"] == "listings" for e in entries):
        cdn_helpers.append("listingImageFor")
    if cdn_helpers:
        lines.append(f'import {{ {", ".join(cdn_helpers)} }} from "./lib/cdn.js";')
    if mandate_wired:
        lines.append('import { useStorefrontMandateSource } from "./mandateSource.js";')
    if chat_subject_owner:
        lines.append('import { useListing } from "@stapel/listings-react";')
        lines.append('import type { ChatSlots } from "@stapel/chat-react";')
    lines.append("")
    lines.append('const query = createStapelQueryClient({ cacheVersion: "0.0.0" });')
    lines.append(f"const i18n = createI18n({{ locale: {json.dumps(locale)} }});")
    lines.append("")
    if chat_subject_owner:
        lines.extend(_LISTING_SUBJECT_OWNER_TSX.splitlines())
        lines.append("")
    if elevation_wired:
        lines.append("/**")
        lines.append(" * Acts that mint a guest session when an anonymous visitor takes them")
        lines.append(" * (`useElevation(<action>).run(write)`); every other act keeps its wall.")
        lines.append(" * Generated from the selected backend modules' guest-keyed writes.")
        lines.append(" */")
        lines.append(
            f"export const AUTO_ANONYMOUS_ACTIONS = {_ts_string_array(list(auto_anonymous_actions))} as const;"
        )
        lines.append("")
    for e in entries:
        key = e["key"]
        if e.get("create_runtime") and key == "auth" and elevation_wired:
            lines.append(
                f'const {key}Runtime = {e["create_runtime"]}'
                f'({{ baseUrl: {json.dumps(pair_base_url(e))}, '
                'autoAnonymous: { actions: AUTO_ANONYMOUS_ACTIONS } });'
            )
        elif e.get("create_runtime") and key == "chat" and chat_subject_owner:
            # "Message the seller" on a listing page asks the host whose
            # listing it is; this container is where chat and listings meet.
            lines.append(
                f'const {key}Runtime = {e["create_runtime"]}'
                f'({{ baseUrl: {json.dumps(pair_base_url(e))}, slots: {{ subjectOwner: ListingSubjectOwner }} }});'
            )
        elif e.get("create_runtime") and key == "listings" and has_cdn:
            # Photos: the pair draws "photo unavailable" without a resolver,
            # and only this deployment knows where its CDN serves a ref.
            lines.append(
                f'const {key}Runtime = {e["create_runtime"]}'
                f'({{ baseUrl: {json.dumps(pair_base_url(e))}, resolveImage: listingImageFor }});'
            )
        elif e.get("create_runtime"):
            lines.append(
                f'const {key}Runtime = {e["create_runtime"]}'
                f'({{ baseUrl: {json.dumps(pair_base_url(e))} }});'
            )
        lines.append(f"{e['register_i18n']}(i18n);")
        if localized:
            lines.append(f"{e['register_i18n']}{locale_suffix}(i18n);")
    if shell_react:
        lines.append("registerShellI18n(i18n);")
        if localized:
            lines.append(f"registerShellI18n{locale_suffix}(i18n);")
    if container_i18n:
        # The container's own copy goes on LAST — the documented order.
        lines.append(f"registerStorefrontI18n(i18n, {json.dumps(locale)});")
    if app_labels:
        lines.append("registerAppLabels(i18n);")
    if seams:
        lines.append("")
        lines.append("// Cross-pair seam(s): the implementing pair's factory, read by")
        lines.append("// the DECLARING pair's provider below. Neither package imports")
        lines.append("// the other — this container is where the two ends meet.")
        for e in seams:
            lines.append(_seam_client_const(e))
    # The container's OWN nav copy — the labels of the sections no pair owns
    # (`/app/account`, `/app/admin`). Without it the shell renders the raw key.
    # English only, for the same reason the storefront's floor is: a generator
    # does not invent a product's voice in a language nobody reviewed.
    section_roots = parent_roots_needed(entries)
    if section_roots:
        nav_copy = MONOLITH_NAV_I18N.get(locale, MONOLITH_NAV_I18N_EN)
        bundle = {
            MONOLITH_CONTAINER_ROOTS[root]["labelKey"]: nav_copy[
                MONOLITH_CONTAINER_ROOTS[root]["labelKey"]
            ]
            for root in section_roots
        }
        lines.append(f"i18n.registerBundle({json.dumps(locale)}, "
                     f"{json.dumps(bundle, indent=2, ensure_ascii=False)});")
    lines.append("")
    lines.append(f"export const INSTALLED_REACT_MODULES = {_ts_string_array([e['key'] for e in entries])} as const;")
    lines.append("")

    primary = runtime_entries[0] if runtime_entries else None
    rest = runtime_entries[1:]
    lines.append("/**")
    lines.append(" * One shared `<StapelProvider>` (core config + query + i18n) plus one")
    lines.append(" * `<XProvider>` per selected pair, nested — the \"Wire the app once\"")
    lines.append(" * composition every pair's own README documents, generated once per")
    lines.append(" * module selection instead of hand-edited per pair.")
    lines.append(" */")
    lines.append("export function ModulesProvider({ children }: { children: ReactNode }): ReactElement {")
    lines.append("  return (")
    if primary is None:
        # An L0-only selection has no module client at all. `<StapelProvider>`
        # needs a `baseUrl` OR a `client`; the app's own origin is the honest
        # answer, since nothing here talks to a module.
        lines.append('    <StapelProvider baseUrl="/" queryRuntime={query} i18n={i18n}>')
    elif rest or stopgap_cdn_client:
        lines.append('    <StapelProvider')
        lines.append(f'      client={{{primary["key"]}Runtime.client}}')
        lines.append("      clients={{")
        for e in rest:
            lines.append(f'        {e["key"]}: {e["key"]}Runtime.client,')
        if stopgap_cdn_client:
            # Stopgap for a project that selected the cdn BACKEND without the
            # @stapel/cdn-react pair: reuse the primary pair's client verbatim,
            # same as the hand-applied client fix's
            # `clients: { cdn: stapelClient }`, so core's
            # `useStapelClient("cdn")` seam never throws for want of one.
            lines.append(f'        cdn: {primary["key"]}Runtime.client,')
        lines.append("      }}")
        lines.append("      queryRuntime={query}")
        lines.append("      i18n={i18n}")
        lines.append("    >")
    else:
        lines.append(f'    <StapelProvider client={{{primary["key"]}Runtime.client}} queryRuntime={{query}} i18n={{i18n}}>')

    indent = "      "
    for e in runtime_entries:
        lines.append(f'{indent}<{e["provider"]} runtime={{{e["key"]}Runtime}}>')
        indent += "  "
    for e in seams:
        lines.append(f'{indent}<{e["seam"]["provider"]} value={{{e["key"]}Client}}>')
        indent += "  "
    if elevation_wired:
        lines.append(f"{indent}<ElevationProvider source={{authRuntime.elevation}}>")
        indent += "  "
    if mandate_wired:
        lines.append(f"{indent}<MandateGateway>{{children}}</MandateGateway>")
    else:
        lines.append(f"{indent}{{children}}")
    if elevation_wired:
        indent = indent[:-2]
        lines.append(f"{indent}</ElevationProvider>")
    for e in reversed(seams):
        indent = indent[:-2]
        lines.append(f'{indent}</{e["seam"]["provider"]}>')
    for e in reversed(runtime_entries):
        indent = indent[:-2]
        lines.append(f'{indent}</{e["provider"]}>')
    lines.append("    </StapelProvider>")
    lines.append("  );")
    lines.append("}")
    lines.append("")
    if mandate_wired:
        lines.append("/** The mandate seam, inside every provider: it reads the session")
        lines.append(" * manager the auth runtime registers. */")
        lines.append("function MandateGateway({ children }: { children: ReactNode }): ReactElement {")
        lines.append("  const source = useStorefrontMandateSource();")
        lines.append("  return <MandateProvider source={source}>{children}</MandateProvider>;")
        lines.append("}")
        lines.append("")

    defaults = [e for e in entries if e.get("default_component")]
    lines.append("/**")
    lines.append(" * Mounts every selected pair's zero-required-prop `/default` top-level")
    lines.append(" * component (none guessed into existence — see this file's own module")
    lines.append(" * docstring for exactly which pairs qualify and why). Must render below")
    lines.append(" * `<ModulesProvider>` (needs each pair's runtime + core's i18n).")
    lines.append(" */")
    lines.append("export function ModulesPanel(): ReactElement | null {")
    if not defaults:
        lines.append("  return null;")
        lines.append("}")
    else:
        lines.append("  return (")
        if needs_antd:
            lines.append('    <ConfigProvider theme={toAntdThemeConfig("light")}>')
            for e in defaults:
                if e["key"] == "profiles" and has_cdn:
                    lines.append(f'      {_profile_settings_jsx(has_cdn)}')
                else:
                    lines.append(f'      <{e["default_component"]} />')
            lines.append("    </ConfigProvider>")
        else:
            for e in defaults:
                if e["key"] == "profiles" and has_cdn:
                    lines.append(f'    {_profile_settings_jsx(has_cdn)}')
                else:
                    lines.append(f'    <{e["default_component"]} />')
        lines.append("  );")
        lines.append("}")
    lines.append("")

    return "\n".join(lines)


def _ts_string_array(values: list[str]) -> str:
    return "[" + ", ".join(json.dumps(v) for v in values) + "]"


# ---------------------------------------------------------------------------
# Scripted-fullstack navigation (P1) — nav.generated.ts / routes.tsx /
# ProtectedRoute.tsx / stapel.nav.json / LandingPage.tsx
#
# Consumes create_project.FRONTEND_REACT_LIBS[<key>]["nav"] — the manually
# PINNED MIRROR of that pair's own `nav-manifest.json` (same discipline as
# the version pins above this file's own comments describe; see
# create_project.py's FRONTEND_REACT_LIBS docstring and
# scripts/check_nav_manifest_sync.py, the drift gate against the sibling
# stapel-react checkout's actual nav-manifest.json files).
# ---------------------------------------------------------------------------


def react_package(item: dict) -> str:
    """The npm package a planned entry or embed is imported from.

    The planners annotate ``_brick`` (platform-neutral); the React binding
    names the package. A storefront's own manifests (``public_nav_manifests``)
    and hand-built entries carry ``_package`` directly."""
    package = item.get("_package")
    if package:
        return package
    from .create_project import FRONTEND_REACT_LIBS

    return FRONTEND_REACT_LIBS[item["_brick"]]["package"]


def declared_nav_ids() -> set[str]:
    """Every nav id any registered pair declares, plus the container roots
    (``composition.nav.declared_nav_ids``)."""
    return _nav.declared_nav_ids()


def validate_nav_entries(
    entries: list[dict],
    *,
    declared: set[str] | None = None,
    icons: frozenset[str] | None = None,
) -> None:
    """``composition.nav.validate_nav_entries``, reading the declared ids
    through THIS module's :func:`declared_nav_ids`."""
    _nav.validate_nav_entries(
        entries, declared=declared_nav_ids() if declared is None else declared, icons=icons,
    )


def build_nav_route_plan(nav_pairs: list[dict], **kwargs) -> dict:
    """``composition.nav.build_nav_route_plan``, reading the declared ids
    through THIS module's :func:`declared_nav_ids`.

    Thin on purpose and kept here: a fixture generator outside this repo
    (stapel-kmp's shared route-plan fixtures) widens the declared set by
    patching ``_frontend_templates.declared_nav_ids``, and that patch must
    keep reaching the planner."""
    kwargs.setdefault("declared", declared_nav_ids())
    return _nav.build_nav_route_plan(nav_pairs, **kwargs)


# NAV_ICON_REGISTRY — the antd names the shell resolves — is the value set of
# composition.react.registry.REACT_ICONS (neutral key -> antd name).

# MONOLITH_CONTAINER_ROOTS — the container roots as the monolith frontend
# mounts them (`/app/account`, `/app/admin`) — is a view of the neutral
# composition.bricks.CONTAINER_ROOTS plus their React section components.

# The app-level copy for those two labels. English only, for the same reason
# the storefront's own bundle is (STOREFRONT_I18N_EN): a generator does not
# invent a product's voice in a language nobody reviewed.
MONOLITH_NAV_I18N_EN: dict[str, str] = {
    "app.nav.account": "Account",
    "shell.nav.admin": "Admin",
}

#: The same labels for `--locale ru`.
MONOLITH_NAV_I18N_RU: dict[str, str] = {
    "app.nav.account": "Аккаунт",
    "shell.nav.admin": "Администрирование",
}

MONOLITH_NAV_I18N: dict[str, dict[str, str]] = {"en": MONOLITH_NAV_I18N_EN, "ru": MONOLITH_NAV_I18N_RU}


def render_nav_generated_ts(nav_pairs: list[dict], *, auth_wired: bool = True) -> str:
    """``frontend/src/nav.generated.ts`` — bakes ``INSTALLED_NAV_MANIFESTS``
    (this project's selected pairs' MIRRORED nav-manifest entries, exactly
    the shape ``PackageNavManifest[]`` from ``@stapel/core`` describes) at
    Python codegen time, then computes ``RESOLVED_NAV`` by calling
    ``@stapel/shell-react``'s own ``resolveNav`` against the committed
    ``../stapel.nav.json`` override file — the SAME pure function
    ``<AppShell/>`` itself is built on, run once at module-import time so
    editing ``stapel.nav.json`` and reloading re-resolves with no
    regeneration needed. ``reresolveNav`` re-exposes that same call for a
    host that wants to re-resolve against a DIFFERENT (e.g. freshly
    fetched) overrides object at runtime, without a rebuild.

    The resolver is AUDIENCE-NAMED (``resolveMemberNav``/``resolvePublicNav``),
    never bare ``resolveNav``: the bare call's audience argument is optional and
    its default does not filter, so the "/app" shell used to hand every
    ``surface: "member"`` entry to whoever was standing in front of it. Which
    one is right is a property of the container: "/app" is the member area when
    auth gates it, and a public tree when nothing does.

    The container roots this project needs (``account.root``/``admin.root``)
    ship as the app's OWN one-entry manifest, because an override file cannot
    create an entry and no pair owns those sections.
    """
    manifests = [
        {"package": pair["package"], "version": pair["version"], "entries": pair["nav"]}
        for pair in nav_pairs
    ]
    roots = parent_roots_needed(nav_pairs)
    if roots:
        manifests.append(
            {
                "package": "app",
                "version": "0.0.0",
                "entries": [
                    {k: v for k, v in MONOLITH_CONTAINER_ROOTS[root].items()
                     if not k.startswith("_")}
                    for root in roots
                ],
            }
        )
    resolver = "resolveMemberNav" if auth_wired else "resolvePublicNav"
    audience_note = (
        "a settled member — the gate on \"/app\" is what makes that the honest "
        "audience"
        if auth_wired
        else "an anonymous visitor — nothing gates \"/app\" in this project, so "
        "a member-only entry would be a door that refuses whoever opens it"
    )
    manifests_json = json.dumps(manifests, indent=2)
    return f'''\
/**
 * GENERATED — do not hand-edit. Mirrored nav-manifest data for this
 * project's selected @stapel/<module>-react pairs (stapel-create-project's
 * FRONTEND_REACT_LIBS[<key>]["nav"] — a manually pinned mirror of each
 * pair's own nav-manifest.json, kept in sync by
 * scripts/check_nav_manifest_sync.py). Add or drop a pair's nav surface by
 * changing the project's module/--auth selection and re-scaffolding, never
 * by editing this file's shape.
 */
import type {{ PackageNavManifest }} from "@stapel/core";
import type {{ NavOverridesFile, ResolvedNavEntry }} from "@stapel/shell-react";
import {{ {resolver} }} from "@stapel/shell-react";
import stapelNavOverrides from "../stapel.nav.json";

export const INSTALLED_NAV_MANIFESTS: readonly PackageNavManifest[] = {manifests_json} as const;

/**
 * Resolved once at import time against the committed stapel.nav.json (the
 * project's deep-merge-over-default override channel), for {audience_note}.
 * The audience is in the NAME rather than in an optional argument, because the
 * optional argument's default does not filter — a container that forgot it
 * mounted every member screen for everyone.
 */
export const RESOLVED_NAV: readonly ResolvedNavEntry[] = {resolver}(
  INSTALLED_NAV_MANIFESTS,
  stapelNavOverrides as NavOverridesFile
);

/** Re-resolve against a different (e.g. freshly-fetched) overrides object
 * at runtime — same pure function, same audience, without a rebuild. */
export function reresolveNav(overridesFile?: NavOverridesFile): readonly ResolvedNavEntry[] {{
  return {resolver}(INSTALLED_NAV_MANIFESTS, overridesFile);
}}
'''


def _is_admin_entry(entry: dict) -> bool:
    """Is this entry the admin section or one of its screens? Read off the
    declaration (`admin.root` / `parentId: "admin.root"`), never off a path."""
    return (
        entry.get("id") == "admin.root"
        or entry.get("placement", {}).get("parentId") == "admin.root"
    )


def monolith_mount_plan(
    route_plan: dict, *, pairs: tuple = (), page_embeds: dict | None = None
) -> dict:
    """How every route in the MONOLITH's plan is mounted — the same pass the
    public storefront has always had (`public_mount_plan`), over the same
    `NAV_ENTRY_MOUNTS` table.

    The monolith did not have one, and that was not a stylistic difference: it
    mounted `<{Component} />` for every nav entry, bare. Nine of the fleet's
    published screens REQUIRE a prop — the id their own address carries
    (`listings.detail`, `profiles.public`, `recordings.detail`, `share.view`,
    `forms.builder`, `forms.responses`, `workspaces.invite`), a slot no
    container can fabricate (`notifications.push`'s `getToken`) or a whole
    cross-pair composition (`listings.compose`'s `features`) — so a generated
    monolith that selected any of those pairs DID NOT TYPECHECK. `tsc -b` over
    a container with every selectable pair reported exactly those nine, each
    one already answered by a `NAV_ENTRY_MOUNTS` row this renderer never read.

    *page_embeds* is `PageEmbedPlan.pages` (`{entry id: {slot: [embed]}}`):
    an entry with any gets a wrapper that fills the page's `slots` prop.

    Returns the same shape `public_mount_plan` does, plus the two collections
    the monolith's own emitter needs (`_direct` imports, `_local` names).
    """
    page_embeds = page_embeds or {}
    entries = [
        r["entry"]
        for r in (*route_plan["absolute_routes"], *route_plan["app_children"])
    ]
    elements: dict[str, str] = {}
    pages: dict[str, str] = {}
    wrapper_imports: list[str] = []
    direct: dict[tuple[str, str], set[str]] = {}
    local_imports: set[str] = set()
    needs_placeholder = False

    app_page = False
    for entry in entries:
        if entry.get("_app"):
            app_page = True
            elements[entry["id"]] = f'<AppPage id={json.dumps(entry["id"])} />'
            continue
        if entry.get("_local"):
            local_imports.add(entry["_local"])
            elements[entry["id"]] = f'<{entry["_local"]} />'
            continue
        mount = NAV_ENTRY_MOUNTS.get(entry["id"])
        if mount is None:
            needs_placeholder = True
            elements[entry["id"]] = _placeholder_jsx(entry)
            continue
        # A prop only a HOST runtime can mint (notifications' `getToken`
        # needs a service worker a generated container does not have), and a
        # deployment fact no monolith flag carries. Both get the placeholder
        # that NAMES the prop rather than a mount that cannot compile.
        missing = (
            *tuple(mount.get("container", ())),
            *tuple(mount.get("option_props") or {}),
        )
        if missing:
            needs_placeholder = True
            elements[entry["id"]] = _placeholder_jsx(entry, missing)
            continue
        if "composite" in mount:
            spec = COMPOSITE_PAGES[mount["composite"]]
            gaps = composite_gaps(mount["composite"], pairs)
            if gaps:
                needs_placeholder = True
                elements[entry["id"]] = _placeholder_jsx(entry, gaps)
                continue
            name = spec["page"]
            pages[f"src/pages/{name}.tsx"] = COMPOSITE_RENDERERS[mount["composite"]](pairs)
            line = f'import {{ {name} }} from "./pages/{name}.js";'
            if line not in wrapper_imports:
                wrapper_imports.append(line)
            elements[entry["id"]] = f"<{name} />"
            continue
        if "local" in mount:
            name = mount["local"]
            local_imports.add(name)
            elements[entry["id"]] = f"<{name} />"
            continue
        filled = page_embeds.get(entry["id"])
        if mount.get("route_params") or mount.get("adapter") or (
            mount.get("viewer") in pairs
        ) or filled:
            name = _wrapper_name(entry)
            pages[f"src/pages/{name}.tsx"] = render_nav_page_wrapper_tsx(
                entry, mount, pairs=tuple(pairs), page_embeds=filled,
            )
            line = f'import {{ {name} }} from "./pages/{name}.js";'
            if line not in wrapper_imports:
                wrapper_imports.append(line)
            elements[entry["id"]] = f"<{name} />"
            continue
        comp = entry["component"]
        direct.setdefault((react_package(entry), comp["subpath"]), set()).add(
            comp["export"]
        )
        elements[entry["id"]] = f'<{comp["export"]} />'

    return {
        "elements": elements,
        "imports": wrapper_imports,
        "pages": pages,
        "needs_placeholder": needs_placeholder,
        "app_page": app_page,
        "_direct": direct,
        "_local": local_imports,
    }


def render_routes_tsx(
    route_plan: dict, *, auth_wired: bool, want_landing: bool, app_route_present: bool,
    has_cdn: bool = False, pairs: tuple = (),
    not_found: bool = False,
    chrome: tuple[str, str] = ("AppChrome", "./chrome.generated.js"),
    home: tuple[str, str] | None = None,
    sign_in_layout: str = "shell",
) -> str:
    """``frontend/src/routes.tsx`` for the ``app`` shape (``<AppShell/>``):
    ONE layout route (id ``stapel-shell``, the chrome) over every route.

    - ``"/"`` (the index) — ``<LandingPage/>`` with ``--landing``, else a
      redirect to "/app" when there is a member area, else *home* (the
      project's own home page inside the shell).
    - one route per ``route_plan["absolute_routes"]`` entry ("/login" ->
      ``<AuthPanel/>`` when auth is wired), each honouring its own
      ``requiresAuth`` — "/login" itself is never gated, since the gate
      redirects there.
    - "/app" — the member area: ``<ProtectedRoute>`` around an ``<Outlet/>``
      when auth is wired (the chrome stays mounted while the gate decides),
      with one child per ``route_plan["app_children"]`` entry; the admin
      subtree behind ``<AdminGate/>``.

    The chrome reads the session and the counts itself
    (``render_shell_chrome_tsx``). ``has_cdn``: profiles' settings screen is
    mounted with the ``avatarUrlFor`` stopgap. ``not_found`` adds the
    product's 404 inside the shell and one error element over the tree.
    """
    absolute_routes = route_plan["absolute_routes"]
    app_children = route_plan["app_children"]
    # A second gate over the admin section: "/app" establishes a session,
    # `user.is_staff` establishes who operates the product. No auth wired means
    # no staff fact to read, so the section stays as gated as "/app" is.
    admin_gated = auth_wired and any(
        _is_admin_entry(c["entry"]) for c in app_children
    )

    mounts = monolith_mount_plan(route_plan, pairs=pairs)
    elements = mounts["elements"]
    component_imports: dict[tuple[str, str], set[str]] = mounts["_direct"]
    local_imports: set[str] = mounts["_local"]
    uses_profile_settings = any(
        "ProfileSettings" in exports for exports in component_imports.values()
    )
    needs_cdn_avatar_helper = has_cdn and uses_profile_settings

    needs_navigate = app_route_present and (not want_landing or bool(app_children))
    router_names = ["createBrowserRouter"]
    if needs_navigate:
        router_names.append("Navigate")
    if app_route_present and auth_wired:
        router_names.append("Outlet")
    lines: list[str] = [
        "/**",
        " * GENERATED — react-router v7 route tree: one layout route (the shell)",
        " * over every route — the landing, every public screen and the gated",
        " * member area alike; sign-in too, unless the navigation draws it on its",
        " * own page (`signInLayout: standalone`). react-router v7 ships v6-future behaviour as",
        " * its own default; there is no future-flags object to configure here.",
        " *",
        " * Do not hand-edit the tree: add a screen through stapel.app-nav.json",
        " * and src/app.pages.ts, then regenerate.",
        " */",
        f'import {{ {", ".join(router_names)} }} from "react-router";',
        'import type { RouteObject } from "react-router";',
        f'import {{ {chrome[0]} }} from "{chrome[1]}";',
    ]
    if auth_wired:
        lines.append('import { ProtectedRoute } from "./ProtectedRoute.js";')
        lines.append('import { SignedInRedirect } from "./SignedInRedirect.js";')
        if sign_in_layout == "standalone" and any(r["path"] == "/login" for r in absolute_routes):
            lines.append('import { StandaloneFrame } from "./StandaloneFrame.js";')
    if admin_gated:
        lines.append('import { AdminGate } from "./AdminGate.js";')
    if want_landing:
        lines.append('import { LandingPage } from "./LandingPage.js";')
    elif not app_route_present and home is not None:
        lines.append(f'import {{ {home[0]} }} from "{home[1]}";')
    for (package, subpath), exports in component_imports.items():
        lines.append(f'import {{ {", ".join(sorted(exports))} }} from "{package}/{subpath}";')
    for name in sorted(local_imports):
        lines.append(f'import {{ {name} }} from "./{name}.js";')
    if mounts["needs_placeholder"]:
        lines.append('import { NavPlaceholder } from "./NavPlaceholder.js";')
    if mounts["app_page"]:
        lines.append('import { AppPage } from "./AppPage.js";')
    if not_found:
        lines.append('import { NotFoundPage, RouteErrorPage } from "./NotFoundPage.js";')
    lines.extend(mounts["imports"])
    if needs_cdn_avatar_helper:
        lines.append('import { avatarUrlFor } from "./lib/cdn.js";')
    lines.append("")
    lines.append("export const routes: RouteObject[] = [")

    body: list[str] = ["  {", '    id: "stapel-shell",', f"    element: <{chrome[0]} />,",
                       "    children: ["]
    if want_landing:
        body.append("      { index: true, element: <LandingPage /> },")
    elif app_route_present:
        body.append('      { index: true, element: <Navigate to="/app" replace /> },')
    elif home is not None:
        body.append(f"      {{ index: true, element: <{home[0]} /> }},")

    # Sign-in outside the chrome (`signInLayout: standalone`): a full-screen
    # page of its own, so a visitor is not shown the member area's menu
    # around the form. Either way a session that is already signed in is
    # sent on to `?next=` instead of being shown the form again.
    standalone: list[str] = []
    for r in absolute_routes:
        entry = r["entry"]
        comp = entry["component"]["export"]
        element = (
            _profile_settings_jsx(has_cdn)
            if comp == "ProfileSettings" and not entry.get("_app")
            else elements[entry["id"]]
        )
        if r["path"] == "/login" and auth_wired:
            element = f"<SignedInRedirect>{element}</SignedInRedirect>"
            if sign_in_layout == "standalone":
                standalone.append(f'      {{ path: "{r["path"]}", element: {element} }},')
                continue
        # Per-route `requiresAuth`: "/app" is gated as a whole, but an
        # ABSOLUTE-path entry is a sibling of it, so its own flag is the only
        # gate it has (auth.qr_confirm: `surface: "public"`, `requiresAuth:
        # true`). "/login" itself is never gated: ProtectedRoute redirects
        # THERE, so gating it is an infinite redirect.
        if entry.get("requiresAuth") and auth_wired and r["path"] != "/login":
            element = f"<ProtectedRoute>{element}</ProtectedRoute>"
        body.append(f'      {{ path: "{r["path"]}", element: {element} }},')

    if app_route_present:
        body.append("      {")
        body.append('        path: "/app",')
        if auth_wired:
            body.append("        element: (")
            body.append("          <ProtectedRoute>")
            body.append("            <Outlet />")
            body.append("          </ProtectedRoute>")
            body.append("        ),")
        if app_children:
            body.append("        children: [")
            # "/app" itself opens the first member destination, never an
            # empty frame.
            first = next((c for c in app_children if not _is_admin_entry(c["entry"])
                          and ":" not in c["path"]), None)
            if first is not None:
                body.append(f'          {{ index: true, element: <Navigate to="{first["path"]}" replace /> }},')
            for c in app_children:
                entry = c["entry"]
                comp = entry["component"]["export"]
                element = (
                    _profile_settings_jsx(has_cdn)
                    if comp == "ProfileSettings" and not entry.get("_app")
                    else elements[entry["id"]]
                )
                if admin_gated and _is_admin_entry(entry):
                    element = f"<AdminGate>{element}</AdminGate>"
                body.append(f'          {{ path: "{c["path"]}", element: {element} }},')
            body.append("        ],")
        body.append("      },")
    if not_found:
        # Last, and a splat: an address no route above matches (an unknown
        # "/app/..." child included) gets the product's page, inside the shell.
        body.append('      { path: "*", element: <NotFoundPage /> },')
    body.append("    ],")
    body.append("  },")
    if standalone:
        body = ["  {", "    element: <StandaloneFrame />,", "    children: [",
                *standalone, "    ],", "  },", *body]
    if not_found:
        # One pathless root carries the errorElement for every route below
        # it: a loader 404 or a render error shows the product's page too.
        body = [
            "  {",
            "    errorElement: <RouteErrorPage />,",
            "    children: [",
            *("    " + ln for ln in body),
            "    ],",
            "  },",
        ]
    lines.extend(body)
    lines.append("];")
    lines.append("")
    lines.append("export const router = createBrowserRouter(routes);")
    lines.append("")
    return "\n".join(lines)


def _shell_providers(pairs) -> list[tuple[str, str]]:
    """``(package, export)`` of every selected pair's ``shell_provider``, in
    selection order (the first wraps outermost)."""
    from .create_project import FRONTEND_REACT_LIBS

    out: list[tuple[str, str]] = []
    for key in pairs:
        entry = FRONTEND_REACT_LIBS.get(key) or {}
        if entry.get("shell_provider"):
            out.append((entry["package"], entry["shell_provider"]))
    return out


def _pascal(text: str) -> str:
    return "".join(
        part[:1].upper() + part[1:]
        for part in text.replace("-", ".").replace("_", ".").split(".")
        if part
    )


def slot_component_name(slot: str) -> str:
    """``topbar.end`` -> ``TopbarEnd``. The generated nav gate derives the
    same name from the slot id, so the two must not diverge."""
    return _pascal(slot)


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", text)[:3])


def page_slots(entry_id: str, pairs: list[dict]) -> tuple[str, ...]:
    """The page slots *entry_id*'s page renders with the selected *pairs*:
    ``NAV_ENTRY_MOUNTS`` ``page_slots``, or none when the pair that owns the
    entry is older than the mount's ``page_slots_since``."""
    mount = NAV_ENTRY_MOUNTS.get(entry_id, {})
    since = mount.get("page_slots_since")
    if since:
        owner = next(
            (p for p in pairs if any(e.get("id") == entry_id for e in p.get("nav") or ())),
            None,
        )
        if owner is None or _version_tuple(owner.get("version", "0")) < _version_tuple(since):
            return ()
    return tuple(mount.get("page_slots", ()))


def nav_entry_paths(route_plan: dict) -> dict[str, str]:
    """Every routed nav entry's absolute path, as the route plan mounts it —
    ``/login`` stays itself, an ``/app`` child becomes ``/app/<path>``."""
    paths = {r["entry"]["id"]: r["path"] for r in route_plan["absolute_routes"]}
    for child in route_plan["app_children"]:
        paths[child["entry"]["id"]] = f'/app/{child["path"]}'
    return paths


def _jsx_props(props: dict | None) -> str:
    out = []
    for name, value in (props or {}).items():
        if isinstance(value, bool):
            literal = "true" if value else "false"
        else:
            literal = json.dumps(value)
        out.append(f" {name}={{{literal}}}")
    return "".join(out)


def render_embeds_generated_tsx(
    filled: dict[str, list[dict]], paths: dict[str, str], *, guest_variants: bool = False,
) -> tuple[str, list[str]]:
    """``frontend/src/embeds.generated.tsx`` — one component per filled slot
    (composition spec §4 step 6). Each embed is imported from
    ``<package>/<subpath>`` and mounted with its declared ``props``; an embed
    that ``opens`` a nav entry gets ``onOpen`` navigating to that entry's
    path in this project's route plan.

    Returns the source and the notes for any ``opens`` the plan cannot route
    (the embed then mounts without ``onOpen`` rather than with a dead link).
    """
    notes: list[str] = []
    imports: dict[str, set[str]] = {}
    openers: list[str] = []
    components: list[str] = []
    needs_navigate = False

    variants: list[tuple[str, str, list[dict]]] = []
    for slot, embeds in filled.items():
        variants.append((slot, slot_component_name(slot), embeds))
        guest = [e for e in embeds if e.get("surface", "any") != "member"]
        if guest_variants and guest:
            variants.append((slot, slot_component_name(slot) + "Guest", guest))
    seen_openers: set[str] = set()
    for slot, component, embeds in variants:
        body: list[str] = []
        for embed in embeds:
            comp = embed["component"]
            imports.setdefault(f'{react_package(embed)}/{comp["subpath"]}', set()).add(
                comp["export"]
            )
            element = f'<{comp["export"]}{_jsx_props(embed.get("props"))} />'
            target = embed.get("opens")
            if target:
                path = paths.get(target)
                if path is None:
                    notes.append(
                        f"embed {embed['id']} opens {target}, which this project "
                        "does not route; it is mounted without onOpen"
                    )
                else:
                    needs_navigate = True
                    opener = f'{_pascal(embed["id"])}Embed'
                    if opener in seen_openers:
                        element = f"<{opener} />"
                        body.extend([
                            f'      <span data-testid="embed-{embed["id"]}">',
                            f"        {element}",
                            "      </span>",
                        ])
                        continue
                    seen_openers.add(opener)
                    openers.extend([
                        f"function {opener}(): ReactElement {{",
                        "  const navigate = useNavigate();",
                        "  return (",
                        f'    <{comp["export"]}{_jsx_props(embed.get("props"))}',
                        "      onOpen={() => {",
                        f"        void navigate({json.dumps(path)});",
                        "      }}",
                        "    />",
                        "  );",
                        "}",
                        "",
                    ])
                    element = f"<{opener} />"
            body.extend([
                f'      <span data-testid="embed-{embed["id"]}">',
                f"        {element}",
                "      </span>",
            ])
        label = "" if component == slot_component_name(slot) else " (what a guest may see)"
        components.extend([
            f"/** The `{slot}` slot{label}. */",
            f"export function {component}(): ReactElement {{",
            "  return (",
            "    <>",
            *body,
            "    </>",
            "  );",
            "}",
            "",
        ])

    lines = [
        "/**",
        " * GENERATED — the shell's slot contents for this composition",
        " * (stapel.composition.json). Each embed is declared by its own pair",
        " * under `embeds` in its nav manifest; change the selection with",
        " * --modules / --shell / --slot and re-scaffold rather than editing here.",
        " */",
        'import type { ReactElement } from "react";',
    ]
    if needs_navigate:
        lines.append('import { useNavigate } from "react-router";')
    for module, names in imports.items():
        lines.append(f'import {{ {", ".join(sorted(names))} }} from "{module}";')
    lines.append("")
    lines.extend(openers)
    lines.extend(components)
    return "\n".join(lines), list(dict.fromkeys(notes))


# ``frontend/src/ProtectedRoute.tsx`` — plain project source. Gates "/app" on
# `@stapel/core`'s `useActiveSessionStatus`, the three-state answer: a
# two-state "authenticated" (auth-react's session `status`) counts a guest
# session minted by an anonymous action as signed in, which let a guest into
# the member area and bounced them away from sign-in.
PROTECTED_ROUTE_TSX = """\
import type { ReactElement, ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useActiveSessionStatus } from "@stapel/core";

/**
 * Gates the member area ("/app") on the session's three-state status:
 *  - still restoring (or no session module) -> render nothing, no flash of
 *    a sign-in redirect before the real answer is known;
 *  - signed in -> the screens;
 *  - anyone else -> sign-in, with the way back. A guest session minted by
 *    an anonymous action (add to cart) is "anyone else": it holds no account.
 */
export function ProtectedRoute({ children }: { children: ReactNode }): ReactElement | null {
  const status = useActiveSessionStatus();
  const location = useLocation();

  if (status === null || status === "initializing") return null;
  if (status !== "authenticated") {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <>{children}</>;
}
"""

# ``frontend/stapel.nav.json`` — the project-root nav override file
# (deep-merge-over-default, same convention as `stapel.theme.json`): empty
# by default, the architect/advisor override channel `resolveNav` (via
# nav.generated.ts) reads at runtime to flip a menu entry's visibility/order
# without touching generated code. Schema: `NavOverridesFile` from
# `@stapel/shell-react` — `{"overrides": {"<entry-id>": {"menuVisible"?:
# bool, "order"?: number}}}`.
STAPEL_NAV_JSON = """\
{
  "overrides": {}
}
"""



# ``frontend/src/__tests__/nav.test.ts`` — the nav gate: every destination
# the member menu offers is a mounted route. A nav entry without a route is a
# tab into a 404; this is the check that the generated route tree and the
# generated nav agree, run by `npm test`.
NAV_GATE_TEST_TS = """\
// @vitest-environment jsdom
/**
 * GENERATED — the nav gate: every destination the member menu offers is a
 * mounted route. Add your own screens to routes.tsx and the nav together.
 */
import { describe, expect, it } from "vitest";
import type { RouteObject } from "react-router";
import type { ResolvedNavEntry } from "@stapel/shell-react";
import { RESOLVED_NAV } from "../nav.generated.js";
import { router } from "../routes.js";

function mountedPaths(routes: readonly RouteObject[], prefix = ""): Set<string> {
  const out = new Set<string>();
  for (const route of routes) {
    const here =
      route.path === undefined
        ? prefix
        : route.path.startsWith("/")
          ? route.path
          : `${prefix.replace(/\\/$/, "")}/${route.path}`;
    if (route.path !== undefined || route.index === true) out.add(here);
    for (const child of mountedPaths(route.children ?? [], here)) out.add(child);
  }
  return out;
}

function flatten(entries: readonly ResolvedNavEntry[], parent = "/app"): string[] {
  return entries.flatMap((entry) => {
    const path = entry.linkPath.startsWith("/")
      ? entry.linkPath
      : `${parent}/${entry.linkPath}`;
    return [path, ...flatten(entry.children ?? [], path)];
  });
}

describe("nav gate", () => {
  it("mounts a route for every menu destination", () => {
    const mounted = mountedPaths(router.routes);
    const linked = flatten(RESOLVED_NAV);
    expect(linked.length).toBeGreaterThan(0);
    expect(linked.filter((path) => !mounted.has(path))).toEqual([]);
  });
});
"""


# The nav gate plus the slot assertion, used only when the scaffold wrote
# `embeds.generated.tsx`: every slot the composition fills has its component.
NAV_GATE_EMBEDS_TEST_TS = NAV_GATE_TEST_TS.replace(
    'import { router } from "../routes.js";\n',
    'import { router } from "../routes.js";\n'
    'import * as embeds from "../embeds.generated.js";\n'
    'import composition from "../../stapel.composition.json";\n',
).replace(
    "    expect(linked.filter((path) => !mounted.has(path))).toEqual([]);\n  });\n",
    "    expect(linked.filter((path) => !mounted.has(path))).toEqual([]);\n  });\n"
    "\n"
    '  it("exports a component for every slot the composition fills", () => {\n'
    "    const exported: Record<string, unknown> = { ...embeds };\n"
    "    const component = (slot: string): string =>\n"
    "      slot\n"
    "        .split(/[._-]/)\n"
    "        .map((part) => part.charAt(0).toUpperCase() + part.slice(1))\n"
    '        .join("");\n'
    "    const filled = Object.keys(composition.shell.slots);\n"
    "    expect(filled.length).toBeGreaterThan(0);\n"
    "    expect(\n"
    '      filled.filter((slot) => typeof exported[component(slot)] !== "function")\n'
    "    ).toEqual([]);\n"
    "  });\n",
)



VITE_ENV_D_TS = """\
/// <reference types="vite/client" />
"""

# §68 neutral colour-role dictionary — this project's OWN copy of
# @stapel/tokens' `theme.default.json` (a host deep-merges its file OVER the
# package default; touching only e.g. `ramps.brand` still gets every other
# role). Neutral on purpose: roles are named for MEANING (surface/text/
# border/brand/link + success/warning/error/info), never for one particular
# design system's own vocabulary — antd, MUI and Tailwind bridges each
# translate the SAME roles into their own theme fields (see
# docs/pending/color-token-matrix.md). Hex is legal ONLY inside `ramps`;
# every `core` role is exactly a {light,dark} pair of `<ramp>.<step>` refs.
# `brand` is this project's default action colour (e.g. antd's
# colorPrimary / a primary button's background) — re-theme by editing the
# `ramps`/`core` entries below and regenerating (`npm run gen:tokens` in
# frontend/, or the `tokens-check` pre-commit hook on the next commit).
from ._theme_presets import render_theme_json as _render_theme_json  # noqa: E402

# `{{TITLE}}` stays a token: the default-preset theme, rendered per project.
THEME_JSON = _render_theme_json("{{TITLE}}")

# `reserved-paths.json` lives at the PROJECT root (one level up from
# frontend/) — stapel/no-reserved-backend-route's zero-config discovery only
# walks up looking for a pnpm-workspace.yaml/pnpm-lock.yaml marker, which a
# stapel monolith isn't, so it never finds it without this override
# (AGENTS.md's `cd frontend && npx eslint .` always runs with frontend/ as
# cwd — the relative path below resolves against THAT, per the plugin's own
# readFileSync(settings.reservedPathsFile) contract, not against this file's
# location). See create_project._write_reserved_paths_json and
# stapel-react/packages/eslint-plugin's README "reserved-paths.json" section
# for the schema both sides agree on.
ESLINT_CONFIG_JS = """\
// GENERATED — the frontend guardrails (@stapel/eslint-plugin) plus the
// TypeScript parser they need. Every stapel rule runs at ERROR: the strict
// preset, then any stapel rule still at "warn" (or in no preset) is raised.
// A rule only another UI paradigm's preset turns on (the tailwind preset's
// class-string grading) stays off: this project's paradigm is the strict one.
// Project-specific rules belong in an entry you add at the end.
import js from "@eslint/js";
import tseslint from "typescript-eslint";
import stapel from "@stapel/eslint-plugin";

const SOURCE = ["**/*.{ts,tsx,js,jsx,mjs}"];

function raiseToError(value) {
  if (value === "warn" || value === 1) return "error";
  if (Array.isArray(value) && (value[0] === "warn" || value[0] === 1)) {
    return ["error", ...value.slice(1)];
  }
  return value;
}

const strict = stapel.configs.strict.map((block) =>
  block.rules === undefined
    ? block
    : {
        ...block,
        rules: Object.fromEntries(
          Object.entries(block.rules).map(([name, value]) => [
            name,
            name.startsWith("stapel/") ? raiseToError(value) : value,
          ])
        ),
      }
);

const configured = new Set(strict.flatMap((block) => Object.keys(block.rules ?? {})));
const otherParadigm = new Set(
  Object.entries(stapel.configs)
    .filter(([name]) => name !== "strict" && name !== "recommended")
    .flatMap(([, preset]) => (Array.isArray(preset) ? preset : [preset]))
    .flatMap((block) => Object.keys(block.rules ?? {}))
    .filter((name) => !configured.has(name))
);
const unconfigured = Object.keys(stapel.rules)
  .map((name) => `stapel/${name}`)
  .filter((name) => !configured.has(name) && !otherParadigm.has(name));

export default tseslint.config(
  // JSON is ignored: the preset's raw-token carve-out globs pull
  // `*.theme.json` into the lint set; generated files are gated by their own
  // --check.
  {
    ignores: ["dist/**", "node_modules/**", "src/stapel-tokens/**", "**/*.json"],
  },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...strict,
  {
    files: SOURCE,
    rules: Object.fromEntries(unconfigured.map((name) => [name, "error"])),
  },
  {
    settings: {
      stapel: {
        reservedPathsFile: "../reserved-paths.json",
      },
    },
  },
);
"""



def render_index_page_tsx(
    component: str,
    testid: str,
    *,
    import_prefix: str = "./",
    section: str | None = None,
    has_accounts: bool = False,
    sign_in_path: str | None = None,
    has_pitch: bool = False,
    staff_tree: bool = False,
) -> str:
    """A real index page built from the plan, never instructions to a developer.

    ``section=None`` is the home: the product's title, its one-line pitch when
    the composition gives one, the sign-in entry for a guest, and a link to
    each top destination the visitor's menu shows. A section (``account.root``,
    ``admin.root``) lists the screens under it. Where there is nothing to link
    the page is an empty state the visitor can read. The destinations come from
    the same resolved trees the chrome draws (``nav.generated.ts``), so a
    regenerated menu changes this page with it.
    """
    home = section is None
    key = "landing" if home else section.split(".")[0]
    trees = ["RESOLVED_NAV_GUEST"]
    if has_accounts:
        trees.append("RESOLVED_NAV_MEMBER")
    if section == "admin.root" and staff_tree:
        tree_expr = "RESOLVED_NAV_STAFF"
        trees = ["RESOLVED_NAV_STAFF"]
    elif home and has_accounts:
        tree_expr = "member ? RESOLVED_NAV_MEMBER : RESOLVED_NAV_GUEST"
    elif has_accounts:
        tree_expr = "RESOLVED_NAV_MEMBER"
        trees = ["RESOLVED_NAV_MEMBER"]
    else:
        tree_expr = "RESOLVED_NAV_GUEST"
    sign_in = home and has_accounts and sign_in_path is not None
    core = ["useT"] + (["useActiveSessionStatus"] if home and has_accounts else [])
    antd = ["Card", "Empty", "Flex", "Typography"] + (["Button"] if sign_in else [])
    if home:
        pick = ('  const destinations = nav.filter(\n'
                '    (entry) => entry.id !== "account.root" && entry.id !== "admin.root"\n'
                '  );')
        empty_key = "homeTitle"
        empty_detail = "homeBody"
    else:
        pick = (f'  const destinations =\n'
                f'    nav.find((entry) => entry.id === {json.dumps(section)})?.children ?? [];')
        empty_key = f"{key}Body"
        empty_detail = None
    lines = [
        "/**",
        f" * GENERATED at scaffold time, then yours — the {'home page' if home else section + ' index'}.",
        " * It is built from the app's resolved navigation (src/nav.generated.ts), so",
        " * every link here is a destination the menu also offers. Replace it with",
        " * richer content whenever you like; keep the root data-testid and the h1.",
        " */",
        'import type { ReactElement } from "react";',
        f'import {{ {", ".join(sorted(antd))} }} from "antd";',
        'import { Link } from "react-router";',
        f'import {{ {", ".join(sorted(core))} }} from "@stapel/core";',
        f'import {{ {", ".join(trees)} }} from "{import_prefix}nav.generated.js";',
        f'import {{ STOREFRONT_I18N_KEYS }} from "{import_prefix}i18n/keys.js";',
        "",
    ]
    if home:
        lines.append(f"/** The composition gives a one-line pitch: {'yes' if has_pitch else 'no'}. */")
        lines.append(f"const HAS_PITCH = {'true' if has_pitch else 'false'};")
    if sign_in:
        lines.append(f"const SIGN_IN_PATH = {json.dumps(sign_in_path)};")
    lines += [
        "",
        f"export function {component}(): ReactElement {{",
        "  const t = useT();",
    ]
    if home and has_accounts:
        lines.append('  const member = useActiveSessionStatus() === "authenticated";')
    lines.append(f"  const nav = {tree_expr};")
    lines.append(pick)
    lines += [
        "  return (",
        f'    <Flex vertical gap="large" data-testid="{testid}">',
        "      <div>",
        f"        <Typography.Title level={{1}}>{{t(STOREFRONT_I18N_KEYS.{key}Title)}}</Typography.Title>",
    ]
    if home:
        lines.append("        {HAS_PITCH ? (")
        lines.append("          <Typography.Paragraph>{t(STOREFRONT_I18N_KEYS.landingBody)}</Typography.Paragraph>")
        lines.append("        ) : null}")
        if sign_in:
            lines.append("        {member ? null : (")
            lines.append('          <Link to={SIGN_IN_PATH} data-testid="landing-cta">')
            lines.append('            <Button type="primary">{t(STOREFRONT_I18N_KEYS.landingCta)}</Button>')
            lines.append("          </Link>")
            lines.append("        )}")
    lines += [
        "      </div>",
        "      {destinations.length === 0 ? (",
        "        <Empty",
        f"          description={{t(STOREFRONT_I18N_KEYS.{empty_key})}}",
        f'          data-testid="{testid}-empty"',
        "        >",
    ]
    if empty_detail:
        lines.append(f"          <Typography.Text type=\"secondary\">{{t(STOREFRONT_I18N_KEYS.{empty_detail})}}</Typography.Text>")
    lines += [
        "        </Empty>",
        "      ) : (",
        f'        <Flex wrap gap="middle" data-testid="{testid}-destinations"'
        + (' aria-label={t(STOREFRONT_I18N_KEYS.homeBrowse)}' if home else "") + ">",
        "          {destinations.map((entry) => (",
        "            <Link key={entry.id} to={entry.linkPath} data-testid={`destination-${entry.id}`}>",
        "              <Card hoverable size=\"small\">",
        "                {t(entry.labelKey)}",
        "              </Card>",
        "            </Link>",
        "          ))}",
        "        </Flex>",
        "      )}",
        "    </Flex>",
        "  );",
        "}",
        "",
    ]
    return "\n".join(lines)



# ``frontend/src/AdminGate.tsx`` — the staff gate over the `/app/admin`
# section. Emitted only when auth is wired, because `user.is_staff` (from
# @stapel/auth-react's session) is the only staff fact this container has;
# without it the routes stay behind ProtectedRoute and each pane refuses on its
# own. It REFUSES BY NAME rather than hiding or redirecting: a menu entry that
# vanishes teaches nobody the screen exists, and a redirect to sign-in tells a
# signed-in person they are signed out.
ADMIN_GATE_APP_TSX = """\
import type { ReactElement, ReactNode } from "react";
import { useT } from "@stapel/core";
import { cssVar } from "@stapel/tokens";
import { useAuthSessionState } from "@stapel/auth-react";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

/**
 * GENERATED — staff gate for the admin section (`/app/admin/...`).
 * Inside "/app", so a settled member is already established; the remaining
 * question is whether this member operates the product.
 */
export function AdminGate({ children }: { children: ReactNode }): ReactElement {
  const { user } = useAuthSessionState();
  const t = useT();
  if (user?.is_staff === true) return <>{children}</>;
  return (
    <section
      style={{
        padding: "2rem",
        background: cssVar("surface"),
        color: cssVar("text"),
      }}
      data-testid="admin-gate-refusal"
    >
      <h1 style={{ margin: 0 }}>{t(STOREFRONT_I18N_KEYS.adminRefusedTitle)}</h1>
      <p style={{ color: cssVar("text-muted"), maxWidth: "32rem" }}>
        {t(STOREFRONT_I18N_KEYS.adminRefusedBody)}
      </p>
    </section>
  );
}
"""

GITIGNORE = """\
node_modules/
# pnpm puts its store at the root of the local stack's bind mount.
.pnpm-store/
dist/
.env
.env.local
*.log
"""

# The one-shot publish step, run inside the `export` stage. Not a one-liner in
# CMD any more, because the thing it replaced was a one-liner with two real
# defects (verdict 2026-08-05, tasks/fable/frontend-delivery-split-repo.md):
#
#   rm -rf /output/* && cp -r dist/. /output/
#
#   1. The window between `rm` and the end of `cp` is seconds long, and during
#      it the site 404s. Not theoretical — it is every deploy.
#   2. It DELETES the previous build's hashed assets. Vite's chunks are
#      content-addressed, so a tab that was open before the deploy asks for a
#      chunk that no longer exists and dies with a chunk-load error. The user
#      sees a broken app, not a new one.
#
# So: each build lands in its own directory and `current` is repointed at it,
# with the previous FRONTEND_KEEP_PREVIOUS builds left in place so open tabs
# keep resolving their chunks.
#
# Honest limit: `ln -sfn` is unlink+symlink, not a rename — there IS a
# sub-millisecond window where `current` does not exist. That is not zero, and
# this comment is not going to claim it is. It replaces a multi-second window
# with a sub-millisecond one; making it truly atomic needs `mv -T`, which
# busybox (alpine) does not reliably provide.
FRONTEND_PUBLISH_SH = """\
#!/bin/sh
# Publish dist/ into the volume mounted at /output. See the Dockerfile comment.
set -eu

OUT="${OUTPUT_DIR:-/output}"
KEEP="${FRONTEND_KEEP_PREVIOUS:-2}"
BUILD_ID="${BUILD_ID:-$(date -u +%Y%m%d%H%M%S)}"

if [ ! -d dist ]; then
    echo "frontend-publish: no dist/ — the build stage produced nothing" >&2
    exit 1
fi

mkdir -p "$OUT/$BUILD_ID"
cp -R dist/. "$OUT/$BUILD_ID/"

# Repoint. Old builds stay until pruned below, so a browser tab that loaded the
# previous index.html can still fetch its chunks.
ln -sfn "$BUILD_ID" "$OUT/current"

# Prune: keep the newest $KEEP builds BESIDES the live one. Never touch
# `current` itself, and never fail the deploy over a prune error.
if [ "$KEEP" -ge 0 ] 2>/dev/null; then
    ls -1t "$OUT" 2>/dev/null \\
        | grep -v '^current$' \\
        | tail -n "+$((KEEP + 2))" \\
        | while read -r old; do
            [ -d "$OUT/$old" ] && rm -rf "$OUT/$old" || true
        done
fi

echo "frontend-publish: $OUT/current -> $BUILD_ID"
"""

# Multi-stage: `build` produces the static bundle; `export` is the one-shot
# stage docker-compose.yml (prod) runs to publish it into the frontend-dist
# volume nginx serves from. This image is never a long-lived service.
#
# In split-repo (microservice) projects this same image is what the frontend
# repo PUBLISHES to a registry under an immutable `sha-<gitsha>` tag — the
# backend's compose pulls it by that pin instead of building it. It carries the
# dist and the publish step, deliberately NOT an nginx: the project's own nginx
# stays the single boundary owning reserved paths, TLS, the proxy table and the
# cache canon.
# Without this, `COPY . .` drags node_modules (a host-built tree, wrong
# platform, hundreds of MB) and a stale local dist/ into the image — the stale
# dist being the nastier of the two, since the publish step would ship it if
# the build ever failed to overwrite it.
DOCKERIGNORE = """\
node_modules
dist
.git
.env
.env.*
*.log
coverage
.DS_Store
"""

DOCKERFILE_TEMPLATE = """\
FROM node:22-alpine AS build
WORKDIR /app
{{INSTALL}}
COPY . .
RUN {{BUILD_CMD}}

# Prod canon (§57): `docker compose run --rm frontend-build` (or the one-shot
# service in docker-compose.yml) publishes dist/ into whatever is mounted at
# /output — the frontend-dist volume the main nginx mounts read-only.
FROM build AS export
COPY frontend-publish.sh /usr/local/bin/frontend-publish
RUN chmod +x /usr/local/bin/frontend-publish
CMD ["/usr/local/bin/frontend-publish"]
"""

# Install steps per package manager. The LOCKFILE decides — writing `npm
# install` into a repo whose lockfile is pnpm's does not fail loudly, it
# silently resolves a DIFFERENT dependency tree than every developer has, and
# the image you ship stops matching the app anyone tested.
_INSTALL_STEPS = {
    "npm": "COPY package*.json ./\nRUN npm ci",
    # `dangerouslyAllowAllBuilds` looks alarming and is the correct call here:
    # pnpm 10 refuses dependency lifecycle scripts unless the repo lists them
    # in `pnpm.onlyBuiltDependencies`, and a Docker build cannot answer the
    # interactive `pnpm approve-builds` prompt — the install just exits 1
    # (ERR_PNPM_IGNORED_BUILDS; measured on a client frontend, where esbuild
    # and @tailwindcss/oxide both need theirs). Those same scripts already run
    # on every developer's machine — esbuild without its postinstall has no
    # binary and the app does not build at all — so allowing them in the build
    # container REPRODUCES the local situation rather than widening trust.
    # A repo that wants a narrower answer declares `onlyBuiltDependencies` in
    # package.json; this line then changes nothing.
    "pnpm": (
        "RUN corepack enable && pnpm config set dangerouslyAllowAllBuilds true\n"
        "COPY package.json pnpm-lock.yaml ./\n"
        "RUN pnpm install --frozen-lockfile"
    ),
    "yarn": (
        "RUN corepack enable\n"
        "COPY package.json yarn.lock ./\n"
        "RUN yarn install --immutable"
    ),
}
_BUILD_CMDS = {"npm": "npm run build", "pnpm": "pnpm build", "yarn": "yarn build"}


def detect_package_manager(repo) -> str:
    """npm | pnpm | yarn, from the lockfile actually committed."""
    if (repo / "pnpm-lock.yaml").is_file():
        return "pnpm"
    if (repo / "yarn.lock").is_file():
        return "yarn"
    return "npm"


def render_dockerfile(package_manager: str = "npm") -> str:
    if package_manager not in _INSTALL_STEPS:
        raise ValueError(f"unknown package manager: {package_manager!r}")
    return DOCKERFILE_TEMPLATE.replace(
        "{{INSTALL}}", _INSTALL_STEPS[package_manager]
    ).replace("{{BUILD_CMD}}", _BUILD_CMDS[package_manager])


# The scaffold's own frontend is pnpm: package.json names the version in
# `packageManager`, pnpm-workspace.yaml carries the build-script allowlist, and
# this image installs the same pnpm. No lockfile exists at scaffold time (the
# generator does not resolve the tree), so the install is frozen exactly when
# the project has committed one; `npm ci` without package-lock.json can only
# fail.
SCAFFOLD_PNPM_VERSION = "11.9.0"

DOCKERFILE = DOCKERFILE_TEMPLATE.replace(
    "{{INSTALL}}",
    f"RUN npm install -g pnpm@{SCAFFOLD_PNPM_VERSION}\n"
    "COPY package.json pnpm-workspace.yaml pnpm-lock.yaml* ./\n"
    "RUN if [ -f pnpm-lock.yaml ]; then pnpm install --frozen-lockfile; "
    "else pnpm install; fi",
).replace("{{BUILD_CMD}}", "pnpm build")

# pnpm >= 10 refuses dependency build scripts no allowlist names and exits 1
# (ERR_PNPM_IGNORED_BUILDS). esbuild's postinstall fetches the binary Vite
# runs, so without this entry the generated frontend neither installs nor
# builds.
#
# pnpm 11 defaults `minimumReleaseAge` to a day and `--frozen-lockfile` holds
# every lockfile entry to it (ERR_PNPM_MINIMUM_RELEASE_AGE_VIOLATION). Only our
# own scope is exempt. Never write `minimumReleaseAge` here: an explicit value
# also turns on strict mode for a plain `pnpm install`.
PNPM_WORKSPACE_YAML = """\
allowBuilds:
  esbuild: true
# Stapel's own packages are released and consumed the same day.
# pnpm's release-age rule stays in force for every other dependency.
minimumReleaseAgeExclude:
  - '@stapel/*'
"""

README_MD = """\
# {{SLUG}}-frontend

Vite + React + TypeScript, scaffolded by `stapel-create-project` (§57 dev/prod
compose + nginx canon).

## Dev

`docker compose -f docker-compose.local.yml up` starts this alongside the
backend and local-nginx — local-nginx routes the reserved backend namespace
(`/{{SLUG}}/`, `/staticfiles/`, `/media/`) to Django and everything else to
this Vite dev server (logs visible via `docker compose logs -f frontend`).

Running `pnpm install && pnpm dev` standalone (no local-nginx) also works —
see `vite.config.ts`'s own dev-server proxy, pointed at `VITE_BACKEND_TARGET`
(env var, compose-network default, override in `.env` for a native backend).

The package manager is pnpm (`packageManager` in package.json). Commit the
`pnpm-lock.yaml` your first install writes: the Dockerfile installs with
`--frozen-lockfile` whenever one is present.

## Prod

`docker compose build frontend-build && docker compose run --rm frontend-build`
(also wired as a normal `docker compose up` dependency) builds this app and
copies `dist/` into the `frontend-dist` volume; the project's nginx then
serves it as static files with an SPA fallback (`try_files ... /index.html`),
same container that already serves `/staticfiles/`, `/media/` and proxies the
backend's own `/{{SLUG}}/` routes — see the project root README and
`service-configs/nginx/nginx.conf`.

## Reserved namespace — do not claim these routes

The backend owns `/{{SLUG}}/*`, `/admin/*`, `/staticfiles/*`, `/media/*` AND
every selected stapel module's own prefix — the full generated list is the
proxy table in `vite.config.ts` (kept in lockstep with nginx; both are
emitted from the project's lib selection). This app's own client-side router
must not define a route under any of those prefixes.
"""


# ---------------------------------------------------------------------------
# Public surface — the storefront container's SOURCE half
# (the public-storefront spec §3.3 / §6.1; emitted by
# ``stapel-frontend-repo-init --surface public``)
#
# The monolith scaffold above puts a frontend INSIDE the project. A
# microservice fleet's frontend lives in its own repository — that is what
# makes it a microservice fleet — and until now this toolchain wrote only the
# DELIVERY half into that repo (Dockerfile + publish script + CI job) and not
# one line of React. The renderers below are the missing half, and they are
# renderers in THIS module rather than a second generator on purpose: a
# storefront and a monolith frontend disagree about chrome and about who may
# see which screen, and about nothing else. Two generators would have to agree
# about the rest by hand, forever.
# ---------------------------------------------------------------------------

# The container's own nav entry for the member area. It cannot come from a
# pair (no module owns "the account section"), and it cannot come from
# `stapel.nav.json` either: `NavOverridesFile` carries exactly `menuVisible`
# and `order` per existing id, so an override file can retune an entry and
# can never ADD one. So the container contributes its own one-entry
# `PackageNavManifest` — which is also what makes `listings.mine` /
# `listings.favorites` (both `placement.parentId === "account.root"`) resolve
# instead of being dropped as orphans. The override file still gets an
# `account.root` stanza, so the tuning channel spec §5.2 asks for is real.
ACCOUNT_ROOT_ENTRY = {
    "id": "account.root",
    "labelKey": "storefront.nav.account",
    "icon": "UserOutlined",
    "route": {"path": "/account"},
    "component": {"export": "AccountHome", "subpath": "."},
    "placement": {"level": "top"},
    "menuVisibleDefault": True,
    "requiresAuth": True,
    "surface": "member",
    "order": 100,
}

# The container's own ADMIN root — the twin of the above, and the fix for the
# shared-layer audit's Q3 finding: `admin.root` was declared by NOBODY (no
# pair's nav-manifest, no container), so gdpr's `admin.privacy` and video's
# `admin.usage` were dropped as orphans in every generated container and two
# real screens vanished without a log. It is added only when a selected pair
# actually hangs a screen from it: an empty "Admin" tab is its own defect.
#
# `surface: "member"` and not a third surface: staff-ness is a MANDATE, checked
# by the screen itself, and the fleet rule is that a staff-only screen is
# reachable and REFUSES BY NAME rather than being hidden.
ADMIN_ROOT_ENTRY = {
    "id": "admin.root",
    "labelKey": "shell.nav.admin",
    "icon": "AuditOutlined",
    "route": {"path": "/admin"},
    "component": {"export": "AdminHome", "subpath": "."},
    "placement": {"level": "top"},
    "menuVisibleDefault": True,
    "requiresAuth": True,
    "surface": "member",
    "order": 110,
}

# NAV_ENTRY_MOUNTS is a view: composition/react/mounts.py (REACT_MOUNTS) plus
# the neutral page slots (composition.react.registry.nav_entry_mounts).


def public_nav_pairs(entries: list[dict]) -> list[dict]:
    """The selected pairs that contribute nav entries, in registry order.
    A pair with no nav manifest (cdn, reviews, attributes — each for a reason
    recorded in its own spec section) contributes providers and i18n and no
    routes; that is not an omission to repair here."""
    return [e for e in entries if e.get("nav")]


def public_nav_manifests(nav_pairs: list[dict], *, app_package: str) -> list[dict]:
    """`INSTALLED_NAV_MANIFESTS` for the container: every selected pair's
    mirrored manifest PLUS the container's own one-entry manifest carrying
    `account.root` (see ACCOUNT_ROOT_ENTRY)."""
    manifests = [
        {"package": pair["package"], "version": pair["version"], "entries": pair["nav"]}
        for pair in nav_pairs
    ]
    entries = [ACCOUNT_ROOT_ENTRY]
    # `admin.root` joins only when a selected pair hangs a screen from it —
    # otherwise the container would grow an Admin tab leading to nothing.
    if "admin.root" in parent_roots_needed(nav_pairs):
        entries.append(ADMIN_ROOT_ENTRY)
    manifests.append(
        {"package": app_package, "version": "0.0.0", "entries": entries}
    )
    return manifests


def build_public_route_plan(manifests: list[dict], *, declared: set[str] | None = None) -> dict:
    """The public container's route tree, as pure data.

    Mirrors `resolveNav`'s own rules (orphan submenu entries are DROPPED, tops
    sort by `(order, id)`) and adds the one rule that is the public
    container's own: the SURFACE decides which side of the member gate a route
    lands on, and an entry's path shape decides where it hangs.

      * `surface: "public"`, absolute path  -> a sibling under the shell.
      * `surface: "member"`, absolute path  -> a sibling under the shell, but
        inside `<MemberGate>` (e.g. `/new` — composing a listing is not a
        `/account` screen, yet it is nobody's business but a member's).
      * `surface: "member"`, relative path  -> a child of `/account`.
      * `account.root` itself                -> the `/account` route, with its
        own component as that route's INDEX.
      * a submenu entry                      -> a child of its parent's path.

    A route also carries its own ``requiresAuth``: `surface` says who may be
    SHOWN a door, `requiresAuth` says whether opening it needs a session, and
    the two are independent (auth.qr_confirm is `surface: "public"` AND
    `requiresAuth: true` — a signed-in phone confirming a signed-out desktop).
    A public-surface route that requires a session is mounted inside the gate;
    the audit found it mounted for anonymous visitors because the flag was
    emitted into the manifest and read by nobody.

    Returns ``{"public": [...], "member_absolute": [...],
    "account_children": [...], "account_entry": <entry|None>}`` where each
    route is ``{"path": str, "entry": entry, "requiresAuth": bool}``. `entry`
    carries a `"_package"` key for the import the renderer emits.
    """
    all_entries = [
        {**entry, "_package": m["package"]} for m in manifests for entry in m["entries"]
    ]
    validate_nav_entries(all_entries, declared=declared)
    tops = {e["id"]: e for e in all_entries if e["placement"]["level"] == "top"}
    children_by_parent: dict[str, list[dict]] = {}
    for e in all_entries:
        if e["placement"]["level"] != "submenu":
            continue
        parent_id = e["placement"].get("parentId")
        if parent_id is None or parent_id not in tops:
            continue  # orphan — dropped, not thrown (mirrors resolveNav)
        children_by_parent.setdefault(parent_id, []).append(e)

    surface_of = nav_entry_surface

    def _route(path: str, entry: dict) -> dict:
        # `gate` names the EXTRA gate a route needs beyond its surface. Today
        # one value: the admin subtree, where the container knows the person is
        # a member and the screen still belongs to staff. It is a route fact,
        # decided here once, rather than a string the renderer re-derives from
        # a path.
        admin = (
            entry["id"] == ADMIN_ROOT_ENTRY["id"]
            or entry.get("placement", {}).get("parentId") == ADMIN_ROOT_ENTRY["id"]
        )
        return {
            "path": path,
            "entry": entry,
            "requiresAuth": bool(entry.get("requiresAuth")),
            "gate": "admin" if admin else None,
        }

    public: list[dict] = []
    member_absolute: list[dict] = []
    account_children: list[dict] = []
    account_entry: dict | None = None

    def kids(entry_id: str) -> list[dict]:
        return sorted(children_by_parent.get(entry_id, []), key=lambda e: (e["order"], e["id"]))

    for top in sorted(tops.values(), key=lambda e: (e["order"], e["id"])):
        path = top["route"]["path"]
        surface = surface_of(top)
        if top["id"] == ACCOUNT_ROOT_ENTRY["id"]:
            account_entry = top
            for child in kids(top["id"]):
                account_children.append(_route(child["route"]["path"], child))
            continue
        if path.startswith("/"):
            bucket = public if surface == "public" else member_absolute
            bucket.append(_route(path, top))
            for child in kids(top["id"]):
                bucket.append(_route(f'{path}/{child["route"]["path"]}', child))
            continue
        # A relative path under a PUBLIC surface has no parent to be relative
        # to on a storefront (there is no "/app"): it becomes a root-level
        # sibling. A member one is a child of /account.
        if surface == "public":
            public.append(_route(f"/{path}", top))
            for child in kids(top["id"]):
                public.append(_route(f'/{path}/{child["route"]["path"]}', child))
        else:
            account_children.append(_route(path, top))
            for child in kids(top["id"]):
                account_children.append(_route(f'{path}/{child["route"]["path"]}', child))

    return {
        "public": public,
        "member_absolute": member_absolute,
        "account_children": account_children,
        "account_entry": account_entry,
    }


# The container's OWN i18n copy. English only, and that is a boundary
# decision rather than a shortcut: chrome copy belongs to the library (each
# pair ships `./i18n/ru`, `./i18n/es`), while a storefront's own sentences are
# PRODUCT copy — inventing translations for them here would put a product's
# voice inside a code generator. `--locale ru` therefore registers each pair's
# real catalogue AND registers this English floor under the same locale, so a
# key always resolves to a sentence rather than to a raw key.
STOREFRONT_I18N_EN: dict[str, str] = {
    "storefront.landing.title": "Welcome",
    # The product's one-line pitch (composition `pitch`); empty = not drawn.
    "storefront.landing.body": "",
    "storefront.landing.cta": "Get started",
    "storefront.nav.account": "Account",
    "shell.nav.admin": "Admin",
    "storefront.admin.title": "Admin",
    "storefront.admin.body": "There are no admin screens in this app yet.",
    "storefront.home.title": "Nothing to browse yet",
    "storefront.home.body": "New items appear here as soon as they are published.",
    "storefront.home.browse": "Where to go",
    "storefront.account.title": "Account",
    "storefront.account.body": "Your account has no sections yet.",
    "storefront.placeholder.title": "This screen is declared, not wired",
    "storefront.placeholder.body": (
        "An installed pair declares this screen in its nav manifest, and the "
        "generator did not mount it: the component needs props only this "
        "container can supply. Wire them and replace this page."
    ),
    "storefront.placeholder.unknown": (
        "This build has no mount recipe for the nav entry below, so it was "
        "generated as a named gap rather than as a screen."
    ),
    "storefront.placeholder.entry": "Nav entry",
    "storefront.placeholder.component": "Component",
    "storefront.placeholder.missing": "Props the container must supply",
    "storefront.admin.refused.title": "This section is for staff",
    "storefront.admin.refused.body": (
        "You are signed in, and this part of the app belongs to the people who "
        "operate it. Nothing is wrong with your account. It is listed rather "
        "than hidden so that asking for access is possible at all."
    ),
    "storefront.gate.asking": "Checking your access",
    "storefront.gate.unavailable.title": "We could not check your access",
    "storefront.gate.unavailable.body": (
        "This is not a refusal — the answer did not arrive. Nothing about "
        "your account has changed."
    ),
    "storefront.gate.retry": "Try again",
    "storefront.compose.location.title": "Where the item is, is still asked as coordinates",
    "storefront.compose.location.body": (
        "This build has no address picker: the geocoder is deployment knowledge "
        "(stapel-geo's proxy) and no React pair publishes a field for it yet, so "
        "the composer falls back to a raw latitude/longitude pair. Fill the "
        "composer's `renderLocationPicker` slot in src/pages/ListingComposePage.tsx "
        "and delete this notice."
    ),
    "storefront.route.invalid.title": "This address does not name a record",
    "storefront.route.invalid.body": (
        "The parameter in the address could not be read, so there is nothing "
        "to open. Check the link."
    ),
    "storefront.notfound.title": "There is no page at this address",
    "storefront.notfound.body": (
        "The link may be old or mistyped. Nothing was lost on your side."
    ),
    "storefront.notfound.home": "Go to the start page",
    "storefront.routeerror.title": "This page could not be shown",
    "storefront.routeerror.body": (
        "Something went wrong while opening it. Reloading the page or starting "
        "again from the start page usually helps."
    ),
}


#: The container's own copy for `--locale ru` (owner, 2026-11-30: a Russian
#: product speaks Russian everywhere, the container's sentences included).
#: Same keys as STOREFRONT_I18N_EN; tests hold them equal.
STOREFRONT_I18N_RU: dict[str, str] = {
    "storefront.landing.title": "Добро пожаловать",
    "storefront.landing.body": "",
    "storefront.landing.cta": "Начать",
    "storefront.nav.account": "Аккаунт",
    "shell.nav.admin": "Администрирование",
    "storefront.admin.title": "Администрирование",
    "storefront.admin.body": "В этом приложении пока нет экранов администрирования.",
    "storefront.home.title": "Здесь пока пусто",
    "storefront.home.body": "Новое появится здесь, как только будет опубликовано.",
    "storefront.home.browse": "Куда перейти",
    "storefront.account.title": "Аккаунт",
    "storefront.account.body": "В аккаунте пока нет разделов.",
    "storefront.placeholder.title": "Экран объявлен, но не подключён",
    "storefront.placeholder.body": (
        "Установленный модуль объявляет этот экран, но генератор его не "
        "подключил: компоненту нужны данные, которые может передать только "
        "приложение. Передайте их и замените эту страницу."
    ),
    "storefront.placeholder.unknown": (
        "В этой сборке нет способа подключить пункт меню ниже, поэтому на его "
        "месте стоит заглушка."
    ),
    "storefront.placeholder.entry": "Пункт меню",
    "storefront.placeholder.component": "Компонент",
    "storefront.placeholder.missing": "Что должно передать приложение",
    "storefront.admin.refused.title": "Этот раздел для администраторов",
    "storefront.admin.refused.body": (
        "Вы вошли, а этот раздел принадлежит тем, кто управляет приложением. "
        "С вашим аккаунтом всё в порядке. Раздел показан, а не скрыт, чтобы "
        "можно было запросить доступ."
    ),
    "storefront.gate.asking": "Проверяем доступ",
    "storefront.gate.unavailable.title": "Не удалось проверить доступ",
    "storefront.gate.unavailable.body": (
        "Это не отказ: ответ просто не пришёл. С вашим аккаунтом ничего не "
        "изменилось."
    ),
    "storefront.gate.retry": "Повторить",
    "storefront.compose.location.title": "Местоположение пока задаётся координатами",
    "storefront.compose.location.body": (
        "В этой сборке нет выбора адреса: геокодер зависит от развёртывания, "
        "поэтому форма просит широту и долготу. Заполните слот "
        "`renderLocationPicker` в src/pages/ListingComposePage.tsx и удалите "
        "это сообщение."
    ),
    "storefront.route.invalid.title": "Адрес не указывает на запись",
    "storefront.route.invalid.body": (
        "Параметр в адресе не удалось прочитать, открывать нечего. Проверьте "
        "ссылку."
    ),
    "storefront.notfound.title": "По этому адресу ничего нет",
    "storefront.notfound.body": (
        "Возможно, ссылка устарела или в ней опечатка. С вашей стороны ничего "
        "не потеряно."
    ),
    "storefront.notfound.home": "На главную",
    "storefront.routeerror.title": "Не удалось показать страницу",
    "storefront.routeerror.body": (
        "При открытии что-то пошло не так. Обычно помогает обновить страницу "
        "или начать с главной."
    ),
}

STOREFRONT_I18N: dict[str, dict[str, str]] = {"en": STOREFRONT_I18N_EN, "ru": STOREFRONT_I18N_RU}


def storefront_i18n_symbol(key: str) -> str:
    """`"storefront.gate.unavailable.title"` -> `"gateUnavailableTitle"` — the
    camel name the generated `STOREFRONT_I18N_KEYS` object uses, derived
    mechanically so a key and its symbol cannot drift."""
    parts = key.removeprefix("storefront.").split(".")
    head, *rest = parts
    return head + "".join(word.capitalize() for word in rest)


def render_storefront_i18n_ts(locale: str, *, title: str | None = None,
                              pitch: str = "") -> str:
    """``src/i18n/keys.ts`` — the container's own key registry, its English
    floor, and the registrar the app calls once at startup. ``title`` is the
    landing page's heading (the project's display name). A locale with its
    own copy (``STOREFRONT_I18N``) speaks it; any other gets the English floor."""
    copy = dict(STOREFRONT_I18N.get(locale, STOREFRONT_I18N_EN))
    if title:
        copy["storefront.landing.title"] = title
    if pitch:
        copy["storefront.landing.body"] = pitch
    symbols = "\n".join(
        f'  {storefront_i18n_symbol(key)}: {json.dumps(key)},'
        for key in STOREFRONT_I18N_EN
    )
    entries = "\n".join(
        f'  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)},'
        for key, value in copy.items()
    )
    return f'''\
/**
 * GENERATED — the CONTAINER's own i18n copy (spec §6.2 item 9: every pair's
 * catalogue is registered, and the container's bundle goes on last).
 *
 * English only. A pair's chrome copy is library copy and ships translated
 * (`<pkg>/i18n/ru`, `<pkg>/i18n/es`); these sentences are the storefront's
 * own product voice, and a code generator inventing a product's voice in
 * another language is how a stand ends up speaking two dialects.
 * `registerStorefrontI18n` therefore registers this floor into WHATEVER
 * locale the app runs in, so a key always resolves to a sentence — never to a
 * raw key on screen — and the product replaces it with its own copy when it
 * has one.
 *
 * These are also the keys `eslint.config.js` hands `stapel/i18n-key-exists`
 * as `settings.stapel.i18nKeys`: a typo in generated code fails lint here
 * rather than printing itself on a page.
 */
import type {{ I18nDictionary, I18nEngine }} from "@stapel/core";

export const STOREFRONT_I18N_KEYS = {{
{symbols}
}} as const;

export type StorefrontI18nKey =
  (typeof STOREFRONT_I18N_KEYS)[keyof typeof STOREFRONT_I18N_KEYS];

export const STOREFRONT_I18N_BUNDLE_EN: I18nDictionary = {{
{entries}
}};

/** Register the container's own copy. Call LAST, after every pair's. */
export function registerStorefrontI18n(
  engine: I18nEngine,
  locale = {json.dumps(locale)}
): void {{
  engine.registerBundle(locale, STOREFRONT_I18N_BUNDLE_EN);
}}
'''


#: ``frontend/src/SignedInRedirect.tsx`` — the sign-in route's guard.
SIGNED_IN_REDIRECT_TSX = '''\
/**
 * GENERATED — a visitor who is already signed in does not get the sign-in
 * form again: they go on to the safe `?next=` path, or to the member area.
 * (@stapel/auth-react's panel only leaves after a sign-in that happens while
 * it is open; a session that arrived before it, from another tab or a
 * reload, left the form standing.)
 */
import type { ReactElement, ReactNode } from "react";
import { Navigate } from "react-router";
import { safeNextPath, useAuthSessionState } from "@stapel/auth-react";

export function SignedInRedirect({ children }: { readonly children: ReactNode }): ReactElement {
  const state = useAuthSessionState();
  if (state.status === "authenticated" && state.user?.is_anonymous !== true) {
    const next = safeNextPath(new URLSearchParams(window.location.search).get("next"));
    return <Navigate to={next ?? "/app"} replace />;
  }
  return <>{children}</>;
}
'''


#: ``frontend/src/StandaloneFrame.tsx`` — the frame of a page drawn outside
#: the chrome (`signInLayout: standalone`).
STANDALONE_FRAME_TSX = '''\
/**
 * GENERATED — the frame of a page drawn outside the chrome (sign-in under
 * `signInLayout: standalone`): the same theme, page ground, colour scheme and
 * type as the shell, without its header and menu. The shell's theme switch is
 * what stamps the stored light/dark choice on the document, so this frame
 * applies it too — a visitor in dark mode does not get a white sign-in page.
 */
import { useEffect, useState } from "react";
import type { ReactElement } from "react";
import { Layout } from "antd";
import { Outlet } from "react-router";
import { readStoredThemePreference, useThemePreference } from "@stapel/shell-react/theme";
import type { ThemePreference } from "@stapel/shell-react/theme";
import { SkinTheme } from "@stapel/tokens-antd/skin";

function StoredThemeApplier({ preference }: { readonly preference: ThemePreference }): null {
  useThemePreference(preference);
  return null;
}

export function StandaloneFrame(): ReactElement {
  const [preference, setPreference] = useState<ThemePreference | null>(null);
  useEffect(() => {
    let live = true;
    void readStoredThemePreference().then((stored) => {
      if (live) setPreference(stored);
    });
    return () => {
      live = false;
    };
  }, []);
  return (
    <SkinTheme surface="base" style={{ minHeight: "100vh" }}>
      {preference !== null && <StoredThemeApplier preference={preference} />}
      <Layout style={{ minHeight: "100vh", background: "transparent", justifyContent: "center" }}>
        <Outlet />
      </Layout>
    </SkinTheme>
  );
}
'''


#: ``frontend/src/NotFoundPage.tsx`` — the router's catch-all. Without it an
#: unknown address showed react-router's developer error screen ("Unexpected
#: Application Error! 404 ... Hey developer") to visitors.
NOT_FOUND_PAGE_TSX = '''\
/**
 * GENERATED — what a visitor sees at an address no route matches, and when a
 * route fails to render. The router's own fallback is a developer error
 * screen; these are the product's. The technical detail (the unmatched path,
 * the error message) is shown in dev builds only.
 */
import type { ReactElement } from "react";
import { Link, isRouteErrorResponse, useLocation, useRouteError } from "react-router";
import { Result, Typography } from "antd";
import { useT } from "@stapel/core";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

function DevDetail({ text }: { readonly text: string }): ReactElement | null {
  if (!import.meta.env.DEV || text.length === 0) return null;
  return (
    <Typography.Text type="secondary" code data-testid="route-dev-detail">
      {text}
    </Typography.Text>
  );
}

export function NotFoundPage(): ReactElement {
  const t = useT();
  const location = useLocation();
  return (
    <main data-testid="not-found">
      <Result
        status="404"
        title={t(STOREFRONT_I18N_KEYS.notfoundTitle)}
        subTitle={t(STOREFRONT_I18N_KEYS.notfoundBody)}
        extra={<Link to="/">{t(STOREFRONT_I18N_KEYS.notfoundHome)}</Link>}
      >
        <DevDetail text={location.pathname} />
      </Result>
    </main>
  );
}

/** The router's `errorElement`: a 404 response reads as not-found, anything
 * else as a page that could not be shown. */
export function RouteErrorPage(): ReactElement {
  const t = useT();
  const error = useRouteError();
  if (isRouteErrorResponse(error) && error.status === 404) {
    return <NotFoundPage />;
  }
  const detail = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : String(error ?? "");
  return (
    <main data-testid="route-error">
      <Result
        status="error"
        title={t(STOREFRONT_I18N_KEYS.routeerrorTitle)}
        subTitle={t(STOREFRONT_I18N_KEYS.routeerrorBody)}
        extra={<Link to="/">{t(STOREFRONT_I18N_KEYS.notfoundHome)}</Link>}
      >
        <DevDetail text={detail} />
      </Result>
    </main>
  );
}
'''


NAV_PLACEHOLDER_TSX = '''\
/**
 * GENERATED — the page that NAMES an absence instead of impersonating a
 * screen (spec §6.1 item 11).
 *
 * Two absences reach here, and they are different sentences:
 *
 *  - a declared screen whose component needs props only this container can
 *    supply (the cross-pair slots of spec §6.2 — a listing composer needs the
 *    chosen category's feature schema, which lives in another pair). The
 *    generator will not fabricate an empty value for one: an empty feature
 *    schema does not read as "not wired yet", it reads as "this category has
 *    no attributes", which is a lie told with a straight face.
 *  - a nav entry this build has no mount recipe for at all — a pair added a
 *    screen after this generator last learned about it.
 *
 * Both print the entry id, the component and (for the first) the exact prop
 * names, because "wire it up" without saying WHAT is the same as silence.
 */
import type { ReactElement } from "react";
import { Alert, Space, Typography } from "antd";
import { useT } from "@stapel/core";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

export interface NavPlaceholderProps {
  /** The nav entry id this route came from, e.g. `"listings.compose"`. */
  readonly entryId: string;
  /** The component the entry names, e.g. `"ListingComposerPage"`. */
  readonly component: string;
  /** The package that publishes it. */
  readonly pkg: string;
  /** Props the container has to supply. Empty = no recipe at all. */
  readonly missing?: readonly string[];
}

export function NavPlaceholder(props: NavPlaceholderProps): ReactElement {
  const t = useT();
  const missing = props.missing ?? [];
  return (
    <Alert
      type="info"
      showIcon
      data-testid="nav-placeholder"
      data-stapel-placeholder={props.entryId}
      title={t(STOREFRONT_I18N_KEYS.placeholderTitle)}
      description={
        <Space direction="vertical" size="small">
          <Typography.Paragraph>
            {missing.length > 0
              ? t(STOREFRONT_I18N_KEYS.placeholderBody)
              : t(STOREFRONT_I18N_KEYS.placeholderUnknown)}
          </Typography.Paragraph>
          <Typography.Text type="secondary">
            {t(STOREFRONT_I18N_KEYS.placeholderEntry)}
            {": "}
            <Typography.Text code>{props.entryId}</Typography.Text>
          </Typography.Text>
          <Typography.Text type="secondary">
            {t(STOREFRONT_I18N_KEYS.placeholderComponent)}
            {": "}
            <Typography.Text code>
              {props.component}
              {" \\u2190 "}
              {props.pkg}
            </Typography.Text>
          </Typography.Text>
          {missing.length > 0 ? (
            <Typography.Text type="secondary">
              {t(STOREFRONT_I18N_KEYS.placeholderMissing)}
              {": "}
              <Typography.Text code>{missing.join(", ")}</Typography.Text>
            </Typography.Text>
          ) : null}
        </Space>
      }
    />
  );
}

/**
 * The other honest empty: the address itself did not parse. A `/l/:id` whose
 * `:id` is not a number has no record behind it, and rendering the pane with
 * `NaN` would ask the backend about nothing and show the answer as if it were
 * about something.
 */
export function RouteParamProblem(props: { readonly param: string }): ReactElement {
  const t = useT();
  return (
    <Alert
      type="warning"
      showIcon
      data-testid="route-param-problem"
      title={t(STOREFRONT_I18N_KEYS.routeInvalidTitle)}
      description={
        <Typography.Text type="secondary">
          {t(STOREFRONT_I18N_KEYS.routeInvalidBody)}
          {" "}
          <Typography.Text code>{props.param}</Typography.Text>
        </Typography.Text>
      }
    />
  );
}
'''


def render_mandate_source_ts() -> str:
    """``src/mandateSource.ts`` — the container's implementation of
    `@stapel/core`'s `MandateSource` seam (spec §3.2 / §6.1 item 3).

    Trivial AND complete, which is the whole requirement: every arm of
    `MandateState` is produced by a named branch, including the two that are
    not verdicts. A storefront has no workspaces, so `useMandateState()` from
    `@stapel/workspaces-react` — today's only implementation of the axis — is
    the wrong dependency, not merely a heavy one: it would mount the
    multi-tenant metaphor, its queries and its wire types inside an anonymous
    marketplace to answer one boolean.

    Written as `.ts` (not `.tsx`) deliberately: this file computes the axis
    and renders nothing. The provider that carries it is `MandateProvider`
    from core, mounted in `modules.tsx`.
    """
    return '''\
/**
 * GENERATED — this container's `MandateSource` (@stapel/core's mandate seam).
 *
 * The whole derivation, and every branch named:
 *
 *   session still bootstrapping  -> `mandateAsking()`      a WAIT
 *   signed in                    -> `mandateResolved("member")`
 *   no session / signed out      -> `mandateResolved("anonymous")`
 *   nobody tracks sessions here  -> `mandateUnavailable(...)`  an OUTAGE
 *
 * ── Why "guest" is never produced, said out loud ──────────────────────────
 *
 * `MandatePrincipal` has three values and this source emits two.
 * `"guest"` means "signed in, and holds no mandate" — a real and easy-to-miss
 * state in a tenant product, where membership is a thing you can lack. A
 * storefront has no mandate to lack: anyone signed in IS a member of the one
 * thing there is to be a member of. Emitting `"guest"` here would invent a
 * refusal nobody wrote. It is written down rather than silently omitted
 * because a reader has to be able to tell "impossible here" from "forgotten".
 * Every CONSUMER still handles it — `matchMandate`'s five arms are required —
 * and `MemberGate` sends it down the anonymous path with that reason
 * recorded.
 *
 * ── The outage arm is not paranoia ────────────────────────────────────────
 *
 * `useActiveSessionStatus()` answers `null` when no session-owning module has
 * registered a manager — a wiring fault, or an auth pair that failed to load.
 * Folding that into `"anonymous"` would render "we could not ask" as "you may
 * not", which is the exact substitution the mandate axis exists to prevent.
 */
import { mandateAsking, mandateResolved, mandateUnavailable } from "@stapel/core";
import { StapelApiError, useActiveSessionStatus } from "@stapel/core";
import type { MandateSource } from "@stapel/core";

/** The outage this container can actually hit: no session manager at all. */
const NO_SESSION_MODULE = new StapelApiError({
  code: "stapel.error.unknown",
  message:
    "No session-owning module has registered a session manager, so this app " +
    "cannot tell whether anyone is signed in. Wire @stapel/auth-react's " +
    "runtime in src/modules.tsx.",
  status: 0,
});

/**
 * The container's mandate source. A hook, because the axis is derived from a
 * store the app subscribes to — the seam takes what a host HAS in hand at
 * render time (`MandateSource.state`), not a function to call at will.
 */
export function useStorefrontMandateSource(): MandateSource {
  const status = useActiveSessionStatus();
  if (status === null) return { state: mandateUnavailable(NO_SESSION_MODULE) };
  if (status === "initializing") return { state: mandateAsking() };
  if (status === "authenticated") return { state: mandateResolved("member") };
  // "anonymous" (a real anonymous user row) and "unauthenticated" (no session
  // at all) open the same doors, which is why the principal has one name for
  // both — see @stapel/core's MandatePrincipal.
  return { state: mandateResolved("anonymous") };
}
'''


MEMBER_GATE_TSX = '''\
/**
 * GENERATED — the member gate (spec §6.1 item 6).
 *
 * `matchMandate`'s five arms are all required, and that is the mechanism
 * rather than an inconvenience: the two unresolved arms cannot be quietly
 * merged into a principal's branch, so this screen physically cannot tell
 * someone "you may not" when the truth is "we could not ask". Each arm here
 * renders a DIFFERENT thing, and none of them renders nothing:
 *
 *   member       -> the routes below (`<Outlet/>`).
 *   anonymous    -> `/login?next=<where they were going>`, so signing in
 *                   lands them where they meant to be and not on a home page.
 *   guest        -> the same redirect, WITH the reason recorded: a storefront
 *                   never produces `"guest"` (src/mandateSource.ts says why),
 *                   and if one ever arrives, the honest treatment is the one
 *                   for a person who holds no mandate.
 *   asking       -> a skeleton. A wait looks like a wait.
 *   unavailable  -> the error, explained, with a retry. NOT a redirect to
 *                   sign-in: bouncing someone to a login form because a
 *                   backend hiccuped tells them they are logged out when they
 *                   are not.
 */
import type { ReactElement } from "react";
import { Alert, Button, Skeleton, Space, Typography } from "antd";
import { Navigate, Outlet, useLocation } from "react-router";
import { matchMandate, useErrorText, useMandate, useT } from "@stapel/core";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

const SIGN_IN_PATH = "/login";

function MandateOutage(props: { readonly error: unknown }): ReactElement {
  const t = useT();
  const errorText = useErrorText();
  return (
    <Alert
      type="error"
      showIcon
      data-testid="member-gate-outage"
      title={t(STOREFRONT_I18N_KEYS.gateUnavailableTitle)}
      description={
        <Space direction="vertical" size="small">
          <Typography.Paragraph>
            {t(STOREFRONT_I18N_KEYS.gateUnavailableBody)}
          </Typography.Paragraph>
          <Typography.Text type="secondary">{errorText(props.error)}</Typography.Text>
          <Button
            onClick={() => {
              // A full reload, and the comment is the honest part: the mandate
              // is derived from the session bootstrap, and @stapel/core
              // publishes no re-probe entry point for it (useActiveSessionStatus
              // reads the store, it cannot re-ask). Reloading re-runs the
              // bootstrap, which is what "try again" has to mean until core
              // grows a narrower one. UPSTREAM ASK: a `retry()` on the session
              // manager's public surface.
              window.location.reload();
            }}
            data-analytics="none"
            data-analytics-reason="reload-not-a-flow-step"
          >
            {t(STOREFRONT_I18N_KEYS.gateRetry)}
          </Button>
        </Space>
      }
    />
  );
}

export function MemberGate(): ReactElement {
  const mandate = useMandate();
  const location = useLocation();
  const t = useT();
  const next = encodeURIComponent(`${location.pathname}${location.search}`);
  const toSignIn = <Navigate to={`${SIGN_IN_PATH}?next=${next}`} replace />;

  return matchMandate(mandate, {
    member: () => <Outlet />,
    anonymous: () => toSignIn,
    // Unreachable on a storefront by construction — see src/mandateSource.ts.
    // Handled anyway, and handled the same way, because "cannot happen" is a
    // claim about today's derivation, not about this file.
    guest: () => toSignIn,
    asking: () => (
      <Skeleton
        active
        data-testid="member-gate-asking"
        title={{ width: 240 }}
        paragraph={{ rows: 4 }}
        aria-label={t(STOREFRONT_I18N_KEYS.gateAsking)}
      />
    ),
    unavailable: (error) => <MandateOutage error={error} />,
  });
}
'''


def _placeholder_jsx(entry: dict, missing: tuple = ()) -> str:
    """The element for a nav entry generation refuses to mount, carrying
    everything a reader needs to act: which entry, which component, which
    package, and exactly which props are the container's to supply."""
    comp = entry["component"]["export"]
    parts = [
        f'entryId={json.dumps(entry["id"])}',
        f"component={json.dumps(comp)}",
        f'pkg={json.dumps(react_package(entry))}',
    ]
    if missing:
        parts.append("missing={" + _ts_string_array(list(missing)) + "}")
    return "<NavPlaceholder " + " ".join(parts) + " />"


def _wrapper_name(entry: dict) -> str:
    return f'{entry["component"]["export"]}Route'


def _page_slot_components(entry_id: str, page_embeds: dict[str, list[dict]]) -> list[str]:
    """One declaration per scoped embed (its `props` + `routeProps`) and one
    component per page slot rendering them with `resolveEmbedProps`."""
    lines: list[str] = []
    for embeds in page_embeds.values():
        for embed in embeds:
            decl = {
                key: embed[key] for key in ("props", "routeProps") if embed.get(key)
            }
            const = _pascal(embed["id"]) + "Embed"
            lines.append(
                f'const {const}: Pick<NavEmbed, "props" | "routeProps"> = '
                f"{json.dumps(decl)};"
            )
    lines.append("")
    for slot, embeds in page_embeds.items():
        lines.extend([
            f"/** `{slot}` on the `{entry_id}` page: the embeds scoped to it, their",
            " * props read from the page's route. */",
            f"function {_pascal(slot)}(props: {{ readonly route: NavRouteParams }}): ReactElement {{",
        ])
        body: list[str] = []
        for embed in embeds:
            export = embed["component"]["export"]
            var = _pascal(embed["id"])
            var = var[:1].lower() + var[1:]
            lines.append(
                f"  const {var} = resolveEmbedProps({_pascal(embed['id'])}Embed, props.route);"
            )
            # The pair's gen:nav checked props/routeProps against the scoped
            # entry's path; the record core returns is untyped by design.
            body.extend([
                f"      {{{var} !== null ? (",
                f'        <span data-testid="embed-{embed["id"]}">',
                f"          <{export} {{...({var} as unknown as ComponentProps<typeof {export}>)}} />",
                "        </span>",
                "      ) : null}",
            ])
        lines.extend(["  return (", "    <>", *body, "    </>", "  );", "}", ""])
    return lines


def _chosen_slot_fills(mount: dict, pairs) -> dict[str, dict]:
    """``{slot prop: fill}`` — per slot the first alternative in the mount's
    ``slot_fills`` whose ``pairs`` are all installed (a single dict is a
    one-alternative list)."""
    chosen: dict[str, dict] = {}
    for prop, alternatives in (mount.get("slot_fills") or {}).items():
        if isinstance(alternatives, dict):
            alternatives = [alternatives]
        for fill in alternatives:
            if all(pair in pairs for pair in fill["pairs"]):
                chosen[prop] = fill
                break
    return chosen


def render_nav_page_wrapper_tsx(
    entry: dict, mount: dict, options: dict | None = None, pairs: tuple = (),
    page_embeds: dict[str, list[dict]] | None = None,
) -> str:
    """``src/pages/<Export>Route.tsx`` — the one-file binding between a route
    and a component that needs something the ROUTE knows.

    Two reasons a wrapper exists, and neither is decoration:

     * route parameters. `<ListingDetailPane id={…}/>` wants a number, the
       address carries a string, and `Number("abc")` is `NaN` — which asks the
       backend about nothing and then renders the answer as if it were about
       something. The wrapper parses, and says so when the address does not.
     * a binding the pair publishes on a second subpath. `@stapel/search-react`
       keeps react-router out of its main entry on purpose (§13.4 item 6), so
       `useRouterSearchParams` comes from `<pkg>/router` and the container is
       what joins the two.

    *page_embeds* (`{slot: [embed]}`, see `_shell_slots.plan_page_embeds`)
    fills the page's `slots` prop: each slot gets a render function of the
    page's route params, and each embed's props come from `@stapel/core`
    `resolveEmbedProps` (an embed whose route param is absent renders nothing).
    """
    comp = entry["component"]["export"]
    pkg = react_package(entry)
    subpath = entry["component"]["subpath"]
    name = _wrapper_name(entry)
    lines = [
        "/**",
        f" * GENERATED — route binding for `{entry['id']}`.",
        " * See _frontend_templates.render_nav_page_wrapper_tsx for why this",
        " * file exists instead of the component being mounted directly.",
        " */",
        'import type { ComponentProps, ReactElement } from "react";'
        if page_embeds else 'import type { ReactElement } from "react";',
    ]
    params = mount.get("route_params") or {}
    adapter = mount.get("adapter")
    option_props = mount.get("option_props") or {}
    options = options or {}
    if params:
        lines.append('import { useParams } from "react-router";')
    embed_imports: dict[str, set[str]] = {f"{pkg}/{subpath}": {comp}}
    for embeds in (page_embeds or {}).values():
        for embed in embeds:
            ref = embed["component"]
            embed_imports.setdefault(f'{react_package(embed)}/{ref["subpath"]}', set()).add(
                ref["export"]
            )
    if page_embeds:
        lines.append('import { resolveEmbedProps } from "@stapel/core";')
        lines.append('import type { NavEmbed, NavRouteParams } from "@stapel/core";')
    for module, names in embed_imports.items():
        lines.append(f'import {{ {", ".join(sorted(names))} }} from "{module}";')
    if adapter:
        hook, adapter_subpath = adapter
        lines.append(f'import {{ {hook} }} from "{pkg}/{adapter_subpath}";')
    # Slots other installed pairs fill (`slot_fills`): per slot the first
    # alternative whose pairs are all installed, with its imports.
    fills = _chosen_slot_fills(mount, pairs)
    fill_imports: dict[str, set[str]] = {}
    fill_type_imports: dict[str, set[str]] = {}
    for fill in fills.values():
        for export, module in fill.get("imports", ()):
            fill_imports.setdefault(module, set()).add(export)
        for export, module in fill.get("type_imports", ()):
            fill_type_imports.setdefault(module, set()).add(export)
    for module, names in fill_imports.items():
        lines.append(f'import {{ {", ".join(sorted(names))} }} from "{module}";')
    for module, names in fill_type_imports.items():
        lines.append(f'import type {{ {", ".join(sorted(names))} }} from "{module}";')
    viewer = mount.get("viewer") in pairs
    if viewer:
        lines.append('import { useAuthSessionState } from "@stapel/auth-react";')
        lines.append(f'import {{ CalendarPeopleProvider }} from "{pkg}";')
    if params:
        lines.append('import { RouteParamProblem } from "../NavPlaceholder.js";')
    lines.append("")
    if page_embeds:
        lines.extend(_page_slot_components(entry["id"], page_embeds))
    for fill in fills.values():
        if fill.get("helpers"):
            lines.extend(fill["helpers"])
            lines.append("")
    lines.append(f"export function {name}(): ReactElement {{")
    # A fill's hooks run first, before any early return (rules of hooks).
    for fill in fills.values():
        for hook_line in fill.get("hooks", ()):
            lines.append(f"  {hook_line}")
    if viewer:
        lines.append("  const { user } = useAuthSessionState();")
        lines.append("  const viewerId = user === null ? undefined : String(user.id);")
        lines.append("  const viewerName = user === null ? undefined : (user.email ?? user.username);")
    props: list[str] = []
    if params:
        lines.append("  const params = useParams();")
        for param, kind in params.items():
            raw = f"raw{param[:1].upper()}{param[1:]}"
            lines.append(f"  const {raw} = params.{param};")
            if kind == "number":
                lines.append(f"  const {param} = Number({raw});")
                lines.append(
                    f"  if ({raw} === undefined || !Number.isInteger({param})) {{"
                )
            else:
                lines.append(f"  const {param} = {raw};")
                lines.append(f"  if ({param} === undefined || {param}.length === 0) {{")
            lines.append(f"    return <RouteParamProblem param={json.dumps(param)} />;")
            lines.append("  }")
            props.append(f"{param}={{{param}}}")
    if adapter:
        hook, _ = adapter
        lines.append(f"  const adapter = {hook}();")
        props.append("adapter={adapter}")
    for prop, option in option_props.items():
        props.append(f"{prop}={json.dumps(options[option])}")
    for prop, fill in fills.items():
        props.append(f"{prop}={{{fill['jsx']}}}")
    if viewer:
        props.append("{...(viewerId !== undefined ? { viewerId } : {})}")
    if page_embeds:
        filled = ", ".join(
            f"{json.dumps(slot)}: (route) => <{_pascal(slot)} route={{route}} />"
            for slot in page_embeds
        )
        props.append(f"slots={{{{ {filled} }}}}")
    rendered_props = (" " + " ".join(props)) if props else ""
    if viewer:
        lines.append("  return (")
        lines.append("    <CalendarPeopleProvider")
        lines.append("      resolveUserName={(id) => (id === viewerId ? viewerName ?? undefined : undefined)}")
        lines.append("    >")
        lines.append(f"      <{comp}{rendered_props} />")
        lines.append("    </CalendarPeopleProvider>")
        lines.append("  );")
    else:
        lines.append(f"  return <{comp}{rendered_props} />;")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


# COMPOSITE_PAGES — cross-pair screens a CONTAINER composes, because no pair
# may import another pair — is a view: which bricks a page requires or can use
# is neutral (composition.bricks.CONTAINER_PAGES), the page component and the
# prop each pair's exports satisfy are React's
# (composition.react.registry.REACT_COMPOSITE_PAGES). `pairs` are REQUIRED
# members: without one the screen is not assembled and the route gets the
# placeholder naming the absence. `optional` members fill a slot the composer
# degrades around on its own.

# How many photos a listing carries. A STOREFRONT number (stapel-cdn has no
# opinion on it and stapel-listings does not cap it), which is why it is here
# and not read off a pair.
LISTING_GALLERY_MAX = 10

# The cdn asset type a listing photo is stored as. cdn-react's upload queue
# requires an explicit target, and stapel-cdn answers 400 for a type missing
# from STAPEL_CDN["ASSET_TYPES"], so create_project adds this one to the
# generated settings whenever listings and cdn are both selected.
LISTING_IMAGE_ASSET_TYPE = "product"

def render_listing_compose_page_tsx(pairs: tuple = ()) -> str:
    """``src/pages/ListingComposePage.tsx`` — the composer with its cross-pair
    slots filled from the pairs the container actually installed.

    Assembled rather than templated, because the file's IMPORTS change with
    the selection: a container without `@stapel/geo-react` must not import it,
    and a container WITH it must not go on importing the `Alert` and the
    `useT` that only the missing-picker notice used (`noUnusedLocals` is on in
    the generated tsconfig, so a leftover import is a failed build, not a
    warning).
    """
    spec = COMPOSITE_PAGES["listings.compose"]
    has = {key: key in pairs for key in spec["optional"]}
    geo, currencies = has["geo"], has["currencies"]

    doc_wired = [
        " *   features/renderCategoryPicker  <- categories-react (`useCategoryFeatures`,",
        " *                                     `<CategoryPickerField/>`)",
        " *   gallerySlot/images             <- cdn-react (ONE `useUploadQueue` bag,",
        " *                                     drawn by `<MediaGalleryField bag={…}/>`;",
        " *                                     two queues would publish an empty",
        " *                                     `images_draft` while photos sat on screen)",
    ]
    if geo:
        doc_wired += [
            " *   locationPicker                 <- geo-react (`<LocationField/>`: the",
            " *                                     permission pre-prompt, the IP centre,",
            " *                                     the map, the movable pin and the",
            " *                                     address that followed it — never a",
            " *                                     latitude box)",
        ]
    if currencies:
        doc_wired += [
            " *   renderCurrencyPicker           <- currencies-react (`useCurrencies` for",
            " *                                     the catalogue, `<CurrencyPicker/>` for",
            " *                                     the choice)",
        ]
    doc_gap = (
        [
            " *",
            " * What is NOT, and says so: `locationPicker`. Omitted, the composer asks",
            " * for a raw lat/lon pair — the only question it can ask on its own, and",
            " * one no seller can answer. `@stapel/geo-react` fills the slot; this",
            " * container did not select it, so the gap is NAMED on the page instead",
            " * of being papered over.",
        ]
        if not geo
        else []
    )

    imports = [
        'import { useState } from "react";',
        'import type { ReactElement } from "react";',
        'import { Alert, Flex } from "antd";' if not geo else 'import { Flex } from "antd";',
    ]
    core_names = ["loadStateFromQuery", "loadedRowsOrEmpty", "mapLoad"]
    if not geo:
        core_names.append("useT")
    imports.append(f'import {{ {", ".join(core_names)} }} from "@stapel/core";')
    imports += [
        'import { useCategoryFeatures } from "@stapel/categories-react";',
        'import { CategoryPickerField } from "@stapel/categories-react/default";',
        'import { useUploadQueue } from "@stapel/cdn-react";',
        'import type { CdnUploadTarget } from "@stapel/cdn-react";',
        'import { MediaGalleryField } from "@stapel/cdn-react/default";',
    ]
    if currencies:
        imports.append('import { useCurrencies } from "@stapel/currencies-react";')
        imports.append(
            'import { CurrencyPicker } from "@stapel/currencies-react/default";'
        )
    if geo:
        imports.append('import { LocationField } from "@stapel/geo-react/default";')
    imports.append('import { ListingComposerPage } from "@stapel/listings-react/default";')
    if geo:
        imports.append(
            "import type { ComposerLocationPickerProps } "
            'from "@stapel/listings-react/default";'
        )
    if not geo:
        imports.append('import { STOREFRONT_I18N_KEYS } from "../i18n/keys.js";')

    body: list[str] = []
    if geo:
        # HOISTED, and that is the whole point: `locationPicker` is a
        # ComponentType, not a render prop, so an arrow written inline in the
        # JSX below is a NEW component identity on every render — React
        # unmounts and remounts the field, and the map closes under the
        # person's finger the first time the draft autosaves. The composer's
        # own two render props (`renderCategoryPicker`,
        # `renderCurrencyPicker`) are functions returning nodes and are
        # inline for exactly the opposite reason.
        body += [
            "function ComposerLocationField({",
            "  value,",
            "  onChange,",
            "}: ComposerLocationPickerProps): ReactElement {",
            "  return (",
            "    <LocationField",
            "      {...(value.lat !== null && value.lon !== null",
            "        ? {",
            "            value: {",
            "              point: { lat: value.lat, lon: value.lon },",
            "              ...(value.address !== undefined",
            "                ? { address: value.address }",
            "                : {}),",
            "            },",
            "          }",
            "        : {})}",
            "      onChange={(picked) => {",
            "        // Numbers in, numbers out: the composer writes the wire's",
            "        // decimal STRINGS itself, at its own seam.",
            "        onChange({",
            "          lat: picked.point.lat,",
            "          lon: picked.point.lon,",
            "          ...(picked.address !== null ? { address: picked.address } : {}),",
            "        });",
            "      }}",
            "    />",
            "  );",
            "}",
            "",
        ]
    body += [
        "export function ListingComposePage(): ReactElement {",
    ]
    if not geo:
        body.append("  const t = useT();")
    body += [
        "  // The container owns the chosen category because the same id keys the",
        "  // feature read; the composer reports every change through onCategoryChange.",
        '  const [category, setCategory] = useState("");',
        '  const categoryId = category === "" ? null : Number(category);',
        "  // The schema as a LoadState: still loading, failed and loaded are three",
        "  // answers, and the composer takes each through its own prop below.",
        "  const features = mapLoad(",
        "    loadStateFromQuery(useCategoryFeatures(categoryId)),",
        "    (result) => result.features,",
        "  );",
        "  // ONE queue: the bag the composer publishes from is the bag the grid draws.",
        "  const images = useUploadQueue({ target: GALLERY_TARGET, max: GALLERY_MAX });",
    ]
    if currencies:
        body += [
            "  // The catalogue the picker draws its four load states from. The CHOICE",
            "  // itself belongs to the draft, so the slot's own value/setCurrency are",
            "  // what the control is bound to — never this pair's display preference.",
            "  const currencies = useCurrencies();",
        ]
    body += [
        "",
        "  return (",
        "    <Flex vertical gap={16}>",
    ]
    if not geo:
        body += [
            "      <Alert",
            '        type="warning"',
            "        showIcon",
            '        data-testid="compose-location-gap"',
            "        title={t(STOREFRONT_I18N_KEYS.composeLocationTitle)}",
            "        description={t(STOREFRONT_I18N_KEYS.composeLocationBody)}",
            "      />",
        ]
    body += [
        "      <ListingComposerPage",
        "        // Rows only when ready; loading and failure travel in their own",
        "        // props, so an empty list here never stands for either of them.",
        "        features={loadedRowsOrEmpty(features)}",
        '        featuresLoading={features.status === "loading"}',
        '        {...(features.status === "failed" ? { featuresError: features.error } : {})}',
        "        category={category}",
        "        onCategoryChange={setCategory}",
        "        renderCategoryPicker={({ value, setCategory: choose }) => (",
        "          <CategoryPickerField",
        '            value={value === "" ? null : Number(value)}',
        '            onChange={(id) => choose(id === null ? "" : String(id))}',
        "          />",
        "        )}",
    ]
    if currencies:
        body += [
            "        renderCurrencyPicker={({ value, setCurrency }) => (",
            "          <CurrencyPicker",
            "            value={value}",
            "            onChange={setCurrency}",
            "            options={currencies.state}",
            "            onRetry={currencies.refetch}",
            "            compact",
            "          />",
            "        )}",
        ]
    if geo:
        body.append("        locationPicker={ComposerLocationField}")
    body += [
        "        gallerySlot={<MediaGalleryField bag={images} />}",
        "        images={{ refs: images.refs, settled: images.settled }}",
        "      />",
        "    </Flex>",
        "  );",
        "}",
    ]

    header = [
        "/**",
        " * GENERATED — the listing composer, wired.",
        " *",
        " * This is the fleet's one cross-pair screen: `@stapel/listings-react` owns the",
        " * draft, but the category schema lives in `@stapel/categories-react` and the",
        " * photo queue in `@stapel/cdn-react`, and an L2 pair may not import another L2",
        " * pair. So the CONTAINER holds them together — that is the whole reason this",
        " * file exists rather than the composer being mounted directly.",
        " *",
        " * What is wired here:",
        *doc_wired,
        *doc_gap,
        " */",
    ]
    lines = [
        *header,
        *imports,
        "",
        "/** The storefront's photo count — see LISTING_GALLERY_MAX in stapel-tools. */",
        f"const GALLERY_MAX = {LISTING_GALLERY_MAX};",
        "/** Where the photos go: the asset type the generated backend lists in",
        " * STAPEL_CDN[\"ASSET_TYPES\"] — see LISTING_IMAGE_ASSET_TYPE in stapel-tools. */",
        "const GALLERY_TARGET: CdnUploadTarget = {",
        '  kind: "image",',
        f'  assetType: "{LISTING_IMAGE_ASSET_TYPE}",',
        "};",
        "",
        *body,
    ]
    return "\n".join(lines) + "\n"


# The cdn asset type a post picture is stored as; create_project adds it to
# STAPEL_CDN["ASSET_TYPES"] whenever feed is selected (cdn is a feed requires).
POST_IMAGE_ASSET_TYPE = "post"
# stapel-feed's MAX_ATTACHMENTS default.
POST_IMAGES_MAX = 10


def render_feed_home_page_tsx(pairs: tuple = ()) -> str:
    """``src/pages/FeedHomePage.tsx`` — the feed with its picture queue wired.

    `@stapel/feed-react` takes pictures structurally (`attachments` is an
    upload bag, `attachmentPicker` the field that fills it) and never imports
    `@stapel/cdn-react`, an L2 pair importing an L2 pair being the fork this
    architecture prevents. The container holds the two together."""
    return "\n".join([
        "/**",
        " * GENERATED — the feed, with pictures.",
        " *",
        " * `@stapel/feed-react` owns the posts; the picture queue is `@stapel/cdn-react`'s",
        " * (`useUploadQueue`), drawn by `<MediaGalleryField bag={…}/>` and published",
        " * from by the composer — ONE bag, so the refs a post carries are the",
        " * pictures on screen.",
        " */",
        'import type { ReactElement } from "react";',
        'import { useUploadQueue } from "@stapel/cdn-react";',
        'import type { CdnUploadTarget } from "@stapel/cdn-react";',
        'import { MediaGalleryField } from "@stapel/cdn-react/default";',
        'import { FeedPage } from "@stapel/feed-react/default";',
        "",
        "/** stapel-feed's MAX_ATTACHMENTS — see POST_IMAGES_MAX in stapel-tools. */",
        f"const POST_IMAGES_MAX = {POST_IMAGES_MAX};",
        "/** The asset type the generated backend lists in STAPEL_CDN[\"ASSET_TYPES\"]",
        " * — see POST_IMAGE_ASSET_TYPE in stapel-tools. */",
        "const POST_IMAGE_TARGET: CdnUploadTarget = {",
        '  kind: "image",',
        f'  assetType: "{POST_IMAGE_ASSET_TYPE}",',
        "};",
        "",
        "export function FeedHomePage(): ReactElement {",
        "  const images = useUploadQueue({ target: POST_IMAGE_TARGET, max: POST_IMAGES_MAX });",
        "  return <FeedPage attachments={images} attachmentPicker={<MediaGalleryField bag={images} />} />;",
        "}",
        "",
    ])


def render_recordings_page_tsx(pairs: tuple = ()) -> str:
    """``src/pages/RecordingsPage.tsx`` — the recordings list with its uploader.

    `RecordingsList` leaves creation to its host (`renderCreateAction`, drawn
    only in the empty state) and opening a row to its host (`onOpen`). With
    `@stapel/workspaces-react` selected the uploader files the recording under
    the active workspace from its selection; without it the backend runs
    `OWNERSHIP="user"` and the uploader names no workspace. No pair may import
    another, so the container joins them. The uploader sits above the list so
    a second recording is as reachable as the first."""
    with_workspaces = "workspaces" in pairs
    imports = [
        'import type { ReactElement } from "react";',
        'import { useNavigate } from "react-router";',
        'import { RecordingUploader, RecordingsList } from "@stapel/recordings-react/default";',
    ]
    body = ["  const navigate = useNavigate();"]
    uploader = ["      <RecordingUploader"]
    if with_workspaces:
        imports.append('import { useOptionalWorkspaceSelection } from "@stapel/workspaces-react";')
        body += [
            "  const selection = useOptionalWorkspaceSelection();",
            "  const workspaceId = selection?.current?.id;",
        ]
        uploader.append("        {...(workspaceId !== undefined ? { workspaceId } : {})}")
    uploader += ["        onFinalized={(recording) => navigate(recording.id)}", "      />"]
    scope = (
        " * A new recording is filed under the active workspace from",
        " * `@stapel/workspaces-react`'s selection (the instance default until the",
        " * person picks another).",
    ) if with_workspaces else (
        " * No workspaces: recordings belong to their owner",
        " * (STAPEL_RECORDINGS[\"OWNERSHIP\"] = \"user\"), so the uploader names none.",
    )
    return "\n".join([
        "/**",
        " * GENERATED — recordings, with upload.",
        " *",
        *scope,
        " */",
        *imports,
        "",
        "export function RecordingsPage(): ReactElement {",
        *body,
        "  return (",
        "    <>",
        *uploader,
        "      {/* The uploader above IS the create action; the empty state keeps its hint. */}",
        "      <RecordingsList onOpen={(recording) => navigate(recording.id)} renderCreateAction={false} />",
        "    </>",
        "  );",
        "}",
        "",
    ])


def render_task_boards_page_tsx(pairs: tuple = ()) -> str:
    """``src/pages/TaskBoardsPage.tsx`` — the board list, wired to the board
    route. `BoardsPane` never navigates by itself (`onOpenBoard`)."""
    return "\n".join([
        "/** GENERATED — the board list; a board opens at its own address. */",
        'import type { ReactElement } from "react";',
        'import { useNavigate } from "react-router";',
        'import { BoardsPane } from "@stapel/tasks-react/default";',
        "",
        "export function TaskBoardsPage(): ReactElement {",
        "  const navigate = useNavigate();",
        "  return (",
        "    <BoardsPane",
        "      onOpenBoard={(id) => navigate(id)}",
        "      onBoardCreated={(board) => navigate(board.id)}",
        "    />",
        "  );",
        "}",
        "",
    ])


COMPOSITE_RENDERERS = {
    "tasks.boards": render_task_boards_page_tsx,
    "feed.home": render_feed_home_page_tsx,
    "listings.compose": render_listing_compose_page_tsx,
    "recordings.list": render_recordings_page_tsx,
}


def composite_gaps(entry_id: str, pairs: tuple) -> tuple:
    """The props a composite page cannot fill with THIS pair selection, named
    the way the placeholder names props: `<prop> (needs @stapel/<key>-react)`.
    Empty when every member pair is installed."""
    spec = COMPOSITE_PAGES[entry_id]
    gaps = []
    for key, props in spec["pairs"].items():
        if key not in pairs:
            gaps.extend(f"{prop} (needs @stapel/{key}-react)" for prop in props)
    return tuple(gaps)


def public_mount_plan(
    plan: dict, options: dict | None = None, *, pairs: tuple = (),
    page_embeds: dict | None = None,
) -> dict:
    """How every route in *plan* is mounted — the single pass both
    ``render_public_routes_tsx`` and the file writer read, so the element a
    route renders and the files that exist can never disagree.

    *pairs* is the container's pair SELECTION (registry keys). A composite
    screen — one the container assembles from several pairs because no pair may
    import another — is mounted only when every member pair is installed; short
    of that it falls to the placeholder naming which prop belongs to which
    missing pair.

    *options* carries the values a deployment knows and this generator was
    told (today: ``doc_type``). A mount whose `option_props` are not all
    supplied falls to the placeholder, naming the props — the same treatment as
    a cross-pair slot, for the same reason: an invented value renders a page
    that looks wired and answers wrongly.

    Returns ``{"elements": {id: jsx}, "imports": [line, …],
    "pages": {relpath: content}, "needs_placeholder": bool}``.
    """
    options = options or {}
    page_embeds = page_embeds or {}
    routes = [
        *plan["public"],
        *plan["member_absolute"],
        *plan["account_children"],
    ]
    if plan.get("account_entry"):
        routes = [{"entry": plan["account_entry"]}, *routes]

    elements: dict[str, str] = {}
    pages: dict[str, str] = {}
    direct: dict[tuple, set] = {}
    local_imports: set = set()
    wrapper_imports: list[str] = []
    needs_placeholder = False

    app_page = False
    for route in routes:
        entry = route["entry"]
        if entry.get("_app"):
            app_page = True
            elements[entry["id"]] = f'<AppPage id={json.dumps(entry["id"])} />'
            continue
        mount = NAV_ENTRY_MOUNTS.get(entry["id"])
        if mount is None:
            needs_placeholder = True
            elements[entry["id"]] = _placeholder_jsx(entry)
            continue
        unmet = tuple(
            prop
            for prop, option in (mount.get("option_props") or {}).items()
            if options.get(option) in (None, "")
        )
        missing = (*tuple(mount.get("container", ())), *unmet)
        if missing:
            needs_placeholder = True
            elements[entry["id"]] = _placeholder_jsx(entry, missing)
            continue
        if "composite" in mount:
            spec = COMPOSITE_PAGES[mount["composite"]]
            gaps = composite_gaps(mount["composite"], pairs)
            if gaps:
                needs_placeholder = True
                elements[entry["id"]] = _placeholder_jsx(entry, gaps)
                continue
            name = spec["page"]
            pages[f"src/pages/{name}.tsx"] = COMPOSITE_RENDERERS[mount["composite"]](pairs)
            line = f'import {{ {name} }} from "./pages/{name}.js";'
            if line not in wrapper_imports:
                wrapper_imports.append(line)
            elements[entry["id"]] = f"<{name} />"
            continue
        if "local" in mount:
            name = mount["local"]
            local_imports.add(name)
            elements[entry["id"]] = f"<{name} />"
            continue
        filled = page_embeds.get(entry["id"])
        if mount.get("route_params") or mount.get("adapter") or (
            mount.get("viewer") in pairs
        ) or filled:
            name = _wrapper_name(entry)
            pages[f"src/pages/{name}.tsx"] = render_nav_page_wrapper_tsx(
                entry, mount, options, pairs=tuple(pairs), page_embeds=filled,
            )
            line = f'import {{ {name} }} from "./pages/{name}.js";'
            if line not in wrapper_imports:
                wrapper_imports.append(line)
            elements[entry["id"]] = f"<{name} />"
            continue
        comp = entry["component"]["export"]
        direct.setdefault((react_package(entry), entry["component"]["subpath"]), set()).add(comp)
        elements[entry["id"]] = f"<{comp} />"

    imports: list[str] = []
    for name in sorted(local_imports):
        imports.append(f'import {{ {name} }} from "./{name}.js";')
    if needs_placeholder:
        imports.append('import { NavPlaceholder } from "./NavPlaceholder.js";')
    if app_page:
        imports.append('import { AppPage } from "./AppPage.js";')
    for (package, subpath), exports in direct.items():
        imports.append(f'import {{ {", ".join(sorted(exports))} }} from "{package}/{subpath}";')
    imports.extend(wrapper_imports)

    return {
        "elements": elements,
        "imports": imports,
        "pages": pages,
        "needs_placeholder": needs_placeholder,
        "app_page": app_page,
    }


def render_public_routes_tsx(
    plan: dict, options: dict | None = None, *, pairs: tuple = (),
    chrome: tuple[str, str] = ("StorefrontShell", "./StorefrontShell.js"),
    home: tuple[str, str] = ("StorefrontHome", "./StorefrontHome.js"),
    gated: bool = True,
    not_found: bool = False,
    page_embeds: dict | None = None,
) -> str:
    """``src/routes.tsx`` — the storefront shape's route tree: ONE layout
    route (id ``stapel-shell``, the chrome) over every route, and the
    grouping under it IS the access rule:

      * public routes — siblings, reachable by anyone.
      * member routes with an absolute path (`/new`) — siblings too, but
        inside `<MemberGate/>`: composing a listing is not an `/account`
        screen, and it is still nobody's business but a member's.
      * `/account` and everything under it — the same gate, one subtree.

    The gate is a LAYOUT route with no path of its own, so it wraps without
    adding a segment. `matchMandate` inside it is what keeps "we could not
    ask" out of "you may not" (see MemberGate.tsx). Without accounts
    (``gated=False``) there is no gate and no member route.

    ``not_found`` adds the product's 404 inside the shell and one error
    element over the whole tree. ``routes`` is exported beside ``router`` so
    a test can mount the same tree in a memory router.
    """
    mounts = public_mount_plan(plan, options, pairs=pairs, page_embeds=page_embeds)
    elements = mounts["elements"]
    # The staff gate needs a staff fact, and the only one the container has is
    # the auth session's `is_staff`. No auth pair, no gate — and the routes stay
    # member-gated rather than pretending to be checked.
    admin_gated = gated and "auth" in pairs and any(
        r.get("gate") == "admin" for r in plan["member_absolute"]
    )

    lines: list[str] = [
        "/**",
        " * GENERATED — react-router v7 route tree: one layout route (the shell)",
        " * over every route. react-router v7 ships v6-future behaviour as its own",
        " * default, so there is no future-flags object to configure here.",
        " *",
        " * Do not hand-edit the tree: it is a projection of the installed",
        " * pairs' nav manifests (src/nav.generated.ts), this container's own",
        " * sections and the project's own pages (stapel.app-nav.json). Add a",
        " * screen there and regenerate.",
        " */",
        'import { createBrowserRouter } from "react-router";',
        'import type { RouteObject } from "react-router";',
    ]
    if gated:
        lines.append('import { MemberGate } from "./MemberGate.js";')
    lines.append(f'import {{ {chrome[0]} }} from "{chrome[1]}";')
    lines.append(f'import {{ {home[0]} }} from "{home[1]}";')
    if admin_gated:
        lines.append('import { AdminGate } from "./AdminGate.js";')
    if not_found:
        lines.append('import { NotFoundPage, RouteErrorPage } from "./NotFoundPage.js";')
    lines.extend(mounts["imports"])
    lines.append("")
    lines.append("export const routes: RouteObject[] = [")
    body: list[str] = []
    body.append("  {")
    body.append('    id: "stapel-shell",')
    body.append(f"    element: <{chrome[0]} />,")
    body.append("    children: [")
    body.append(f"      {{ index: true, element: <{home[0]} /> }},")
    # A public-SURFACE route that still needs a session (auth.qr_confirm) is
    # drawn in the public menu and mounted INSIDE the gate: the two axes are
    # independent, and `requiresAuth` used to be emitted and read by nobody.
    gated_public = [r for r in plan["public"] if r["requiresAuth"]] if gated else []
    for route in plan["public"]:
        if route["requiresAuth"] and gated:
            continue
        element = elements[route["entry"]["id"]]
        body.append(f'      {{ path: "{route["path"]}", element: {element} }},')
    if gated:
        body.append("      {")
        body.append("        element: <MemberGate />,")
        body.append("        children: [")
        for route in gated_public:
            element = elements[route["entry"]["id"]]
            body.append(f'          {{ path: "{route["path"]}", element: {element} }},')
        # The admin subtree gets a SECOND gate, nested inside the member one:
        # the container knows there is a settled member, and the remaining
        # question — does this member operate the product — is `user.is_staff`.
        # It refuses by name; the entry stays in the menu, because a screen
        # that vanishes teaches nobody it exists. Without auth-react installed
        # there is no staff fact to read, so the routes stay member-gated and
        # each pane refuses on its own.
        admin_routes = [r for r in plan["member_absolute"] if r.get("gate") == "admin"]
        plain_member = [r for r in plan["member_absolute"] if r.get("gate") != "admin"]
        for route in plain_member:
            element = elements[route["entry"]["id"]]
            body.append(f'          {{ path: "{route["path"]}", element: {element} }},')
        if admin_routes and admin_gated:
            body.append("          {")
            body.append("            element: <AdminGate />,")
            body.append("            children: [")
            for route in admin_routes:
                element = elements[route["entry"]["id"]]
                body.append(
                    f'              {{ path: "{route["path"]}", element: {element} }},'
                )
            body.append("            ],")
            body.append("          },")
        else:
            for route in admin_routes:
                element = elements[route["entry"]["id"]]
                body.append(f'          {{ path: "{route["path"]}", element: {element} }},')
        account_entry = plan.get("account_entry")
        if account_entry or plan["account_children"]:
            body.append("          {")
            account_path = (
                account_entry["route"]["path"] if account_entry else "/account"
            )
            body.append(f'            path: "{account_path}",')
            body.append("            children: [")
            if account_entry:
                body.append(
                    f'              {{ index: true, element: {elements[account_entry["id"]]} }},'
                )
            for route in plan["account_children"]:
                element = elements[route["entry"]["id"]]
                body.append(f'              {{ path: "{route["path"]}", element: {element} }},')
            body.append("            ],")
            body.append("          },")
        body.append("        ],")
        body.append("      },")
    if not_found:
        # Last, and a splat: an address no route above matches gets the
        # product's page, inside the shell.
        body.append('      { path: "*", element: <NotFoundPage /> },')
    body.append("    ],")
    body.append("  },")
    if not_found:
        # One pathless root carries the errorElement for every route below it.
        body = [
            "  {",
            "    errorElement: <RouteErrorPage />,",
            "    children: [",
            *("    " + ln for ln in body),
            "    ],",
            "  },",
        ]
    lines.extend(body)
    lines.append("];")
    lines.append("")
    lines.append("export const router = createBrowserRouter(routes);")
    lines.append("")
    return "\n".join(lines)


# NAV_BADGE_SOURCES — runtime counts for nav destinations (`navBadges`) — is
# a view: the neutral badge signal on the brick (BrickUi.badges) joined to the
# React pair hook (composition.react.registry.REACT_BADGES).


def nav_badge_sources(nav_ids) -> list[dict]:
    """The badge sources whose destination this container actually mounts, in
    table order. An id nothing routes gets no hook call: a count fetched for a
    screen that does not exist is a request nobody can act on."""
    present = set(nav_ids)
    return [
        {"id": nav_id, **spec}
        for nav_id, spec in NAV_BADGE_SOURCES.items()
        if nav_id in present
    ]


def _nav_badges_lines(sources: list[dict], indent: str) -> list[str]:
    """The `navBadges={{…}}` prop, spread one source per line. `LoadState`
    answers `ready` or it does not; a loading or failed count contributes
    NOTHING rather than a zero, because a zero badge is a mark that says
    nothing is happening."""
    lines = [f"{indent}navBadges={{{{"]
    for src in sources:
        var = src["var"]
        lines.append(
            f'{indent}  ...({var}.status === "ready" && {var}.data > 0'
        )
        lines.append(f'{indent}    ? {{ {json.dumps(src["id"])}: {var}.data }}')
        lines.append(f"{indent}    : {{}}),")
    lines.append(f"{indent}}}}}")
    return lines


def render_storefront_shell_tsx(
    nav_ids=(),
    *,
    title: str = "",
    filled: dict[str, list[dict]] | None = None,
    sign_in_path: str | None = "/login",
    has_accounts: bool = True,
    phone_chrome: str = "dock",
) -> str:
    """``src/StorefrontShell.tsx`` — the split storefront's chrome: the same
    ``<PublicShell/>`` chrome the monolith's storefront shape writes
    (:func:`render_shell_chrome_tsx`), named for the file it has always been.

    `phoneChrome` is the compact carrier of the resolved plan: ``dock`` for
    the island, ``drawer`` for the drawer. The props that move with the pin
    (`mode`, `phoneChrome`, `navBadges`) follow `FRONTEND_SHELL_*_FLOOR`.
    """
    return render_shell_chrome_tsx(
        shape="storefront", name="StorefrontShell", title=title, filled=filled or {},
        sign_in_path=sign_in_path, has_accounts=has_accounts, auth_wired=has_accounts,
        badge_ids=nav_ids, phone_chrome=phone_chrome,
    )







ADMIN_GATE_TSX = '''\
/**
 * GENERATED — the staff gate over `/admin`.
 *
 * It sits INSIDE `<MemberGate/>`: by the time this renders, the container knows
 * there is a settled member. The remaining question is whether the member
 * operates this product, and the answer is `user.is_staff` — the one staff fact
 * the session already carries (`@stapel/auth-react`'s `useAuthSessionState`).
 *
 * It REFUSES BY NAME rather than hiding or redirecting, which is the fleet
 * rule for a staff screen: a menu entry that vanishes teaches nobody that the
 * screen exists, and a redirect to sign-in tells a signed-in person they are
 * signed out. The panes underneath refuse by name too — this gate is the first
 * of the two, not a replacement for either.
 */
import type { ReactElement } from "react";
import { Alert, Typography } from "antd";
import { Outlet } from "react-router";
import { useT } from "@stapel/core";
import { useAuthSessionState } from "@stapel/auth-react";
import { STOREFRONT_I18N_KEYS } from "./i18n/keys.js";

export function AdminGate(): ReactElement {
  const t = useT();
  const { user } = useAuthSessionState();

  if (user?.is_staff === true) return <Outlet />;

  return (
    <Alert
      type="warning"
      showIcon
      data-testid="admin-gate-refusal"
      title={t(STOREFRONT_I18N_KEYS.adminRefusedTitle)}
      description={
        <Typography.Paragraph>
          {t(STOREFRONT_I18N_KEYS.adminRefusedBody)}
        </Typography.Paragraph>
      }
    />
  );
}
'''

PUBLIC_MAIN_TSX = '''\
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import "./stapel-tokens/tokens.css";
import { ModulesProvider } from "./modules.js";
import { router } from "./routes.js";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ModulesProvider>
      <RouterProvider router={router} />
    </ModulesProvider>
  </StrictMode>
);
'''


# Locales the pairs actually publish a catalogue for (`<pkg>/i18n/<locale>`).
# `en` is every pair's inlined floor and has no subpath of its own.
PAIR_LOCALES = ("ru", "es")


def render_public_modules_tsx(
    entries: list[dict], *, locale: str = "en", realtime: bool = False
) -> str:
    """``src/modules.tsx`` — one runtime + one provider + one catalogue per
    installed pair, a single `<StapelProvider>` carrying every client, and the
    mandate seam mounted inside it (spec §6.1 item 2).

    Three things this does that the monolith's registry does not:

     * it mounts `<MandateProvider>` with this container's own source, so the
       axis is available to the shell and the gate without `workspaces-react`.
     * it registers each pair's real `<pkg>/i18n/<locale>` catalogue when the
       app runs in a locale the pairs publish, and the container's own English
       floor LAST (spec §6.2 item 9).
     * it knows an L0 pair when it sees one: `@stapel/attributes-react` has no
       client, no queries and no backend HTTP surface at all, so it contributes
       a catalogue and nothing else. That is read off the absence of
       `create_runtime` in the registry, not off a flag someone has to set.
    """
    runtime_entries = [e for e in entries if e.get("create_runtime")]
    l0_entries = [e for e in entries if not e.get("create_runtime")]
    if not runtime_entries:
        raise ValueError(
            "a public container needs at least one pair with a runtime — an "
            "L0-only selection has no client for <StapelProvider> and no "
            "screens to mount."
        )
    # auth first when present: `<StapelProvider client={…}>` wants the client
    # whose seams carry token refresh and the verification-403 branch, and
    # that is the auth runtime's. Otherwise registry order decides, as in the
    # monolith.
    primary = next(
        (e for e in runtime_entries if e["key"] == "auth"), runtime_entries[0]
    )
    others = [e for e in runtime_entries if e is not primary]
    locale_suffix = locale[:1].upper() + locale[1:]
    localized = locale in PAIR_LOCALES
    # Cross-pair seams (`vocabularies` -> attributes' VocabularyClientProvider).
    # The storefront is the container that needed this first: a listing
    # composer's `ref_select` editor reads the client through attributes'
    # provider, and hand-wiring it is what every storefront was doing.
    seams = seam_pairs(entries)
    seam_imports = _seam_import_names(seams)
    # The site/brand seam. `GET <auth-base>site/` is core's own view, mounted
    # by stapel-auth's `urls_v1` (`get_site_urls()`), always on and `AllowAny`
    # — so the ADDRESS is identical in every fleet and the only thing a
    # container needs is the auth client. Which is also why this is gated on
    # the auth PAIR: without it there is no client whose baseUrl carries the
    # route, and a SiteProvider pointed at a module that does not serve `site/`
    # would 404 on every load.
    site_wired = any(e["key"] == "auth" for e in runtime_entries)

    lines: list[str] = [
        "/**",
        " * GENERATED — do not hand-edit the provider nesting below. This file",
        " * is the data-driven registry of this container's installed",
        " * @stapel/<module>-react pairs. Add or drop a pair by re-running",
        " * `stapel-frontend-repo-init --pairs …`, never by editing this",
        " * file's shape.",
        " */",
        'import type { ReactElement, ReactNode } from "react";',
        (
            "import { createI18n, createStapelQueryClient, MandateProvider, "
            'SiteProvider, StapelProvider } from "@stapel/core";'
            if site_wired
            else "import { createI18n, createStapelQueryClient, MandateProvider, "
            'StapelProvider } from "@stapel/core";'
        ),
        'import { registerShellI18n } from "@stapel/shell-react";',
    ]
    for e in entries:
        names = [n for n in (e.get("create_runtime"), e.get("provider"), e["register_i18n"]) if n]
        names += [n for n in seam_imports.get(e["package"], ()) if n not in names]
        lines.append(f'import {{ {", ".join(names)} }} from "{e["package"]}";')
        if localized:
            lines.append(
                f'import {{ {e["register_i18n"]}{locale_suffix} }} '
                f'from "{e["package"]}/i18n/{locale}";'
            )
    lines.append('import { registerStorefrontI18n } from "./i18n/keys.js";')
    lines.append('import { useStorefrontMandateSource } from "./mandateSource.js";')
    lines.append("")
    lines.append('const query = createStapelQueryClient({ cacheVersion: "0.0.0" });')
    lines.append(f"const i18n = createI18n({{ locale: {json.dumps(locale)} }});")
    lines.append("")
    for e in runtime_entries:
        key = e["key"]
        if key == "chat" and not realtime:
            lines.append(f"const {key}Runtime = {e['create_runtime']}({{")
            lines.append(f'  baseUrl: {json.dumps(pair_base_url(e))},')
            lines.append("  // Sockets OFF, stated rather than discovered: a WSGI")
            lines.append("  // deployment mounts no websocket route, and the pair's own")
            lines.append("  // default would otherwise derive a socket base and let")
            lines.append("  // every tab fail a handshake several times before falling")
            lines.append("  // back to polling. Re-generate with --realtime on an ASGI")
            lines.append("  // fleet and this line disappears.")
            lines.append("  realtime: { socketUrl: null },")
            lines.append("});")
        else:
            lines.append(
                f'const {key}Runtime = {e["create_runtime"]}'
                f'({{ baseUrl: {json.dumps(pair_base_url(e))} }});'
            )
    if seams:
        lines.append("")
        lines.append("// Cross-pair seam(s): the implementing pair's factory, read by")
        lines.append("// the DECLARING pair's provider below. Neither package imports")
        lines.append("// the other — this container is where the two ends meet.")
        for e in seams:
            lines.append(_seam_client_const(e))
    lines.append("")
    lines.append("// The `en` floor of every catalogue first, then this locale's real")
    lines.append("// catalogue on top, then the container's own copy last.")
    for e in entries:
        lines.append(f'{e["register_i18n"]}(i18n);')
    lines.append("registerShellI18n(i18n);")
    if localized:
        for e in entries:
            lines.append(f'{e["register_i18n"]}{locale_suffix}(i18n);')
        lines.append(f"// @stapel/shell-react publishes no `{locale}` catalogue yet, so its")
        lines.append("// English floor is registered under this locale too: a shell string")
        lines.append("// in the wrong language still reads as a sentence, while a missing")
        lines.append("// key reads as `shell.public.sign_in` on a button. UPSTREAM ASK.")
        lines.append(f"registerShellI18n(i18n, {json.dumps(locale)});")
    lines.append(f"registerStorefrontI18n(i18n, {json.dumps(locale)});")
    lines.append("")
    lines.append(
        f"export const INSTALLED_REACT_MODULES = {_ts_string_array([e['key'] for e in entries])} as const;"
    )
    lines.append("")
    if l0_entries:
        keys = ", ".join(e["key"] for e in l0_entries)
        lines.append("// L0 pairs (no client, no provider, no backend of their own):")
        lines.append(f"//   {keys}")
        lines.append("// They contribute a catalogue above and are used directly by the")
        lines.append("// pairs that render their editors — nothing to mount here.")
        lines.append("")
    if site_wired:
        lines.append("/**")
        lines.append(" * The FIRST FRAME's answer about this site, and the one kept if the")
        lines.append(" * bootstrap never lands. `<SiteProvider/>` requires a fallback")
        lines.append(" * because a brand that flickers in is worse than one that arrives:")
        lines.append(" * the shell reads `useOptionalSite()` and draws its own sign-in")
        lines.append(" * chrome with no brand until there is one.")
        lines.append(" *")
        lines.append(" * `brand: null` is the honest floor — a generator does not know a")
        lines.append(" * product's name, and inventing one puts a wrong wordmark on every")
        lines.append(" * page until the fetch corrects it. `matched: false` says exactly")
        lines.append(" * that: no registry row has answered for this host yet.")
        lines.append(" */")
        lines.append("const SITE_FALLBACK = {")
        lines.append('  host: typeof window === "undefined" ? "" : window.location.host,')
        lines.append("  matched: false,")
        lines.append("  primary: true,")
        lines.append(f"  locale: {json.dumps(locale)},")
        lines.append("  brand: null,")
        lines.append('  seo: { index: true, canonical_host: "" },')
        lines.append("} as const;")
        lines.append("")
    lines.append("/**")
    lines.append(" * The mandate seam. Inside `<StapelProvider>` because the derivation")
    lines.append(" * reads the active session manager the auth runtime registers, and")
    lines.append(" * above everything that renders, because the shell's menu and the")
    lines.append(" * member gate must read ONE answer.")
    lines.append(" */")
    lines.append("function MandateGateway({ children }: { children: ReactNode }): ReactElement {")
    lines.append("  const source = useStorefrontMandateSource();")
    lines.append("  return <MandateProvider source={source}>{children}</MandateProvider>;")
    lines.append("}")
    lines.append("")
    lines.append("export function ModulesProvider({ children }: { children: ReactNode }): ReactElement {")
    lines.append("  return (")
    lines.append("    <StapelProvider")
    lines.append(f'      client={{{primary["key"]}Runtime.client}}')
    if others:
        lines.append("      clients={{")
        for e in others:
            lines.append(f'        {e["key"]}: {e["key"]}Runtime.client,')
        lines.append("      }}")
    lines.append("      queryRuntime={query}")
    lines.append("      i18n={i18n}")
    lines.append("    >")
    indent = "      "
    for e in runtime_entries:
        lines.append(f'{indent}<{e["provider"]} runtime={{{e["key"]}Runtime}}>')
        indent += "  "
    for e in seams:
        lines.append(f'{indent}<{e["seam"]["provider"]} value={{{e["key"]}Client}}>')
        indent += "  "
    if site_wired:
        # Above the shell and above every screen: the brand names the page in
        # the header, in the legal footer and in `<html data-brand>`, and two
        # answers to "which site is this" is how a multibrand fleet ends up
        # showing one brand's footer under another brand's header.
        lines.append(
            f"{indent}<SiteProvider "
            f'client={{{primary["key"]}Runtime.client}} fallback={{SITE_FALLBACK}}>'
        )
        indent += "  "
    lines.append(f"{indent}<MandateGateway>{{children}}</MandateGateway>")
    if site_wired:
        indent = indent[:-2]
        lines.append(f"{indent}</SiteProvider>")
    for e in reversed(seams):
        indent = indent[:-2]
        lines.append(f'{indent}</{e["seam"]["provider"]}>')
    for e in reversed(runtime_entries):
        indent = indent[:-2]
        lines.append(f'{indent}</{e["provider"]}>')
    lines.append("    </StapelProvider>")
    lines.append("  );")
    lines.append("}")
    lines.append("")
    return "\n".join(lines)


# The container's own toolchain — the SAME pins the stapel-react monorepo
# builds its pairs with (its root package.json), not the newest majors on the
# registry. A generated app that type-checks under a different major than the
# packages it installs is a support question waiting to happen, and the day
# the fleet moves, both move together.
#
# The two `@stapel/*` entries are the exception that proves it: the monorepo
# carries them as `workspace:*`, so the published version IS the mirror
# (`npm view`, 2026-09-14 — eslint-plugin 0.13.3, tokens 0.8.0). They had
# drifted apart from the minimal template's copy above (^0.10.0 here, ^0.3.0
# there); both tables are now checked by `scripts/check_npm_peer_graph.py`,
# which reads THESE constants rather than a copy.
#
# `@stapel/eslint-plugin` moves to ^0.13.3 with the rest of the stale-pin
# backlog. 0.13.0 broadened `no-hardcoded-theme-mode` to flag a literal
# `mode`/`themeMode`/`colorMode` JSX attribute in ANY source file, which the
# generated container used to emit — and no longer does at this shell pin:
# `mode="light"` is written only BELOW `FRONTEND_SHELL_SELF_THEMING_FLOOR`,
# and `FRONTEND_SHELL_REACT_VERSION` is 0.18.1. The two pins have to move
# together or a scaffolded project's own `npm run lint` reports the generator.
#
# `@stapel/tokens` moves to ^0.8.0 with the `@stapel/tokens-antd` 0.17.3
# pin, not on its own: 0.17.3 DEPENDS on `"@stapel/tokens": "^0.8.0"` (a
# real dependency, not a peer), so a container holding an older range
# installs two copies of the token vocabulary — the bridge themed off one,
# the container's own `cssVar` calls reading the other.
#
# 2026-09-18: both raised again with the rest of the stale-pin backlog behind
# the 0.68.0-0.69.2 release chain — `npm view @stapel/eslint-plugin version`
# -> 0.16.0, `npm view @stapel/tokens version` -> 0.8.1. `FRONTEND_SHELL_REACT_
# VERSION` (0.19.0) still sits above `FRONTEND_SHELL_SELF_THEMING_FLOOR`, so
# the `no-hardcoded-theme-mode` widening this pair's rule went through at
# 0.13.0 still finds nothing to flag in the generated container.
PUBLIC_DEV_DEPS = {
    "@eslint/js": "^9.30.0",
    "@stapel/eslint-plugin": "^0.22.1",
    "@stapel/tokens": "^0.10.0",
    "@types/react": "^19.1.0",
    "@types/react-dom": "^19.1.0",
    "@vitejs/plugin-react": "^4.3.0",
    "eslint": "^9.30.0",
    "jsdom": "^26.1.0",
    "typescript": "^5.8.3",
    "typescript-eslint": "^8.35.0",
    "vite": "^6.0.0",
    "vitest": "^3.2.7",
}



# main.tsx imports the generated tokens.css, so dev and build regenerate it
# first: a fresh checkout cannot start without the --stapel-* properties.
_GEN_TOKENS = "stapel-tokens --theme ./stapel.theme.json --out ./src/stapel-tokens --targets core"


def render_public_package_json(
    entries: list[dict],
    *,
    name: str,
    core_version: str,
    query_version: str,
    antd_version: str,
    tokens_antd_version: str,
    shell_version: str,
    router_version: str,
) -> str:
    """``package.json`` for the container: every installed pair at its pinned
    minor, plus the support set a public surface always needs (core, query,
    antd + the token bridge, shell-react for `PublicShell`, react-router)."""
    deps = {
        "@stapel/core": f"^{core_version}",
        "@stapel/shell-react": f"^{shell_version}",
        "@tanstack/react-query": f"^{query_version}",
        "@stapel/tokens-antd": f"^{tokens_antd_version}",
        "antd": f"^{antd_version}",
        "react": "^19.1.0",
        "react-dom": "^19.1.0",
        "react-router": f"^{router_version}",
    }
    for entry in entries:
        deps[entry["package"]] = f'^{entry["version"]}'
    pkg = {
        "name": name,
        "private": True,
        "version": "0.0.0",
        "type": "module",
        "scripts": {
            "dev": f"{_GEN_TOKENS} && vite",
            "build": f"{_GEN_TOKENS} && tsc --noEmit && vite build",
            "preview": "vite preview",
            "lint": "eslint .",
            "test": "vitest run --passWithNoTests",
            "gen:tokens": _GEN_TOKENS,
            "gen:tokens:check": f"{_GEN_TOKENS} --check",
        },
        "dependencies": dict(sorted(deps.items())),
        "devDependencies": dict(sorted(PUBLIC_DEV_DEPS.items())),
    }
    return json.dumps(pkg, indent=2) + "\n"


def render_public_vite_config_ts(targets: list[dict] | list[str]) -> str:
    """``vite.config.ts`` — the dev proxy table for the fleet's backend
    prefixes.

    Every rule is a NAMED SUB-SURFACE (`/<mod>/api/`, `/<mod>/swagger/`,
    `/<mod>/schema.json`, `/<mod>/admin/`), never a bare module root. That is
    not tidiness: `location /listings` is a PREFIX match, so a bare rule sends
    `/l/…`-style SPA routes — and `/listings/12345` most of all — to the
    backend, and a listing page answers JSON. The bare root belongs to the
    router; the same list is written to `reserved-paths.json`, where
    `stapel/no-reserved-backend-route` checks the routes this app defines
    against it statically.

    *targets* is ``reserved_paths.proxy_targets_for``'s output — a list of
    ``{"path", "ws", "exact"}`` dicts (a plain string is still accepted, for
    a caller with nothing but a prefix list, and treated as
    ``{"path": s, "ws": False, "exact": s.endswith(".json")}``). A module
    that owns a websocket surface outside its own sub-surface set — stapel-
    video's `/ws/video` and its LiveKit signalling channel `/rtc`, both
    declared once in `reserved_paths._MODULE_EXTRA_SURFACES` — renders with
    `ws: true` so `npm run dev` upgrades the connection instead of the SPA
    fallback swallowing it. `exact: true` (the dotted `schema.json` surface,
    or a single endpoint like `/rtc`) suppresses the trailing slash a
    directory-style sub-surface gets.
    """
    rules = []
    for target in targets:
        if isinstance(target, str):
            target = {"path": target, "ws": False, "exact": target.endswith(".json")}
        path = target["path"]
        key = path if target.get("exact") else f"{path}/"
        opts = "target: backendTarget, changeOrigin: true"
        if target.get("ws"):
            opts += ", ws: true"
        rules.append(f'        "{key}": {{ {opts} }},')
    proxy = "\n".join(rules)
    return f'''\
/// <reference types="vitest/config" />
import {{ defineConfig, loadEnv }} from "vite";
import react from "@vitejs/plugin-react";

/**
 * GENERATED. In production this app is a dist-carrier image and the fleet's
 * OWN nginx is the single boundary that owns reserved paths, TLS, the proxy
 * table and the cache canon — this file never runs there. It is the DEV path:
 * `npm run dev` in front of a live backend, with the target an env var
 * (VITE_BACKEND_TARGET) and never a hardcoded host.
 *
 * The table below reserves each module's named sub-surfaces and NEVER a bare
 * module root — see render_public_vite_config_ts for why a bare root would
 * make a listing page answer JSON.
 */
export default defineConfig(({{ mode }}) => {{
  const env = loadEnv(mode, process.cwd(), "");
  const backendTarget = env.VITE_BACKEND_TARGET || "http://localhost:8000";

  return {{
    plugins: [react()],
    test: {{
      // One react-router instance for the app's modules and the shell's.
      server: {{ deps: {{ inline: [/@stapel\\//, /react-router/] }} }},
    }},
    server: {{
      host: true,
      port: 5173,
      strictPort: true,
      proxy: {{
{proxy}
      }},
    }},
  }};
}});
'''


def render_public_index_html(title: str) -> str:
    return f'''\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{title}</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
'''


def render_public_eslint_config_js() -> str:
    """``eslint.config.js`` — the guardrails, with both data-driven rules
    actually POINTED AT DATA.

    `stapel/no-reserved-backend-route` and `stapel/i18n-key-exists` are both
    no-ops without a catalogue, and a gate that cannot fail reads exactly like
    one that passes. So the config hands them this repo's own
    `reserved-paths.json` and this container's own key list — the keys
    generated code actually calls `t()` with. A pair's keys are deliberately
    NOT listed: an unknown key under a namespace no catalogue owns is treated
    as app-local by the rule, which is the false-positive policy that keeps it
    switched on.
    """
    keys = ",\n".join(f"          {json.dumps(k)}" for k in STOREFRONT_I18N_EN)
    return f'''\
// GENERATED — the frontend guardrails (@stapel/eslint-plugin) plus the
// TypeScript parser they need. Regenerating this repo rewrites this file;
// project-specific rules belong in a sibling config entry you add below.
import js from "@eslint/js";
import tseslint from "typescript-eslint";
import stapel from "@stapel/eslint-plugin";

export default tseslint.config(
  // JSON is ignored explicitly, and the reason is not obvious: the guardrail
  // preset's raw-token carve-out lists `**/stapel.theme.*` and
  // `**/*.theme.{{…,json}}`, which PULLS those JSON files into the lint set —
  // and then the TypeScript rules try to read `{{ … }}` as a block with a
  // dangling expression. Ignoring them here is the local fix; the preset
  // narrowing its carve-out to source files is the upstream one.
  // scripts/ui-wiring.mjs is a node script (stapel-tools), not app source.
  {{ ignores: ["dist/**", "node_modules/**", "src/stapel-tokens/**", "**/*.json", "scripts/ui-wiring.mjs"] }},
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...stapel.configs.recommended,
  {{
    settings: {{
      stapel: {{
        // The SPA must not claim a path the backend reserves. Without this
        // the rule silently checks nothing.
        reservedPathsFile: "./reserved-paths.json",
        // The container's own keys. An unknown key under a namespace no
        // catalogue owns is assumed app-local by the rule, so listing these
        // gates generated code without false-positiving on the pairs'.
        i18nKeys: [
{keys}
        ],
      }},
    }},
  }}
);
'''


# ---------------------------------------------------------------------------
# the shell: one layout over every route (navigation-templates spec §4.2, W0)
# ---------------------------------------------------------------------------
#
# Both shapes (`composition.react.shell`) write the same set of files; only
# their data differs: `src/nav.generated.ts` (manifests, every destination's
# absolute address, the two resolved trees), the chrome component (one
# `<PublicShell/>` or `<AppShell/>` that reads the session's three-state
# status), `src/routes.tsx` (one layout route, id `stapel-shell`, over every
# route), the own-pages seam (`src/app.pages.ts` written once, `src/AppPage.tsx`
# generated) and four generated gates.


def render_shell_nav_generated_ts(
    manifests: list[dict], *, paths: dict[str, str], has_accounts: bool, guest_wall: bool,
    staff_section: tuple[str, ...] = (), guest_walled: tuple[str, ...] = (),
    guest_hidden: tuple[str, ...] = (),
) -> str:
    """``src/nav.generated.ts`` for the shell: the installed manifests (the
    pairs', the container roots and the project's own pages), ``NAV_PATHS``
    (every routed destination's absolute address, as the route tree mounts
    it), and the resolved trees.

    The trees are ANCHORED: each entry's ``linkPath`` is replaced by its
    address from ``NAV_PATHS``. A manifest's relative path (``settings``) is
    relative to wherever a host nests its routes, and a menu link renders
    relative to the route that draws the chrome — which is now the root
    layout, so an unanchored ``settings`` would link to ``/settings``.
    """
    from .composition.react.shell import strip_private

    clean = [
        {"package": m["package"], "version": m["version"],
         "entries": [strip_private(e) for e in m["entries"]]}
        for m in manifests
    ]
    manifests_json = json.dumps(clean, indent=2)
    paths_json = json.dumps(dict(sorted(paths.items())), indent=2)
    member = "resolveMemberNav" if has_accounts else "resolvePublicNav"
    imports = sorted({member, "resolvePublicNav"})
    guest_tree = "RESOLVED_NAV_MEMBER" if (guest_wall and has_accounts) else "RESOLVED_NAV_PUBLIC"
    extra = ""
    if has_accounts and guest_wall and guest_hidden:
        guest_tree = "RESOLVED_NAV_MEMBER.filter((entry) => !GUEST_HIDDEN.has(entry.id))"
        extra += ("\n/** Member destinations a guest does not see (`guest.hide`). */\n"
                  f"const GUEST_HIDDEN: ReadonlySet<string> = new Set({json.dumps(sorted(guest_hidden))});\n")
    elif has_accounts and not guest_wall and guest_walled:
        guest_tree = ("[\n  ...RESOLVED_NAV_PUBLIC,\n  ...RESOLVED_NAV_MEMBER.filter(\n"
                      "    (entry) => GUEST_WALLED.has(entry.id) && "
                      "!RESOLVED_NAV_PUBLIC.some((p) => p.id === entry.id)\n  ),\n]"
                      ".sort((a, b) => a.order - b.order || a.id.localeCompare(b.id))")
        extra += ("\n/** Member destinations a guest sees as a wall to sign-in (`guest.wall`). */\n"
                  f"const GUEST_WALLED: ReadonlySet<string> = new Set({json.dumps(sorted(guest_walled))});\n")
    if has_accounts and staff_section:
        member_block = f"""/** The staff section: shown to a member whose session says `is_staff` only. */
const STAFF_SECTION: ReadonlySet<string> = new Set({json.dumps(sorted(staff_section))});

/** What a signed-in member who is staff is shown. */
export const RESOLVED_NAV_STAFF: readonly ResolvedNavEntry[] = anchor(
  {"resolveMemberNav"}(INSTALLED_NAV_MANIFESTS, overrides)
);

/** What a signed-in member is shown (no staff section). */
export const RESOLVED_NAV_MEMBER: readonly ResolvedNavEntry[] = RESOLVED_NAV_STAFF.filter(
  (entry) => !STAFF_SECTION.has(entry.id)
);"""
    else:
        member_block = None
    guest_note = (
        "a guest sees the member destinations too (`guest.memberDestinations: wall`):\n"
        " * opening one leads to sign-in with the way back, so nobody has to know a\n"
        " * destination exists before they can find it"
        if guest_wall and has_accounts else
        "a guest sees the public destinations only"
    )
    return f'''\
/**
 * GENERATED — do not hand-edit (stapel.composition.json `navigation.resolved.generated`
 * holds its hash). The nav data of this app: every installed pair's mirrored
 * nav manifest, the container's own sections and the project's own pages
 * (stapel.app-nav.json, project root). Add a screen of your own by adding an
 * entry there and a binding in src/app.pages.ts, then regenerate.
 */
import type {{ PackageNavManifest }} from "@stapel/core";
import type {{ NavOverridesFile, ResolvedNavEntry }} from "@stapel/shell-react";
import {{ {", ".join(imports)} }} from "@stapel/shell-react";
import stapelNavOverrides from "../stapel.nav.json";

export const INSTALLED_NAV_MANIFESTS: readonly PackageNavManifest[] = {manifests_json} as const;

/** Every routed destination's absolute address, as src/routes.tsx mounts it. */
export const NAV_PATHS: Readonly<Record<string, string>> = {paths_json};

const overrides = stapelNavOverrides as NavOverridesFile;

function anchor(entries: readonly ResolvedNavEntry[]): readonly ResolvedNavEntry[] {{
  return entries.map((entry) => ({{
    ...entry,
    linkPath: NAV_PATHS[entry.id] ?? entry.linkPath,
    ...(entry.children !== undefined ? {{ children: anchor(entry.children) }} : {{}}),
  }}));
}}

/** What an anonymous visitor may be shown. */
export const RESOLVED_NAV_PUBLIC: readonly ResolvedNavEntry[] = anchor(
  resolvePublicNav(INSTALLED_NAV_MANIFESTS, overrides)
);

{member_block or f"""/** What a signed-in member is shown. */
export const RESOLVED_NAV_MEMBER: readonly ResolvedNavEntry[] = anchor(
  {member}(INSTALLED_NAV_MANIFESTS, overrides)
);"""}
{extra}
/** What the shell shows a guest: {guest_note}. */
export const RESOLVED_NAV_GUEST: readonly ResolvedNavEntry[] = {guest_tree};

/** The member tree under its older name. */
export const RESOLVED_NAV: readonly ResolvedNavEntry[] = RESOLVED_NAV_MEMBER;
'''


def render_shell_nav_overrides_json(overrides: dict, *, seed_account: bool) -> str:
    """``stapel.nav.json``: the runtime override channel, carrying the
    block's destination choices (hidden, order, pinned) so the shipped
    resolver draws what the plan says."""
    out: dict = {}
    if seed_account:
        out[ACCOUNT_ROOT_ENTRY["id"]] = {"menuVisible": True, "order": ACCOUNT_ROOT_ENTRY["order"]}
    for entry_id, values in overrides.items():
        out.setdefault(entry_id, {}).update(values)
    return json.dumps({"overrides": out}, indent=2) + "\n"


SHELL_BRAND_TSX = '''\
function ShellBrand(): ReactElement {
  // The host-resolved wordmark when a <SiteProvider/> answers, the product's
  // title otherwise: the header never starts empty.
  const site = useOptionalSite();
  if (site?.brand != null) return <SiteBrand />;
  return (
    <Link to="/" data-testid="shell-brand" data-stapel-slot="brand">
      {TITLE}
    </Link>
  );
}
'''

SHELL_LEGAL_FOOTER_TSX = '''\
function ShellLegalFooter(): ReactElement | null {
  // The host's legal line when a <SiteProvider/> answers (SiteLegalFooter
  // reads useSite(), which throws without one); the links carry it otherwise.
  const site = useOptionalSite();
  return site != null ? <SiteLegalFooter /> : null;
}
'''

SIGN_IN_ENTRY_TSX = '''\
function SignInEntry(): ReactElement {
  // A guest's account entry. "Guest" is the session's own answer: a session
  // minted by an anonymous action (add to cart) is still a guest here.
  const t = useT();
  return (
    <Link to={SIGN_IN_PATH} data-testid="public-shell-sign-in" data-stapel-slot="account">
      <Button type="primary">{t(SHELL_I18N_KEYS.publicSignIn)}</Button>
    </Link>
  );
}
'''


def render_shell_chrome_tsx(
    *,
    shape: str,
    name: str,
    title: str,
    filled: dict[str, list[dict]],
    sign_in_path: str | None,
    has_accounts: bool,
    auth_wired: bool,
    badge_ids=(),
    shell_providers: list[tuple[str, str]] = (),
    phone_chrome: str = "dock",
    legal_links: list[tuple[str, str]] = (),
    staff_tree: bool = False,
    own_search: str | None = None,
) -> str:
    """The chrome component (``src/chrome.generated.tsx`` in a monolith,
    ``src/StorefrontShell.tsx`` in a split storefront): ``<PublicShell/>``
    for the ``storefront`` shape, ``<AppShell/>`` for ``app``.

    It reads the session's three-state status, never a two-state
    "authenticated": only a signed-in member gets the member tree and the
    member slot contents; a guest (no session, or a session minted by an
    anonymous action) gets the guest tree, the slot contents a guest may see
    and the sign-in entry whenever the product has accounts. The brand is
    never empty: the host's wordmark under a ``<SiteProvider/>``, the
    product's title otherwise.
    """
    from .create_project import shell_has_phone_chrome, shell_self_themes

    sources = nav_badge_sources(badge_ids) if shell_has_phone_chrome() else []
    sign_in = has_accounts and sign_in_path is not None
    guest_of = {slot: [e for e in embeds if e.get("surface", "any") != "member"]
                for slot, embeds in filled.items()}
    names: set[str] = set()

    def slot_jsx(slot: str, member: bool, extra: str = "") -> str | None:
        embeds = filled.get(slot, []) if member else guest_of.get(slot, [])
        parts = []
        if embeds:
            comp = slot_component_name(slot) + ("" if member else "Guest")
            names.add(comp)
            parts.append(f"<{comp} />")
        if extra:
            parts.append(extra)
        if not parts:
            return None
        single = len(parts) == 1 and parts[0].count("<") == 1
        return parts[0] if single else "<>" + "".join(parts) + "</>"

    lines = [
        "/**",
        f" * GENERATED — the app's chrome ({'PublicShell' if shape == 'storefront' else 'AppShell'},"
        " stapel.composition.json `navigation.resolved`).",
        " *",
        " * One chrome over every route (src/routes.tsx mounts it as the layout",
        " * route `stapel-shell`). It decides two things the shell cannot read for",
        " * itself: who is looking (the session's three-state status — a guest",
        " * session minted by an anonymous action is a guest here) and what each",
        " * slot holds for them. Change the composition and regenerate rather than",
        " * editing this file.",
        " */",
        'import type { ReactElement } from "react";',
    ]
    antd = (["Button"] if sign_in else []) + (["Space"] if legal_links else [])
    if antd:
        lines.append(f'import {{ {", ".join(antd)} }} from "antd";')
    lines.append('import { Link } from "react-router";')
    core = ["useOptionalSite"]
    if has_accounts:
        core.append("useActiveSessionStatus")
    if sign_in or legal_links:
        core.append("useT")
    lines.append(f'import {{ {", ".join(sorted(core))} }} from "@stapel/core";')
    if sign_in:
        lines.append('import { SHELL_I18N_KEYS } from "@stapel/shell-react";')
    chrome = "PublicShell" if shape == "storefront" else "AppShell"
    shell_names = [chrome, "SiteBrand"]
    if legal_links and shape == "storefront":
        shell_names.append("SiteLegalFooter")
    lines.append(f'import {{ {", ".join(shell_names)} }} from "@stapel/shell-react/default";')
    staff_tree = staff_tree and has_accounts and auth_wired
    if (shape == "app" or staff_tree) and auth_wired:
        lines.append('import { useAuthSessionState } from "@stapel/auth-react";')
    if own_search:
        lines.append('import { APP_PAGES } from "./app.pages.js";')
    for src in sources:
        lines.append(f'import {{ {src["hook"]} }} from "{src["package"]}";')
    for package, provider in shell_providers:
        lines.append(f'import {{ {provider} }} from "{package}";')
    trees = ["RESOLVED_NAV_GUEST"] + (["RESOLVED_NAV_MEMBER"] if has_accounts else []) + (
        ["RESOLVED_NAV_STAFF"] if staff_tree else [])
    lines.append(f'import {{ {", ".join(trees)} }} from "./nav.generated.js";')
    embeds_import_at = len(lines)
    lines.append("")
    lines.append(f"const TITLE = {json.dumps(title)};")
    if own_search:
        lines.append("/** The project's own search control (slots.search, bound in src/app.pages.ts). */")
        lines.append(f"const SearchControl = APP_PAGES[{json.dumps(own_search)}];")
    if sign_in:
        lines.append(f"const SIGN_IN_PATH = {json.dumps(sign_in_path)};")
    lines.append("")
    lines.extend(SHELL_BRAND_TSX.splitlines())
    if legal_links and shape == "storefront":
        lines.append("")
        lines.extend(SHELL_LEGAL_FOOTER_TSX.splitlines())
    if sign_in:
        lines.append("")
        lines.extend(SIGN_IN_ENTRY_TSX.splitlines())
    if legal_links:
        lines.append("")
        lines.append("/** The legal destinations every screen reaches (policy, data requests). */")
        lines.append("const LEGAL_LINKS: readonly (readonly [string, string])[] = [")
        for path, label in legal_links:
            lines.append(f"  [{json.dumps(path)}, {json.dumps(label)}],")
        lines.append("];")
        lines.append("")
        lines.append("function LegalLinks(): ReactElement {")
        lines.append("  const t = useT();")
        lines.append("  return (")
        lines.append('    <Space wrap size="small" data-testid="shell-legal-links">')
        lines.append("      {LEGAL_LINKS.map(([path, label]) => (")
        lines.append("        <Link key={path} to={path}>")
        lines.append("          {t(label)}")
        lines.append("        </Link>")
        lines.append("      ))}")
        lines.append("    </Space>")
        lines.append("  );")
        lines.append("}")
    lines.append("")

    account_guest_extra = "<SignInEntry />" if sign_in else ""
    lines.append(f"export function {name}(): ReactElement {{")
    if has_accounts:
        lines.append('  const member = useActiveSessionStatus() === "authenticated";')
    if (shape == "app" or staff_tree) and auth_wired:
        lines.append("  const { user } = useAuthSessionState();")
    if staff_tree:
        lines.append("  const staff = user?.is_staff === true;")
    for src in sources:
        lines.append(f'  const {src["var"]} = {src["hook"]}();')
    nav_expr = "member ? RESOLVED_NAV_MEMBER : RESOLVED_NAV_GUEST" if has_accounts else "RESOLVED_NAV_GUEST"
    if staff_tree:
        nav_expr = ("member ? (staff ? RESOLVED_NAV_STAFF : RESOLVED_NAV_MEMBER) : "
                    "RESOLVED_NAV_GUEST")

    props: list[str] = [f"      nav={{{nav_expr}}}"]
    if not shell_self_themes():
        props.append('      mode="light"')
    if shape == "storefront":
        props.append("      brand={<ShellBrand />}")
        if shell_has_phone_chrome():
            props.append(f'      phoneChrome="{phone_chrome}"')
        member_account = slot_jsx("topbar.end", True) or "<></>"
        guest_account = slot_jsx("topbar.end", False, account_guest_extra) or "<></>"
        if has_accounts:
            props.append(
                f"      accountSlot={{member ? {member_account} : {guest_account}}}")
        else:
            props.append(f"      accountSlot={{{guest_account}}}")
        for slot, prop in (("topbar.center", "searchSlot"), ("browsebar", "categorySlot"),
                           ("footer", "footer")):
            legal = ("<ShellLegalFooter />" "<LegalLinks />") if (
                slot == "footer" and legal_links) else ""
            if slot == "topbar.center" and own_search:
                member_jsx = guest_jsx = "SearchControl !== undefined ? <SearchControl /> : undefined"
            else:
                member_jsx = slot_jsx(slot, True, legal)
                guest_jsx = slot_jsx(slot, False, legal)
            if member_jsx is None and guest_jsx is None:
                continue
            if has_accounts and member_jsx != guest_jsx:
                props.append(
                    f"      {prop}={{member ? {member_jsx or 'undefined'} : "
                    f"{guest_jsx or 'undefined'}}}")
            else:
                props.append(f"      {prop}={{{guest_jsx or member_jsx}}}")
    else:
        props.append("      logo={<ShellBrand />}")
        if auth_wired and shell_self_themes():
            props.append("      staff={user?.is_staff === true}")
        member_slots: list[str] = []
        guest_slots: list[str] = []
        foot = ("sidenav.foot", "sheet.foot") if legal_links else ()
        member_slot_ids = list(dict.fromkeys([*filled, *foot]))
        for slot in member_slot_ids:
            if own_search and slot == "topbar.center":
                continue
            jsx = slot_jsx(slot, True, "<LegalLinks />" if slot in foot else "")
            if jsx:
                member_slots.append(f"{json.dumps(slot)}: {jsx}")
        guest_slot_ids = list(dict.fromkeys([*filled, "topbar.end", *foot]))
        for slot in guest_slot_ids:
            if own_search and slot == "topbar.center":
                continue
            extra = account_guest_extra if slot == "topbar.end" else ""
            if slot in foot:
                extra = "<LegalLinks />"
            jsx = slot_jsx(slot, False, extra)
            if jsx:
                guest_slots.append(f"{json.dumps(slot)}: {jsx}")
        if own_search:
            own = ('"topbar.center": SearchControl !== undefined ? <SearchControl /> : '
                   'undefined')
            member_slots.append(own)
            guest_slots.append(own)
        member_obj = "{ " + ", ".join(member_slots) + " }" if member_slots else "{}"
        guest_obj = "{ " + ", ".join(guest_slots) + " }" if guest_slots else "{}"
        if has_accounts and member_obj != guest_obj:
            props.append(f"      slots={{member ? {member_obj} : {guest_obj}}}")
        elif guest_slots or member_slots:
            props.append(f"      slots={{{guest_obj if guest_slots else member_obj}}}")
    if sources:
        props.extend(_nav_badges_lines(sources, "      "))

    body = [f"    <{chrome}", *props, "    />"]
    if shell_providers and shape == "app":
        lines.append("  const chrome = (")
        lines.extend(body)
        lines.append("  );")
        wrapped = "chrome"
        opened = "{chrome}"
        for _package, provider in reversed(shell_providers):
            opened = f"<{provider}>{opened}</{provider}>"
        lines.append("  // The member area's shared state (the active workspace) sits above")
        lines.append("  // the chrome and every member screen; a guest has none to share.")
        if has_accounts:
            lines.append(f"  return member ? {opened} : {wrapped};")
        else:
            lines.append(f"  return {opened};")
    else:
        lines.append("  return (")
        lines.extend(body)
        lines.append("  );")
    lines.append("}")
    lines.append("")
    if names:
        lines.insert(
            embeds_import_at,
            f'import {{ {", ".join(sorted(names))} }} from "./embeds.generated.js";')
    return "\n".join(lines)


#: ``src/app.labels.json`` — the project's own label texts, written once and
#: never regenerated. One object per locale: ``{"en": {"<labelKey>": "Parts"}}``.
APP_LABELS_JSON = '{\n  "en": {}\n}\n'


def render_app_labels_ts(own: list[dict], missing: tuple[str, ...] = ()) -> str:
    """``src/app.labels.generated.ts``: registers ``src/app.labels.json`` with
    the app's i18n, plus a visible placeholder for every own page whose label
    key the file does not name (``--strict`` refuses that as NAV-E11)."""
    placeholders = {
        e["labelKey"]: f"{e['id']} (no label in src/app.labels.json)" for e in own
        if e["id"] in missing}
    return f"""/**
 * GENERATED — registers the project's own label texts (src/app.labels.json,
 * which is yours and is never regenerated) with the app's i18n. An own page
 * whose label key that file does not name shows the placeholder below, so a
 * missing label is visible on screen; Studio's strict mode refuses it.
 */
import type {{ I18nDictionary, I18nEngine }} from "@stapel/core";
import labels from "./app.labels.json";

const PLACEHOLDERS: I18nDictionary = {json.dumps(placeholders, indent=2, sort_keys=True)};

export function registerAppLabels(i18n: I18nEngine): void {{
  const byLocale = labels as Readonly<Record<string, I18nDictionary>>;
  i18n.registerBundle("en", {{ ...PLACEHOLDERS, ...(byLocale["en"] ?? {{}}) }});
  for (const [locale, bundle] of Object.entries(byLocale)) {{
    if (locale !== "en") i18n.registerBundle(locale, bundle);
  }}
}}
"""


APP_PAGES_TS = '''\
/**
 * The project's own pages — written once by the scaffold, then yours.
 *
 * Each screen you add is three lines in three files:
 *   1. an entry in stapel.app-nav.json (project root): its id (`app.<screen>`),
 *      label key, icon, path, where it sits (top or under a parent such as
 *      `account.root`), who sees it (`surface`), and `via` when it is reached
 *      from another screen rather than from the menu;
 *   2. a binding here: the id -> the page component;
 *   3. its label text in src/app.labels.json: {"en": {"<labelKey>": "Parts"}}.
 * Then run `make nav-regenerate` at the project root: the page is mounted
 * inside the shell and placed in the navigation. A page renders its content
 * only — no own header, navigation or full-viewport frame.
 *
 * A component bound here can also fill the header's search slot: set
 * `navigation.slots.search` to its id ("app.search_box") in
 * stapel.composition.json and regenerate.
 */
import type { ComponentType } from "react";

export const APP_PAGES: Readonly<Record<string, ComponentType>> = {
  // "app.cart": CartPage,
};
'''

APP_PAGE_TSX = '''\
/**
 * GENERATED — mounts one of the project's own pages (src/app.pages.ts) inside
 * the shell, or names the missing binding instead of rendering nothing.
 */
import type { ReactElement } from "react";
import { APP_PAGES } from "./app.pages.js";
import { NavPlaceholder } from "./NavPlaceholder.js";

export function AppPage({ id }: { readonly id: string }): ReactElement {
  const Page = APP_PAGES[id];
  if (Page === undefined) {
    return (
      <NavPlaceholder
        entryId={id}
        component="APP_PAGES entry"
        pkg="src/app.pages.ts"
        missing={["a binding in src/app.pages.ts"]}
      />
    );
  }
  return <Page />;
}
'''

APP_NAV_JSON = """\
{
  "version": 1,
  "entries": []
}
"""


def render_shell_nav_test_ts(*, staff: bool = False) -> str:
    """G2 — the nav gate, both directions: every destination the menus offer
    is a mounted route, AND every mounted route is reached from the shell
    (`navigation.resolved.reach`) or declared a deliberate deep page."""
    text = """\
// @vitest-environment jsdom
/**
 * GENERATED — the nav gate (G2), both directions:
 *  1. every destination the menus offer is a mounted route;
 *  2. every mounted route is reached from the shell — a menu destination, an
 *     embed that opens it, a `via` screen, the home or the sign-in route — or
 *     is a deliberate deep page (an address with a parameter, or hidden on
 *     purpose). `navigation.resolved.reach` in stapel.composition.json says how.
 * A route added to src/routes.tsx by hand is reached by nothing and fails (2):
 * add the page through stapel.app-nav.json + src/app.pages.ts instead.
 */
import { describe, expect, it } from "vitest";
import type { RouteObject } from "react-router";
import type { ResolvedNavEntry } from "@stapel/shell-react";
import composition from "../../stapel.composition.json";
import { NAV_PATHS, RESOLVED_NAV_GUEST, RESOLVED_NAV_MEMBER } from "../nav.generated.js";
import { router } from "../routes.js";

const reach: Record<string, string> = composition.navigation.resolved.reach;

function join(prefix: string, path: string): string {
  if (path.startsWith("/")) return path;
  const base = prefix.replace(/\\/$/, "");
  return path === "" ? base || "/" : `${base}/${path}`;
}

function mountedPaths(routes: readonly RouteObject[], prefix = ""): Set<string> {
  const out = new Set<string>();
  for (const route of routes) {
    const here = route.path === undefined ? prefix : join(prefix, route.path);
    if (route.index === true) out.add(prefix || "/");
    else if (route.path !== undefined && route.element !== undefined) out.add(here || "/");
    for (const child of mountedPaths(route.children ?? [], here)) out.add(child);
  }
  return out;
}

function linked(entries: readonly ResolvedNavEntry[]): string[] {
  return entries.flatMap((entry) => [entry.linkPath, ...linked(entry.children ?? [])]);
}

describe("nav gate", () => {
  it("mounts a route for every menu destination", () => {
    const mounted = mountedPaths(router.routes);
    const offered = [...linked(RESOLVED_NAV_MEMBER), ...linked(RESOLVED_NAV_GUEST)];
    expect(offered.filter((path) => !mounted.has(path))).toEqual([]);
  });

  it("reaches every mounted route from the shell or declares it a deep page", () => {
    const mounted = [...mountedPaths(router.routes)].filter((path) => !path.endsWith("*"));
    expect(mounted.filter((path) => reach[path] === undefined)).toEqual([]);
  });

  it("finds every menu reason in the menus it names", () => {
    const offered = new Set([...linked(RESOLVED_NAV_MEMBER), ...linked(RESOLVED_NAV_GUEST)]);
    const menu = Object.entries(reach).filter(([, why]) => why.startsWith("menu:"));
    expect(
      menu.filter(([path, why]) => NAV_PATHS[why.slice(5)] !== path || !offered.has(path))
    ).toEqual([]);
  });
});
"""
    if staff:
        # The staff tree is a menu too: its destinations are offered and mounted.
        text = text.replace(
            "import { NAV_PATHS, RESOLVED_NAV_GUEST, RESOLVED_NAV_MEMBER } from",
            "import {\n  NAV_PATHS,\n  RESOLVED_NAV_GUEST,\n  RESOLVED_NAV_MEMBER,\n"
            "  RESOLVED_NAV_STAFF,\n} from",
        ).replace(
            "[...linked(RESOLVED_NAV_MEMBER), ...linked(RESOLVED_NAV_GUEST)]",
            "[\n      ...linked(RESOLVED_NAV_STAFF),\n      ...linked(RESOLVED_NAV_MEMBER),\n"
            "      ...linked(RESOLVED_NAV_GUEST),\n    ]",
        )
    return text


def render_shell_test_tsx(*, has_modules: bool, sign_in_path: str | None, shell_testid: str,
                          standalone_sign_in: bool = False) -> str:
    """G1 (every leaf route under the shell layout) and the anonymous home
    check (the shell and, when the product has accounts, a sign-in entry).
    ``standalone_sign_in``: the member area is the product and sign-in is a
    page of its own, so an anonymous visitor at `/` lands on that page, with
    no chrome around it."""
    if standalone_sign_in:
        return _render_standalone_sign_in_test(has_modules=has_modules, shell_testid=shell_testid)
    modules_import = (
        '    const { ModulesProvider } = await import("../modules.js");\n' if has_modules else "")
    app_open = "      <ModulesProvider>\n        " if has_modules else "      "
    app_close = "\n      </ModulesProvider>" if has_modules else ""
    sign_in_check = (
        f'    expect(container.querySelector(\'a[href="{sign_in_path}"]\')).not.toBeNull();\n'
        if sign_in_path else "")
    return f"""\
// @vitest-environment jsdom
/**
 * GENERATED — the shell gates.
 *  G1: every route renders inside the shell layout route (`stapel-shell`),
 *      except the full-screen routes `navigation.resolved.bare` lists.
 *  An anonymous visitor at `/` sees the shell{" and a sign-in entry" if sign_in_path else ""}.
 */
import {{ act }} from "react";
import {{ createRoot }} from "react-dom/client";
import {{ afterEach, describe, expect, it, vi }} from "vitest";
import type {{ RouteObject }} from "react-router";
import composition from "../../stapel.composition.json";
import {{ router }} from "../routes.js";

const bare: readonly string[] = composition.navigation.resolved.bare;

function outsideShell(routes: readonly RouteObject[], inShell: boolean, out: string[]): string[] {{
  for (const route of routes) {{
    const here = inShell || route.id === "stapel-shell";
    const leaf = (route.children ?? []).length === 0;
    if (leaf && (route.path !== undefined || route.index === true) && !here) {{
      out.push(route.path ?? "(index)");
    }}
    outsideShell(route.children ?? [], here, out);
  }}
  return out;
}}

describe("shell layout", () => {{
  afterEach(() => {{
    vi.unstubAllGlobals();
  }});

  it("mounts every route inside the shell layout route", () => {{
    expect(outsideShell(router.routes, false, []).filter((path) => !bare.includes(path))).toEqual([]);
  }});

  it("renders the shell{" and a sign-in entry" if sign_in_path else ""} for an anonymous visitor at /", async () => {{
    (globalThis as {{ IS_REACT_ACT_ENVIRONMENT?: boolean }}).IS_REACT_ACT_ENVIRONMENT = true;
    vi.stubGlobal(
      "matchMedia",
      (query: string) => ({{
        matches: false,
        media: query,
        onchange: null,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      }})
    );
    class Observer {{
      observe(): void {{}}
      unobserve(): void {{}}
      disconnect(): void {{}}
      takeRecords(): [] {{
        return [];
      }}
    }}
    vi.stubGlobal("ResizeObserver", Observer);
    vi.stubGlobal("IntersectionObserver", Observer);
    vi.stubGlobal("scrollTo", () => undefined);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{{}}", {{ status: 401, headers: {{ "Content-Type": "application/json" }} }}))
    );
    const {{ createMemoryRouter, RouterProvider }} = await import("react-router");
    const {{ routes }} = await import("../routes.js");
{modules_import}    const container = document.createElement("div");
    document.body.append(container);
    const root = createRoot(container);
    await act(async () => {{
      root.render(
{app_open}<RouterProvider router={{createMemoryRouter(routes, {{ initialEntries: ["/"] }})}} />{app_close}
      );
    }});
    await act(async () => {{
      await new Promise((resolve) => setTimeout(resolve, 50));
    }});
    expect(container.querySelector('[data-testid="{shell_testid}"]')).not.toBeNull();
{sign_in_check}    await act(async () => {{
      root.unmount();
    }});
    container.remove();
  }});
}});
"""


def _render_standalone_sign_in_test(*, has_modules: bool, shell_testid: str) -> str:
    text = render_shell_test_tsx(has_modules=has_modules, sign_in_path=None, shell_testid=shell_testid)
    text = text.replace(
        "renders the shell for an anonymous visitor at /",
        "sends an anonymous visitor at / to the sign-in page, outside the shell")
    text = text.replace(
        f"    expect(container.querySelector('[data-testid=\"{shell_testid}\"]')).not.toBeNull();\n",
        f"    expect(container.querySelector('[data-testid=\"{shell_testid}\"]')).toBeNull();\n"
        "    expect(container.querySelector('[data-testid=\"auth-panel\"]')).not.toBeNull();\n")
    text = text.replace(" *  An anonymous visitor at `/` sees the shell.",
                        " *  An anonymous visitor at `/` lands on sign-in, a page of its own.")
    return text


SHELL_LINT_TEST_TS = """\
/**
 * GENERATED — the shell lint: a page renders inside the shell layout, never
 * around it.
 *  - Only src/routes.tsx builds a router and only src/main.tsx mounts one: a
 *    second router (createBrowserRouter, <Routes>, <BrowserRouter>) is a tree
 *    the shell is not the layout of.
 *  - A page module draws content only: no full-viewport frame
 *    (`minHeight: "100vh"`), no own <header> or <nav> landmark — the shell
 *    owns the header and the navigation on every route.
 * What it cannot see: a page mounted correctly but linked from nowhere — the
 * nav gate (nav.test.ts) is that check.
 */
import { describe, expect, it } from "vitest";

const sources = import.meta.glob("../**/*.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

const OWN = new Set(["../routes.tsx", "../main.tsx"]);
// The frame of a page drawn outside the chrome (sign-in, `signInLayout: standalone`).
const FRAMES = new Set(["../StandaloneFrame.tsx"]);
const ROUTER = /createBrowserRouter|createMemoryRouter|createHashRouter|<BrowserRouter\\b|<HashRouter\\b|<Routes\\b|<RouterProvider\\b/;
const FRAME = /min-?[hH]eight:\\s*["']?100vh|<header\\b|<nav\\b/;

function isTest(file: string): boolean {
  return file.startsWith("./") || file.includes("/__tests__/");
}

describe("shell lint", () => {
  it("builds and mounts the router only where the scaffold does", () => {
    const offenders = Object.entries(sources)
      .filter(([file]) => !OWN.has(file) && !isTest(file))
      .filter(([, text]) => ROUTER.test(text))
      .map(([file]) => file);
    expect(offenders).toEqual([]);
  });

  it("keeps every page inside the shell's frame", () => {
    const offenders = Object.entries(sources)
      .filter(([file]) => !isTest(file) && !OWN.has(file) && !FRAMES.has(file))
      .filter(([, text]) => FRAME.test(text))
      .map(([file]) => file);
    expect(offenders).toEqual([]);
  });
});
"""


def render_generated_hash_test_ts(generated: list[str], *, frontend_prefix: str) -> str:
    """G4 — the generated files equal the hashes the scaffold recorded."""
    del generated
    return f"""\
/**
 * GENERATED — G4: the generated nav files are exactly what the scaffold
 * wrote (stapel.composition.json `navigation.resolved.generated`, SHA-256).
 * A hand edit fails here: change the composition (stapel.composition.json,
 * stapel.app-nav.json) and run `stapel-nav-regenerate` instead.
 */
import {{ describe, expect, it }} from "vitest";
import composition from "../../stapel.composition.json";

const files = import.meta.glob(["../**/*.ts", "../**/*.tsx"], {{
  query: "?raw",
  import: "default",
  eager: true,
}}) as Record<string, string>;

const recorded: Record<string, string> = composition.navigation.resolved.generated;
const PREFIX = {json.dumps(frontend_prefix)};

async function sha256(text: string): Promise<string> {{
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}}

describe("generated files", () => {{
  it("are byte-identical to what the scaffold recorded", async () => {{
    const drift: string[] = [];
    for (const [path, hash] of Object.entries(recorded)) {{
      const text = files[`../${{path.slice(PREFIX.length).replace(/^src\\//, "")}}`];
      if (text === undefined || (await sha256(text)) !== hash) drift.push(path);
    }}
    expect(drift).toEqual([]);
  }});
}});
"""


def render_app_nav_json(entries=()) -> str:
    """``stapel.app-nav.json`` (project root): the project's own pages, in the
    neutral entry shape (`id` app.<screen>, `labelKey`, `icon` from the
    neutral vocabulary, `path`, `level`, `parentId`, `menuVisibleDefault`,
    `surface`, `order`, `action`, `via`)."""
    return json.dumps({"version": 1, "entries": list(entries)}, indent=2) + "\n"
