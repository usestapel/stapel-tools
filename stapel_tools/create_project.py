"""
stapel-create-project — interactive project wizard.

Creates a complete Stapel project from scratch. Without flags, launches
an interactive wizard. All wizard steps can be bypassed via CLI flags.

Project types:
  monolith      Single Django service, Docker Compose (recommended)
  microservices Multiple services, NATS (or Kafka) bus, Docker Compose
  minimal       Single service, no Docker, SQLite, pip install only

Usage (interactive wizard):
    stapel-create-project

Usage (non-interactive):
    stapel-create-project my-app \\
        --type monolith \\
        --title "My App" \\
        --url https://myapp.com \\
        --company-name "ACME Corp" \\
        --company-email hello@myapp.com \\
        --modules auth \\
        --output-dir ~/Projects
"""

import argparse
import dataclasses
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from .composition.react.registry import FRONTEND_REACT_LIBS

# Registry pins — checked against each module's workspace-local pyproject.toml
# `version` on 2026-07-11 (static-scaffold-and-config.md §1.3/§6.1, owner
# directive: raise the registry to CURRENT local versions before wiring
# assemble_scaffold, not stale ones). `ahead_of_pypi=True` means the local
# checkout carries fixes the PyPI release does not yet have (compared against
# the live `pypi.org/pypi/<name>/json` version at the same date) — publishing
# those is the module owner's act, not stapel-tools'; this registry only
# records the fact so a scaffold assembled today is documented against what it
# actually got wired against. `pin` is NOT rendered as a git ref (no v{pin}
# tag exists upstream yet for the ahead-of-PyPI modules — inventing one would
# 404 on `pip install`); it is emitted as a comment above each requirements.txt
# line so a human/CI diff can see what "current" meant at generation time.
# The "upgrade libs to a newer pin" flow (re-stamp an existing project) is
# §25/§52 scope — NOT built here; see `assemble_scaffold`'s module docstring
# for the interface point future work should hang off.
STAPEL_LIBS = {
    "core": {
        "repo": "https://github.com/usestapel/stapel-core.git",
        "dir": "stapel_core",
        "required": True,
        "description": "Core framework (required)",
        # 0.44.2: the browser cookie branch of the WebSocket handshake plus the
        # origin allowlist that guards it (`STAPEL_WS_ALLOWED_ORIGINS`,
        # `stapel_core.jwt.E001`). The scaffold emits that setting, so it may
        # not pin a core that has never heard of it — the project would boot
        # with a socket every browser is turned away from.
        # 0.95.0: `manage.py run_seeds`, which the generated bootstrap.sh calls.
        # 0.97.0: contract profile 2 (additive; PIN002 refuses a ceiling below
        # the newest release). 0.98.0: the client-IP seam in
        # stapel_core.security (additive, old paths kept). 0.98.1: a shut
        # registration door under public_space is presets.W001, not E001 —
        # what lets --auth-kinds close the kinds it leaves out. 0.99.0:
        # declared error params (errors.json param_types) and the reworded-key
        # stale gate at generate_error_keys. 0.99.3: examples on the paginator
        # envelopes (the contract profile-1 golden follows it). 0.100.0:
        # delegated tokens (off unless STAPEL_DELEGATION opts in), shadow-row
        # conflicts keep both rows by default; the scaffold sets neither key,
        # and the bricks it pins floor on 0.100.0. 0.103.0: request-scoped
        # delegation context (stapel-docs 0.11.1 floors on it); delegated
        # workspace reads need stapel-workspaces >= 0.42.0, which the
        # registry pins. 0.101.0/0.102.0: config-gated URL surface, outbox
        # marks only broker-accepted events, one terminal Task outcome.
        # No migration; the scaffold sets no new key. 0.104.0: gated_urls
        # outside_canon and the INFO check mounts.I001 (additive, no migration).
        # 0.105.0/0.105.1: CdnRefField / CdnRefListField own the CDN
        # claim (E003 staged as a warning, W001 for the beat reconcile,
        # cdn_claims_sync / cdn_claims_audit); no migration, no new key.
        # 0.107.0: event store migration stapel_eventstore.0002 and the
        # stapel_eventstore.W001-W003 system checks (W003 warns on event-id
        # claims older than twice the retention).
        "pin": "0.109.5",
        "ahead_of_pypi": False,  # PyPI 0.109.5 @ 2026-12-29 (pypi.org JSON)
    },
    "auth": {
        "repo": "https://github.com/usestapel/stapel-auth.git",
        "dir": "stapel_auth",
        "required": False,
        "description": "Authentication (JWT, OAuth, OTP)",
        "default": True,
        # unique_phone / signed_in_client / otp_limiter_off (0.50.0), listed in
        # the service conftest's pytest_plugins.
        "pytest_plugin": "stapel_auth.testing",
        # 0.52.0: docs/schema.v2.json (contract profile 2), nine declared
        # success bodies. 0.53.0: celery became the optional extra
        # `stapel-auth[celery]` (see "celery_extra"), check W015 for a channel
        # whose login axis is off and registration axis on. 0.54.0: tokens
        # carry their session (sid), user.session_expired, migration 0030.
        # 0.55.0: a route block whose axis is off is not mounted, and the
        # guest, phone, OAuth, SSO, QR, passkey and magic-link doors plus four
        # surface axes are off by default; the scaffold states the doors (the
        # posture) and opens the surface its own screens and guest-keyed
        # writes call (_auth_model.surface_axes). No migration. 0.55.1: the
        # password management routes (methods, change, forced change) are
        # mounted with password login off (AUTH_PASSWORD_MANAGEMENT, default
        # on), and capabilities() reports every axis. 0.55.2: me/, logout/
        # and verify/ follow any sign-in door (a password-only project had
        # neither /me/ nor /logout/ on 0.55.0-0.55.1). 0.56.0: the OAuth 2.1
        # authorization server behind AUTH_OAUTH_SERVER (off; the scaffold does
        # not turn it on), one additive migration (0031). 0.57.0: lockout
        # tiers from LOCKOUT_THRESHOLDS / LOCKOUT_WINDOW (defaults unchanged).
        "pin": "0.58.4",
        "ahead_of_pypi": False,  # PyPI 0.58.4 @ 2026-12-29 (pypi.org JSON)
        # The extra a project whose requirements declare celery installs: the
        # library's background tasks run there (stapel_auth.W014 otherwise).
        "celery_extra": "celery",
    },
    "billing": {
        "repo": "https://github.com/usestapel/stapel-billing.git",
        "dir": "stapel_billing",
        "required": False,
        "description": "Billing & subscriptions",
        "default": False,
        # 0.26.0: reference payments and the provider registry; every new
        # setting defaults off, so the rendered settings do not change.
        # 0.28.0: the recipient and desk frozen on the payment (migration
        # 0012, expand-only, database defaults); payment calls refuse to run
        # inside a caller's transaction.
        "pin": "0.29.2",
        # 0.30.0 is skipped, the next release follows: the ceiling stays at
        # <0.30 and the pin gate passes over exactly this version.
        "skipped": ("0.30.0",),
        "ahead_of_pypi": False,  # PyPI 0.29.2 @ 2026-12-23 (pypi.org JSON)
    },
    "cdn": {
        "repo": "https://github.com/usestapel/stapel-cdn.git",
        "dir": "stapel_cdn",
        "required": False,
        "description": "File uploads & CDN",
        "default": False,
        # 0.31.4: a voice note is served with its audio Content-Type; no
        # migration, no new setting. 0.32.0: a private document downloads
        # under its original name; .3gp/.m4v accepted; no migration.
        # 0.33.0: stapel_cdn.testing (sweep survival) and the dry-run
        # sweep probe; no migration, no new setting.
        "pin": "0.36.2",
        "ahead_of_pypi": False,  # PyPI 0.36.2 @ 2026-12-29 (pypi.org JSON)
    },
    "notifications": {
        "repo": "https://github.com/usestapel/stapel-notifications.git",
        "dir": "stapel_notifications",
        "required": False,
        "description": "Email/push notifications",
        "default": False,
        # 0.33.0: the code facade (deliver_code / check_code, flash call off
        # until FLASH_CALL_PROVIDER is set) and erasure by address; additive,
        # no migration, a host that sets nothing behaves as 0.32.
        # 0.34.0: route axes; feed and push devices stay on (the bell and the
        # push pane the scaffold mounts), inbox and preferences default off.
        # 0.34.1: migration 0016 gives notificationlog.reason a database
        # default. 0.36.0: undelivered pushes in the feed and one summary after
        # quiet hours, both off by default; no migration, no new key emitted.
        # 0.37.0: a TYPES entry needs a `channels` list (E016; the scaffold
        # declares no types); migration 0018 adds a column with a default.
        "pin": "0.37.1",
        "ahead_of_pypi": False,  # PyPI 0.37.1 @ 2026-12-29 (pypi.org JSON)
    },
    "profiles": {
        "repo": "https://github.com/usestapel/stapel-profiles.git",
        "dir": "stapel_profiles",
        "required": False,
        "description": "User profiles",
        "default": False,
        # 0.23.0: the `profiles.social_graph` Function stapel-feed's home feed
        # reads (SOCIAL_GRAPH_FUNCTION); a lower pin answers 503 on /feed.
        # 0.24.0: avatar is a CdnRefField (AlterField, no DDL); the
        # claim is registered on every write path.
        "pin": "0.24.1",
        "ahead_of_pypi": False,  # PyPI 0.24.1 @ 2026-12-24 (pypi.org JSON)
        # The language catalogue (names + flags) a fresh app's settings screen
        # offers; empty until this runs (idempotent: fills only empty fields).
        "seed": ["python manage.py sync_languages"],
    },
    "translate": {
        "repo": "https://github.com/usestapel/stapel-translate.git",
        "dir": "stapel_translate",
        "required": False,
        "description": "Translations & i18n",
        "default": False,
        "pin": "0.9.1",
        "ahead_of_pypi": False,  # PyPI 0.9.1 @ 2026-11-20 (pip index versions)
    },
    "workspaces": {
        "repo": "https://github.com/usestapel/stapel-workspaces.git",
        "dir": "stapel_workspaces",
        "required": False,
        "description": "Workspaces & multi-tenancy",
        "default": False,
        # 0.41.0: phone invitations, join codes, join requests, access state
        # (additive, every new key off by default). 0.42.0: batch membership
        # answers (members_among / holders_among, which config/scopes.py's
        # chat provider calls), per-workspace connectors switch. 0.42.1: the
        # module's doors re-check the actor's mandate under the workspace
        # lock (no migration, host service calls unchanged). 0.43.0: route
        # axes; email invitations stay on, phone invitations, my invitations
        # and join codes default off; GET v1/capabilities. 0.43.1: migration
        # 0015 gives the invitation columns database defaults.
        "pin": "0.44.2",
        "ahead_of_pypi": False,  # PyPI 0.44.2 @ 2026-12-29 (pypi.org JSON)
    },
    "gdpr": {
        "repo": "https://github.com/usestapel/stapel-gdpr.git",
        "dir": "stapel_gdpr",
        "required": False,
        "description": "GDPR / data export & deletion",
        "default": False,
        # Appended to MIDDLEWARE after authentication (gdpr.W015): without it
        # an account in its closure grace period keeps every endpoint outside
        # stapel-gdpr with a token minted before the closure.
        "middleware": ["stapel_gdpr.guards.AccountClosureGuardMiddleware"],
        # 0.9.1: a timed-out account erasure can finish (late receipts
        # finalize it; gdpr_redrive_timeouts); 0.9.0 left it `deleting`.
        # 0.9.6: a failed archive deletion is retried, never orphaned; one
        # additive migration (0007), daily `reconcile_export_store` through
        # get_gdpr_beat_schedule().
        "pin": "0.10.3",
        "ahead_of_pypi": False,  # PyPI 0.10.3 @ 2026-12-29 (pypi.org JSON)
    },
    # --- second onboarding wave (2026-07-11, static-scaffold-and-config.md §2
    # follow-up): 14 sibling checkouts brought into the registry. Dict order
    # here IS the INSTALLED_APPS/requirements.txt emission order (known_libs
    # in assemble_scaffold is normalized to registry order) — alphabetical
    # placement happens to satisfy the one real inter-module dependency
    # ("attributes" < "categories"/"listings"/"tasks"), so no manual reorder
    # was needed; a future entry with a *hard* requires that sorts AFTER its
    # dependency would need explicit reordering (see "requires" below).
    # Publish update (2026-07-11): agent, attributes, calendar, categories,
    # currencies, listings, mailtrap, recordings and tasks are now on PyPI
    # (ahead_of_pypi=False, real pins below) — geo/chat/reviews/vault/video
    # remain unpublished (editable, see each entry's comment for why).
    "agent": {
        "repo": "https://github.com/usestapel/stapel-agent.git",
        "dir": "stapel_agent",
        "required": False,
        "description": "LLM facade (complete/translate/transcribe/summarize/image)",
        "default": False,
        "pin": "0.43.0",
        "ahead_of_pypi": False,  # PyPI 0.43.0 @ 2026-12-29 (pypi.org JSON)
        "http": True,
        "url_prefix": "agent/",
        "requires": [],
    },
    "attributes": {
        "repo": "https://github.com/usestapel/stapel-attributes.git",
        "dir": "stapel_attributes",
        "required": False,
        "description": "Typed attributes engine (feature-def/DTO/DAO) — L1 library",
        "default": False,
        # 0.6.1: the attributes-v2 minor that adds `ref_select` /
        # `ref_hierarchical_select` and the `VocabularyResolver` protocol
        # `stapel-vocabularies` implements — that module floors itself at
        # `stapel-attributes>=0.5`, so the old 0.3.3 pin and a vocabularies
        # selection could not resolve together at pip time.
        "pin": "0.9.6",
        "ahead_of_pypi": False,  # PyPI 0.9.6 @ 2026-12-17 (pip index versions)
        # No models/migrations/views/urls/comm surface of its own (its own
        # __init__.py: "This is an L1 library"). Not a Django app: absent from
        # INSTALLED_APPS, mounted nowhere — a pure pip dependency for
        # categories/listings/tasks to import.
        "http": False,
        "django_app": False,
        "requires": [],
    },
    "vocabularies": {
        "repo": "https://github.com/usestapel/stapel-vocabularies.git",
        "dir": "stapel_vocabularies",
        # Sorted FIRST of the attribute consumers, not alphabetically: its
        # AppConfig.ready() registers the VocabularyResolver stapel-attributes
        # validates ref_select configs with, and Django runs ready() in
        # INSTALLED_APPS order (the classified preset states the same order).
        "required": False,
        "description": "Reference vocabularies (levels, terms, edges) behind ref_select features",
        "default": False,
        "pin": "0.4.5",
        "ahead_of_pypi": False,  # PyPI 0.4.5 @ 2026-11-20 (pip index versions)
        # Its own `urls.py` contributes the `api/v1/` half, so the host mounts
        # it bare under `vocabularies/` — the third-wave shape, not
        # categories' `categories/api/`.
        "http": True,
        "url_prefix": "vocabularies/",
        # pyproject.toml: `stapel-attributes>=0.5,<1.0`. A FLOOR, not a
        # preference — the `VocabularyResolver` protocol this module
        # implements lives in L1, and without it every `ref_select` feature
        # in the deployment refuses to save while the term endpoints keep
        # answering.
        "requires": ["attributes"],
    },
    "calendar": {
        "repo": "https://github.com/usestapel/stapel-calendar.git",
        "dir": "stapel_calendar",
        "required": False,
        "description": "Calendar, events & scheduling",
        "default": False,
        "pin": "0.8.1",
        "ahead_of_pypi": False,  # PyPI 0.8.1 @ 2026-11-20 (pip index versions)
        "http": True,
        "url_prefix": "calendar/",
        "requires": [],
    },
    "categories": {
        "repo": "https://github.com/usestapel/stapel-categories.git",
        "dir": "stapel_categories",
        "required": False,
        "description": "Category tree & feature schema",
        "default": False,
        # 0.26.0/0.26.1: icons are CdnRefFields (AlterField, no DDL).
        "pin": "0.26.1",
        "ahead_of_pypi": False,  # PyPI 0.26.1 @ 2026-12-16 (pypi.org JSON)
        "http": True,
        # Onboarded 2026-07-11 assuming the "bakes api/ into its own urls"
        # second-wave shape (like calendar/video) — actually reads the SAME
        # as the first-8 libs: stapel-categories/urls.py's own docstring
        # says "Hosts keep mounting include('stapel_categories.urls') under
        # their .../api/ prefix" (no internal "api/" segment; only
        # "v1/") — mismount fix, 2026-07-20, verified against the sibling
        # checkout's actual urls.py, not just this registry's prior entry.
        "url_prefix": "categories/api/",
        "requires": ["attributes"],  # pyproject dependency, hard
        # A starter tree (fixtures/catalog/, written by the scaffold) so the
        # first publish has a category; a no-op once the catalog has rows.
        # A starter, not reference data: it runs AFTER the project's own
        # seeds, so a project that seeds its own categories boots with only
        # those, and one that seeds none still gets the starter tree.
        "starter_seed": ["python manage.py load_catalog --seed-if-empty"],
    },
    # The WebSocket substrate (stapel-realtime): a Django app with checks and
    # two comm Functions, no models and no urls of its own. Selected through
    # the "requires" of every module that SERVES a socket (chat, video); the
    # [channels,redis] extras are what a socket-serving host installs, and
    # `_wiring.render_wiring` emits CHANNEL_LAYERS, the signal transport and
    # the origin allowlist, and the ASGI router, whenever it is selected.
    "realtime": {
        "repo": "https://github.com/usestapel/stapel-realtime.git",
        "dir": "stapel_realtime",
        "required": False,
        "description": "WebSocket substrate (consumers, origin guard, channel-layer transport)",
        "default": False,
        # 0.2.4: an accepted socket closes 4401 when its token expires (needs
        # the `exp` stapel-core 0.100.0 stamps); stapel-chat 0.15.2 floors it.
        "pin": "0.3.2",
        "ahead_of_pypi": False,  # PyPI 0.3.1 @ 2026-12-23
        "http": False,
        "url_prefix": None,
        "extras": ["channels", "redis"],
        "requires": [],
    },
    "chat": {
        "repo": "https://github.com/usestapel/stapel-chat.git",
        "dir": "stapel_chat",
        "required": False,
        "description": "Chat & messaging (direct/group/support)",
        "default": False,
        # 0.14.1: the socket wire contract (docs/wire.json); 0.14.0 never
        # reached PyPI. REST unchanged, list anchors are opaque strings.
        # 0.15.0: access-restricted subject rooms, room topics, message
        # moderation, notifications (off by default); migrations 0010-0012
        # only add columns. config/scopes.py answers holds_capability and
        # can_moderate from the workspace role. 0.15.2: opt-in scoped subject
        # cards (`card_scoped`), path parameters described, four closed value
        # sets declared as enums; no migration. Floors stapel-realtime 0.2.4.
        # 0.15.3: the attachment link finds its conversation by id and admits
        # through the read gate, outside the active scope; no migration.
        # 0.15.4: an attachment described before the CDN measured it is not
        # cached as final; no migration, no wire change. 0.16.0: the location
        # attachment (LOCATION_ATTACHMENTS, off; AttachmentResponse.key is
        # nullable). 0.17.0: reply_preview, a message by id and
        # GET capabilities; no migration, no setting.
        # 0.18.0: attachments are a CdnRefListField; the hand-rolled
        # claim sync is gone (AlterField, no DDL, no setting).
        # 0.19.1: direct-message notifications (off), DIRECT_MESSAGE_AUTHORIZER,
        # groups of at most 50 others; no migration. 0.19.0 never reached PyPI.
        # 0.20.0: the workspace boundary (WORKSPACE_BOUNDARY, `auto` turns it
        # on where workspaces is installed), checks W014-W018, migrations
        # 0014-0015.
        "pin": "0.21.2",
        "ahead_of_pypi": False,  # PyPI 0.21.2 @ 2026-12-29 (pypi.org JSON)
        "http": True,
        "url_prefix": "chat/",
        # Its sockets are built on stapel-realtime (stapel_chat.E010/E011 refuse
        # to boot without it, its channel layer and a socket router).
        "requires": ["realtime"],
    },
    "currencies": {
        "repo": "https://github.com/usestapel/stapel-currencies.git",
        "dir": "stapel_currencies",
        "required": False,
        "description": "Currencies & exchange rates",
        "default": False,
        "pin": "0.1.10",
        "ahead_of_pypi": False,  # PyPI 0.1.10 @ 2026-11-20 (pip index versions)
        "http": True,
        "url_prefix": "currencies/",
        "requires": [],
        # Reference data a fresh app needs before the composer can price
        # anything (idempotent: a no-op once the table has rows).
        "seed": ["python manage.py load_default_currencies"],
    },
    "docs": {
        "repo": "https://github.com/usestapel/stapel-docs.git",
        "dir": "stapel_docs",
        "required": False,
        "description": "Workspace documents (folders, revisions, snapshot/CRDT collab)",
        "default": False,
        # 0.11.0: paging on the document/folder listings (no `limit` keeps
        # the bare array plus `X-Docs-Has-More`), delegated read-only guards,
        # one additive migration (listing indexes). 0.11.1: every delegation
        # guard reads core's request-scoped context; floors stapel-core 0.103.0.
        # 0.12.0: `render.render_pdf` behind the `[pdf]` extra; additive, no
        # migration.
        "pin": "0.12.0",
        "ahead_of_pypi": False,  # PyPI 0.12.0 @ 2026-12-24 (pypi.org JSON)
        "http": True,
        "url_prefix": "docs/",
        "requires": [],
    },
    "forms": {
        "repo": "https://github.com/usestapel/stapel-forms.git",
        "dir": "stapel_forms",
        "required": False,
        "description": "Admin-defined forms (schemas, anonymous submissions, response review)",
        "default": False,
        "pin": "0.6.5",
        "ahead_of_pypi": False,  # PyPI 0.6.5 @ 2026-11-20 (pip index versions)
        "http": True,
        "url_prefix": "forms/",
        "requires": ["attributes"],  # pyproject dependency, hard
    },
    "geo": {
        "repo": "https://github.com/usestapel/stapel-geo.git",
        "dir": "stapel_geo",
        "required": False,
        "description": "Geographic locations, geofiles & geocoding",
        "default": False,
        "pin": "0.4.2",
        # PyPI has 0.2.1, but the workspace checkout is 0.2.2 with a fix the
        # release lacks and a failing test blocks re-publishing — kept editable
        # (ahead of the last publishable release) until that test is green.
        "ahead_of_pypi": False,  # PyPI 0.4.2 @ 2026-11-20 (pip index versions)
        "http": True,
        "url_prefix": "geo/",
        "requires": [],
    },
    "listings": {
        "repo": "https://github.com/usestapel/stapel-listings.git",
        "dir": "stapel_listings",
        "required": False,
        "description": "Listings & catalog",
        "default": False,
        # 0.29.0: `listings.bookables`, the resolver the booking preset
        # registers for stapel-reservations' `listing` type (unpriced
        # listings included).
        # 0.31.0: images are CdnRefListFields; the save() claim override
        # is gone (AlterField, no DDL, no setting).
        "pin": "0.31.0",
        "ahead_of_pypi": False,  # PyPI 0.31.0 @ 2026-12-16 (pypi.org JSON)
        "http": True,
        # Same fix/rationale as "categories" above: stapel-listings/urls.py's
        # own docstring says hosts mount it under their own ".../api/"
        # prefix (no internal "api/" segment) — mismount fix, 2026-07-20.
        "url_prefix": "listings/api/",
        # attributes: pyproject dependency, hard. categories: publish calls the
        # `categories.features` comm Function (CATEGORY_FEATURES_FUNCTION) and
        # answers 500 (FunctionNotRegistered) without a provider, so a
        # selection of listings that leaves categories out cannot publish.
        "requires": ["attributes", "categories"],
    },
    "mailtrap": {
        "repo": "https://github.com/usestapel/stapel-mailtrap.git",
        "dir": "stapel_mailtrap",
        "required": False,
        "description": "Mail trap (dev/test outbound email capture)",
        "default": False,
        "pin": "0.2.2",
        "ahead_of_pypi": False,  # PyPI 0.2.2 @ 2026-12-17 (pip index versions)
        "http": True,
        "url_prefix": "mailtrap/",
        "requires": [],
    },
    "recordings": {
        "repo": "https://github.com/usestapel/stapel-recordings.git",
        "dir": "stapel_recordings",
        "required": False,
        "description": "Recording lifecycle, normalization & transcription",
        "default": False,
        # 0.48.2: a valid MP3 no longer fails convert on its temp file name.
        # 0.48.3: a resumed run measures its latency from the resume and the
        # value is bounded, so finalize no longer overflows the column.
        "pin": "0.48.3",
        "ahead_of_pypi": False,  # PyPI 0.48.3 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "recordings/",
        # Workspaces optional: without it the generated settings declare
        # STAPEL_RECORDINGS["OWNERSHIP"] = "user" (inject_recordings_ownership).
        "requires": [],
    },
    "reviews": {
        "repo": "https://github.com/usestapel/stapel-reviews.git",
        "dir": "stapel_reviews",
        "required": False,
        "description": "Reviews & ratings (target-generic)",
        "default": False,
        "pin": "0.8.1",
        "ahead_of_pypi": False,  # PyPI 0.8.1 @ 2026-11-20 (pip index versions)
        "http": True,
        "url_prefix": "reviews/",
        "requires": [],
    },
    "tasks": {
        "repo": "https://github.com/usestapel/stapel-tasks.git",
        "dir": "stapel_tasks",
        "required": False,
        "description": "Tasks & kanban boards",
        "default": False,
        "pin": "0.5.1",
        "ahead_of_pypi": False,  # PyPI 0.5.1 @ 2026-12-24 (pypi.org JSON)
        "http": True,
        "url_prefix": "tasks/",
        # attributes is a SOFT/optional seam here (features.py: import guarded
        # by attributes_available(), degrades to pass-through when absent) —
        # not declared as a hard "requires" (no pyproject dependency on it).
        "requires": [],
    },
    "vault": {
        "repo": "https://github.com/usestapel/stapel-vault.git",
        "dir": "stapel_vault",
        "required": False,
        "description": "Production secret storage (OpenBao/Vault facade)",
        "default": False,
        "pin": "0.1.7",
        "ahead_of_pypi": False,  # PyPI 0.1.7 @ 2026-11-13
        # A facade activated via STAPEL_SECRETS_PROVIDER (env), not a Django
        # app: no models/urls of its own. Not mounted in INSTALLED_APPS.
        "http": False,
        "django_app": False,
        "requires": [],
    },
    "video": {
        "repo": "https://github.com/usestapel/stapel-video.git",
        "dir": "stapel_video",
        "required": False,
        "description": "Video calls (rooms, lobby, LiveKit-backed by default)",
        "default": False,
        # 0.16.0: an empty MEDIA_BOUNDARY keeps the behaviour of 0.15 and warns
        # (W011); `proxy` needs the operator's own proxy, so it is not emitted.
        "pin": "0.16.1",
        "ahead_of_pypi": False,  # PyPI 0.16.1 @ 2026-12-24 (pypi.org JSON)
        "http": True,
        "url_prefix": "video/",
        # The lobby socket speaks the realtime v1 envelope (hard dependency).
        "requires": ["realtime"],
    },
    # stapel-search: the index behind the `search` pair every storefront
    # composite installs. Mounted bare: its own urls.py carries `api/v1/`.
    # stapel-geo is a PIP dependency of it (the geohash arithmetic), never an
    # app it installs, so it is not in "requires". Placed after the modules
    # whose facts its ready() subscribes to (one Action per registered source).
    "search": {
        "repo": "https://github.com/usestapel/stapel-search.git",
        "dir": "stapel_search",
        "required": False,
        "description": "Search index, facets, geo radius and ranking",
        "default": False,
        "pin": "0.18.8",
        "ahead_of_pypi": False,  # PyPI 0.18.8 @ 2026-12-29 (pypi.org JSON)
        "http": True,
        "url_prefix": "search/",
        "requires": ["attributes"],
        # Beat entries the generated settings merge into CELERY_BEAT_SCHEDULE
        # (stapel_search.W003); importable before Django is ready.
        "beat": ("stapel_search.tasks", "get_search_beat_schedule"),
    },
    "moderation": {
        "repo": "https://github.com/usestapel/stapel-moderation.git",
        "dir": "stapel_moderation",
        "required": False,
        "description": "Cross-target moderation (reports, verdicts, sanctions, appeals)",
        "default": False,
        # 0.10.0: evidence media is claimed (Report/Verdict cdn_claim);
        # no schema change.
        "pin": "0.10.3",
        "ahead_of_pypi": False,  # PyPI 0.10.3 @ 2026-12-24 (pypi.org JSON)
        "http": True,
        "url_prefix": "moderation/",
        "requires": [],
        # After the modules whose facts its ready() subscribes to (one Action
        # per target type's intake_events). The beat module imports settings
        # and nothing else, so the settings file can call it (W004).
        "beat": ("stapel_moderation.beat", "get_moderation_beat_schedule"),
    },
    "orders": {
        "repo": "https://github.com/usestapel/stapel-orders.git",
        "dir": "stapel_orders",
        "required": False,
        "description": "Cart, checkout and orders over opaque purchasables",
        "default": False,
        # 0.2.1: a visitor with no session reads the empty cart (200); 0.2.0
        # answered the cold guest read with 401.
        # 0.3.0: line images are CdnRefFields (AlterField, no DDL).
        "pin": "0.3.0",
        "ahead_of_pypi": False,  # PyPI 0.3.0 @ 2026-12-16 (pypi.org JSON)
        "http": True,
        # stapel_orders/urls.py contributes "v1/" under the host's prefix.
        "url_prefix": "orders/api/",
        # Purchasable-generic: it calls each type's resolver Function and
        # imports no sibling. What it sells comes from PURCHASABLE_TYPES — the
        # shop preset registers "listing" (stapel-shop >= 0.2.38); alone, the
        # empty registry is stapel_orders.E001 until a custom app registers one.
        "requires": [],
        # Not a shop companion: companions expand transitively, and classified
        # requires shop, so a companion here would put a cart into every
        # classified project. Select it explicitly: --modules shop orders.
        "beat": ("stapel_orders.beat", "get_orders_beat_schedule"),
        # Guest-admitting writes that may mint a guest session at the moment
        # they are taken (core's elevation seam; see _auto_anonymous_actions).
        # The cart is keyed on the guest account (SPEC-STAPEL-ORDERS §1), so
        # an anonymous add with no session is a 401 unless the SPA mints one.
        # The name is owned by @stapel/orders-react (ORDERS_ELEVATION_ACTIONS).
        "elevation_actions": ("orders.add_to_cart",),
        # Posture-derived (SPEC-STAPEL-ORDERS): local settings at the prototype
        # stage take payment as the mock provider, so a checkout is paid at
        # once; stapel_orders refuses "mock" at any other stage (E002/W002).
        "prototype_dev": {"PAYMENT": "mock"},
    },
    # ── Bricks not yet released into the scaffold ───────────────────────────
    # "released": False keeps a row inert: `--modules` lists it, but the
    # scaffold refuses it unless the caller passes --allow-unreleased.
    # stapel-assemble reports it as a gap. Every row below has its 0.1.0 on
    # PyPI, so "ahead_of_pypi" is False and --allow-unreleased renders the
    # PyPI requirement, not an editable sibling checkout. Releasing the brick
    # = drop "released" (tests/test_registry_bricks_wave.py).
    #
    # "companion_of": the modules this brick's preset.SETTINGS_DEFAULTS wires
    # it into. When a target is selected too, the generated settings merge the
    # fragment exactly like a composite's (_wiring.preset_modules); alone, the
    # fragment is not merged and the brick's own API still works.
    "promotions": {
        "repo": "https://github.com/usestapel/stapel-promotions.git",
        "dir": "stapel_promotions",
        "required": False,
        "description": "Promotions: discounts, promo codes and usage caps (an orders adjuster)",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "promotions/api/",
        "requires": [],
        "companion_of": ["orders"],
        "beat": ("stapel_promotions.beat", "get_promotions_beat_schedule"),
    },
    "delivery": {
        "repo": "https://github.com/usestapel/stapel-delivery.git",
        "dir": "stapel_delivery",
        "required": False,
        "description": "Delivery methods, rates, pickup points, address book and shipments (an orders adjuster)",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "delivery/api/",
        "requires": [],
        "companion_of": ["orders"],
        "beat": ("stapel_delivery.beat", "get_delivery_beat_schedule"),
        # Local settings at the prototype stage ship the auto-advancing demo
        # carrier (stapel_delivery refuses "mock" at any other stage).
        "prototype_dev": {"DEFAULT_CARRIER": "mock"},
    },
    "inventory": {
        "repo": "https://github.com/usestapel/stapel-inventory.git",
        "dir": "stapel_inventory",
        "required": False,
        "description": "Stock per location, holds and a movement ledger (an orders checkout hook)",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "inventory/api/",
        "requires": [],
        "companion_of": ["orders"],
        "beat": ("stapel_inventory.beat", "get_inventory_beat_schedule"),
    },
    "cms": {
        "repo": "https://github.com/usestapel/stapel-cms.git",
        "dir": "stapel_cms",
        "required": False,
        "description": "Public content: pages, blog, menus, SEO fields, scheduled publishing",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        # stapel_cms/urls.py contributes "api/v1/" under the host's prefix.
        "url_prefix": "cms/",
        "requires": [],
        "beat": ("stapel_cms.beat", "get_cms_beat_schedule"),
    },
    "courses": {
        "repo": "https://github.com/usestapel/stapel-courses.git",
        "dir": "stapel_courses",
        "required": False,
        "description": "Courses, lessons, progress, quizzes and certificates (a purchasable type for orders)",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "courses/api/",
        "requires": [],
        "companion_of": ["orders"],
        "beat": ("stapel_courses.beat", "get_courses_beat_schedule"),
    },
    "referrals": {
        "repo": "https://github.com/usestapel/stapel-referrals.git",
        "dir": "stapel_referrals",
        "required": False,
        "description": "Referral codes, attribution and rewards on qualifying facts",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        "url_prefix": "referrals/api/",
        "requires": [],
        "beat": ("stapel_referrals.beat", "get_referrals_beat_schedule"),
    },
    # Composite companions with no PyPI release yet: each joins its composite's
    # "companions" (feed: social, reservations: booking) and is expanded with
    # it only once released or under --allow-unreleased (_expand_with_requires).
    "feed": {
        "repo": "https://github.com/usestapel/stapel-feed.git",
        "dir": "stapel_feed",
        "required": False,
        "description": "Posts, comments, reactions and home/public/author feeds over the profiles follow graph",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        # stapel_feed/urls.py contributes "v1/" under the host's prefix.
        "url_prefix": "feed/api/",
        # profiles: the home feed reads `profiles.social_graph` and every card
        # `profiles.public_cards` (503 without a provider, never a guess).
        # cdn: post pictures are cdn refs described through `cdn.describe_many`.
        "requires": ["profiles", "cdn"],
    },
    "reservations": {
        "repo": "https://github.com/usestapel/stapel-reservations.git",
        "dir": "stapel_reservations",
        "required": False,
        "description": "Schedules, free slots and reservations over opaque bookables (no double booking)",
        "default": False,
        "pin": "0.1.0",
        "released": False,
        "ahead_of_pypi": False,  # PyPI 0.1.0 @ 2026-12-09 (pypi.org/simple)
        "http": True,
        # stapel_reservations/urls.py contributes "v1/" under the host's prefix.
        "url_prefix": "reservations/api/",
        # Bookable-generic: what it books comes from BOOKABLE_TYPES. The
        # booking preset registers "listing"; alone, the empty registry is
        # stapel_reservations.E001 until a custom app registers a type.
        "requires": [],
        # Reminders, completion of past reservations, attempt purge.
        "beat": ("stapel_reservations.beat", "get_reservations_beat_schedule"),
        # The payment seam's demo strategy; stapel-reservations refuses "mock"
        # outside the prototype stage (W002 there, E002 elsewhere).
        "prototype_dev": {"PAYMENT": "mock"},
    },
    # ── Composites (projections-and-composition §3/§4) ─────────────────────
    # A composite writes NO business logic: an INSTALLED_APPS/urls/config
    # preset over member modules + cross-domain Projection glue. Two flags
    # matter (grabli §5.8): "http": False — a composite mounts NO urls of its
    # own — but "django_app": True is REQUIRED anyway: the glue (Projection
    # declarations in the composite's app) only registers if the composite
    # itself is in INSTALLED_APPS. http=False does NOT imply django_app=False
    # here (unlike attributes/vault, which are not apps at all).
    # Composites sort AFTER their dependencies in this registry (required for
    # _expand_with_requires' registry-order output — see comment at the top).
    "shop": {
        "repo": "https://github.com/usestapel/stapel-shop.git",
        "dir": "stapel_shop",
        "required": False,
        "description": "Composite: shop — categories + attributes + listings + reviews (glue: reviews→listings rating projection); likes wait for stapel-engagement",
        "default": False,
        "pin": "0.2.39",
        "ahead_of_pypi": False,  # PyPI 0.2.39 @ 2026-11-05
        "http": False,          # mounts no /shop/api/ — glue only
        "composite": True,
        "django_app": True,     # app slot REQUIRED: Projection glue lives there
        "url_prefix": None,
        # "requires" is the preset's own member set (stapel_shop.preset
        # INSTALLED_APPS; tests/test_preset_registry.py holds them equal).
        "requires": ["categories", "attributes", "listings", "reviews"],
        # "companions": the backend half of every pair FRONTEND_COMPOSITES
        # installs that is not a preset member. Selected with the composite
        # so the storefront's pages have something to call (SE-1, SO-3);
        # not members, so a hand-wired host copying the preset can skip them.
        "companions": ["auth", "cdn", "currencies", "profiles", "search", "vocabularies"],
        # "engagement" joins requires when the module exists (minor bump).
    },
    "classified": {
        "repo": "https://github.com/usestapel/stapel-classified.git",
        "dir": "stapel_classified",
        "required": False,
        "description": "Composite: classified ads — shop + geo + search + moderation + vocabularies",
        "default": False,
        "pin": "0.12.0",
        "ahead_of_pypi": False,  # PyPI 0.12.0 @ 2026-12-23
        # Since stapel-classified 0.2.0 the composite mounts a surface of its
        # own (the conversation<->listing join and its cards) under
        # classified/api/ (its urls.py contributes v1/).
        "http": True,
        "composite": True,
        "django_app": True,     # reserved glue slot (see shop comment)
        "url_prefix": "classified/api/",
        "requires": ["shop", "geo", "vocabularies", "search", "moderation"],
        "companions": ["auth", "cdn", "chat", "currencies", "profiles"],
    },
    "booking": {
        "repo": "https://github.com/usestapel/stapel-booking.git",
        "dir": "stapel_booking",
        "required": False,
        "description": "Composite: bookable resources — calendar + listings",
        "default": False,
        "pin": "0.1.7",
        "ahead_of_pypi": False,  # PyPI 0.1.7 @ 2026-11-05
        "http": False,
        "composite": True,
        "django_app": True,     # reserved glue slot (see shop comment)
        "url_prefix": None,
        "requires": ["calendar", "categories", "listings"],
        # reservations: the booking action and the two histories (inert until
        # stapel-reservations is released; see _expand_with_requires).
        "companions": ["auth", "cdn", "profiles", "search", "vocabularies", "reservations"],
    },
    "social": {
        "repo": "https://github.com/usestapel/stapel-social.git",
        "dir": "stapel_social",
        "required": False,
        "description": "Composite: social surface — chat + profiles + reviews; likes wait for stapel-engagement",
        "default": False,
        "pin": "0.1.8",
        "ahead_of_pypi": False,  # PyPI 0.1.8 @ 2026-10-22
        "http": False,
        "composite": True,
        "django_app": True,     # reserved glue slot (see shop comment)
        "url_prefix": None,
        "requires": ["chat", "profiles", "reviews"],
        # feed: the community's main surface (inert until stapel-feed is
        # released; see _expand_with_requires).
        "companions": ["auth", "cdn", "feed"],
    },
}


# Frontend wiring registry — the published `@stapel/<key>-react` pairs, keyed
# by the SAME STAPEL_LIBS key so a project's `--modules` selection drives both
# sides by construction. A computed view since the registry split: each
# brick's nav entries and embeds are declared once, platform-neutrally, in
# `composition/bricks.py`; how React delivers them (package, version,
# providers, the component behind each id) is `composition/react/bindings.py`,
# which also carries the pin history and the per-pair notes this table had.
# (imported at the top of this module: FRONTEND_REACT_LIBS)

# ---------------------------------------------------------------------------
# Composite frontend presets — the product shapes (architect verdict,
# 2026-08-24: "stapel-booking / shop / social / classified mount no URLs; their
# frontend counterpart is the same thing one layer up").
#
# A composite backend (`stapel-shop`, `stapel-classified`, …) is not a service:
# its preset.py is INSTALLED_APPS + URL_INCLUDES + settings, i.e. a NAMED SET of
# other modules plus glue. Its frontend counterpart is exactly that and nothing
# more — a named set of pairs, the container-owned nav parents that make their
# submenu entries resolve, and the container's own pages. So there is no
# `@stapel/shop-react` package to build and never will be; there is this table.
#
# Each preset carries:
#   backend   the composite module in STAPEL_LIBS whose `requires` this mirrors
#   pairs     the registered pairs a container installs, in registry order
#   pending   pair key -> why it is NOT in `pairs` yet. Named rather than
#             omitted: "classified without moderation" is a product decision a
#             reader must see, not a silent gap. Each becomes a line the CLI
#             prints and a line in the generated README.
#   why       one line per pair that is NOT a backend member, saying what the
#             container needs it for — so nobody has to guess why a storefront
#             preset installs `cdn` when `stapel-shop` does not depend on it.
#
# What a preset EXPANDS to is computed, never hand-listed twice: the nav bundle
# is the members' own mirrors plus the container roots
# (`_frontend_templates.public_nav_manifests`), and the container pages are the
# ones the mount plan actually emits for that selection.
FRONTEND_COMPOSITES: dict[str, dict] = {
    "shop": {
        "backend": "shop",
        "description": "Storefront: catalogue, listings, reviews, search",
        "pairs": [
            "auth",
            "attributes",
            "categories",
            "cdn",
            "currencies",
            "listings",
            "profiles",
            "reviews",
            "search",
            "vocabularies",
        ],
        # orders is not a member: a storefront stays cart-free until the
        # selection names orders (`--modules shop orders`), which installs
        # @stapel/orders-react with it.
        "pending": {},
        "why": {
            "auth": "a storefront always generates sign-in",
            "currencies": (
                "one formatter for the whole fleet: prices on a card, in the "
                "composer and in a wallet are spelled the same way, and the "
                "composer's currency chooser is filled instead of the price "
                "field stating a code the seller cannot change"
            ),
            "profiles": "the seller's own settings screen",
            "cdn": "the photo pipe the listing composer publishes from",
            "search": "browse: the storefront's own way into the catalogue",
            "vocabularies": (
                "the terms behind a category's ref_select features — a "
                "vendor/model list too large to inline. Without it every "
                "ref field in the composer draws the unsupported notice "
                "and blocks the submit"
            ),
        },
    },
    "classified": {
        "backend": "classified",
        "description": "Classified ads: the shop shape plus place and messaging",
        "pairs": [
            "auth",
            "attributes",
            "categories",
            "cdn",
            "chat",
            "currencies",
            "geo",
            "listings",
            "moderation",
            "profiles",
            "reviews",
            "search",
            "vocabularies",
        ],
        "pending": {},
        "why": {
            "auth": "a storefront always generates sign-in",
            "currencies": (
                "one formatter for the whole fleet — see the shop preset; a "
                "classified's prices are the same prices"
            ),
            "moderation": (
                "stapel-classified registers listing and review report "
                "targets, and until this pair was installed nothing rendered "
                "a button for one: the queue, the appeals and the public "
                "policy disclosure are all this pair's screens"
            ),
            "profiles": "the seller's own settings screen",
            "cdn": "the photo pipe the listing composer publishes from",
            "search": "browse: the storefront's own way into the catalogue",
            "chat": "buyer↔seller messaging is the classified's own surface",
            "vocabularies": (
                "the terms behind a category's ref_select features — a "
                "vendor/model list too large to inline. Without it every "
                "ref field in the composer draws the unsupported notice "
                "and blocks the submit"
            ),
        },
    },
    "booking": {
        "backend": "booking",
        "description": "Bookable resources: listings on a calendar",
        "pairs": [
            "auth",
            "attributes",
            "calendar",
            "categories",
            "cdn",
            "listings",
            "profiles",
            "reservations",
            "search",
            "vocabularies",
        ],
        "pending": {},
        "why": {
            "auth": "a storefront always generates sign-in",
            "profiles": "the owner's own settings screen",
            "cdn": "photos of the resource being booked",
            "reservations": "the booking action and the two histories are this pair's screens",
            "search": "browse: finding a resource before booking it",
            "vocabularies": (
                "the terms behind a category's ref_select features — a "
                "vendor/model list too large to inline. Without it every "
                "ref field in the composer draws the unsupported notice "
                "and blocks the submit"
            ),
        },
    },
    "social": {
        "backend": "social",
        "description": "Social surface: profiles, messaging, reviews",
        "pairs": ["auth", "cdn", "chat", "feed", "profiles", "reviews"],
        "pending": {},
        "why": {
            "auth": "sign-in",
            "cdn": "avatars and attachments",
            "feed": "the feed is the community's main surface",
        },
    },
}


class CompositeError(SystemExit):
    """An unknown preset. Its own type so a caller can tell it from an IO
    failure and print the roster instead of a stack trace."""


def unreleased_pairs(keys: list[str]) -> list[str]:
    """Pair keys among ``keys`` that npm does not serve yet."""
    return [k for k in keys if FRONTEND_REACT_LIBS.get(k, {}).get("released", True) is False]


def composite_pairs(name: str, *, allow_unreleased: bool = False) -> list[str]:
    """The registered pairs a preset installs. Raises on an unknown preset (the
    roster is small and hand-curated — a typo must not silently scaffold a
    container with no pairs). A pair npm does not serve yet is left out unless
    ``allow_unreleased``; :func:`composite_report` names it."""
    preset = FRONTEND_COMPOSITES.get(name)
    if preset is None:
        raise CompositeError(
            f"unknown frontend preset {name!r}. Known: "
            f"{', '.join(sorted(FRONTEND_COMPOSITES))}"
        )
    unknown = [k for k in preset["pairs"] if k not in FRONTEND_REACT_LIBS]
    if unknown:
        raise CompositeError(
            f"preset {name!r} names pairs that are not registered: {unknown!r}. "
            "A preset is a SELECTION over FRONTEND_REACT_LIBS; register the pair "
            "there first."
        )
    held = set() if allow_unreleased else set(unreleased_pairs(preset["pairs"]))
    return [k for k in preset["pairs"] if k not in held]


def composite_nav_bundle(name: str, *, app_package: str = "app") -> list[dict]:
    """The preset's BAKED nav bundle: every member pair's mirrored manifest plus
    the container-owned roots its entries hang from (`account.root` always,
    `admin.root` only when a member pair declares an admin-level screen).

    Computed from the same function the generator uses, so the preset cannot
    promise a menu the container does not build."""
    from . import _frontend_templates as F

    entries = [{"key": k, **FRONTEND_REACT_LIBS[k]} for k in composite_pairs(name)]
    return F.public_nav_manifests(F.public_nav_pairs(entries), app_package=app_package)


def composite_nav_entries(name: str) -> list[dict]:
    """Flat view of the bundle above — every nav entry a preset's container
    resolves, pairs' and container's alike."""
    return [entry for m in composite_nav_bundle(name) for entry in m["entries"]]


def composite_container_pages(name: str, *, doc_type: str = "") -> list[str]:
    """The container's OWN pages for a preset: the two (or three) section
    landings it always writes, plus every cross-pair page the selection makes
    mountable (`ListingComposePage`) — the files a reader will actually find in
    `src/`, not a promise."""
    from . import _frontend_templates as F

    pairs = composite_pairs(name)
    entries = [{"key": k, **FRONTEND_REACT_LIBS[k]} for k in pairs]
    manifests = F.public_nav_manifests(
        F.public_nav_pairs(entries), app_package="app"
    )
    plan = F.build_public_route_plan(manifests)
    mounts = F.public_mount_plan(plan, {"doc_type": doc_type}, pairs=tuple(pairs))
    pages = ["src/StorefrontHome.tsx", "src/AccountHome.tsx"]
    if any(e["id"] == "admin.root" for m in manifests for e in m["entries"]):
        pages.append("src/AdminHome.tsx")
    pages.extend(sorted(mounts["pages"]))
    return pages


def composite_report(name: str) -> list[str]:
    """What a preset expands to, as printable lines — including the pending
    members BY NAME, because a preset that quietly ships without moderation is
    the kind of gap that gets discovered in production."""
    preset = FRONTEND_COMPOSITES[name]
    lines = [f"preset {name}: {preset['description']}"]
    lines.append("  pairs: " + ", ".join(composite_pairs(name)))
    lines.append(f"  nav entries: {len(composite_nav_entries(name))}")
    lines.append("  container pages: " + ", ".join(composite_container_pages(name)))
    for key, reason in preset["pending"].items():
        lines.append(f"  NOT INSTALLED — {key}: {reason}")
    for key in unreleased_pairs(preset["pairs"]):
        lines.append(
            f"  NOT INSTALLED — {key}: {FRONTEND_REACT_LIBS[key]['package']} is not "
            "on npm yet (stapel-create-project --allow-unreleased packs the sibling "
            "checkout)")
    return lines


# Support packages the generated app needs alongside any FRONTEND_REACT_LIBS
# selection — pins from the live npm registry (`npm view <pkg> version`,
# 2026-08-31), see the FRONTEND_REACT_LIBS docstring above for why npm (not
# the sibling checkout's workspace pin) is the source of truth here.
#
# THE SUBSTRATE MOVES WITH THE PAIRS. Every pin below is checked against the
# pairs' published `peerDependencies` by `scripts/check_npm_peer_graph.py`:
# raising the 17 pair pins and leaving this table behind is what broke the
# 0.55.5 e2e (ERESOLVE, not a missing version), and a pair can raise its own
# floor in another repo with no commit here at all.
FRONTEND_REACT_CORE_DEPS = {
    # 0.20.0, not 0.18.1: the attributes-v2 wave raised the floor again —
    # `@stapel/chat-react` 0.6.1, `@stapel/vocabularies-react` 0.1.0,
    # `@stapel/shell-react` 0.9.0 and `@stapel/tokens-antd` 0.8.1 all peer
    # `"@stapel/core": ">=0.20.0 <1.0.0"` (0.20.0 is where `useOptionalSite`
    # ships, which is what `<PublicShell/>`'s brand/legal slots read). An
    # older core is an ERESOLVE at install, not a subtle runtime gap. The
    # older reasons still hold underneath it and are why the pin is EXACT
    # rather than a wide range: the wave-4 pairs bind two core surfaces that
    # only exist from 0.15.0 — the mandate seam
    # (`MandateProvider`/`useMandate`, which `@stapel/listings-react`
    # declares as its peer floor) and the query encoder that APPENDS a
    # repeated key (`f.<slug>` is OR-within-slug for `@stapel/search-react`;
    # the symbol set did not change, only the behaviour, so a peer range
    # could not have caught it). A range as wide as `>=0.3.0 <1.0.0` does not
    # catch either — npm installs happily and the generated frontend fails at
    # BUILD time on a missing export, or worse, at RUNTIME on a silently
    # dropped filter.
    # 0.22.0, not 0.20.0, and the reason is one FIELD. `@stapel/core`'s
    # `NavEntry` grew `shortLabelKey` there (measured, not remembered: the
    # 0.20.0 and 0.21.0 tarballs' `dist/nav.d.ts` do not carry it, the 0.22.0
    # one does), and `@stapel/listings-react` 0.14.1 and
    # `@stapel/search-react` 0.15.0 now PUBLISH it — the short label the phone
    # dock draws, because five destinations across a phone cannot each carry
    # "Post a listing". The mirror emits what the pair publishes, and
    # `INSTALLED_NAV_MANIFESTS` is typed `readonly PackageNavManifest[]`, so
    # an older core turns that field into an excess-property error at BUILD
    # time — a generated project that does not compile, which is the one
    # failure mode a pin exists to prevent.
    #
    # 0.26.1 (2026-09-14): the stale-pin gate's whole backlog moved at once,
    # and two of the raised pairs carry a core floor ABOVE this table's old
    # 0.22.0 — `@stapel/categories-react` 0.31.4 and `@stapel/search-react`
    # 0.48.1 both peer `"@stapel/core": ">=0.26.0 <1.0.0"` (read off their
    # published `peerDependencies`, not remembered). Against 0.22.0 that is an
    # ERESOLVE at install for every project selecting either — the 0.55.5
    # shape again, which is why the pair pins and this table move in ONE
    # commit. `npm view @stapel/core version` -> 0.26.1; the reasons for the
    # floors underneath still hold, and nothing in 0.23.0…0.26.1 is a major
    # (the package's CHANGELOG carries no "Major Changes" heading at all), so
    # the surfaces the generated container binds are unchanged.
    #
    # 0.30.0 (2026-10-15): `npm view @stapel/core version` -> 0.30.0, the
    # minor that ships `SHELL_SLOT_IDS` and the `NavEmbed` type the pairs'
    # manifests now carry under `embeds`; `@stapel/shell-react` 0.20.0 peers it.
    #
    # 0.31.0 (2026-11-05): `npm view @stapel/core version` -> 0.31.0, the minor
    # with `NavEmbed.scope`/`routeProps` and `resolveEmbedProps`, which the
    # generated page wrappers call to fill a page's `page.actions` slot.
    #
    # 0.32.0 (2026-12-02): `npm view @stapel/core version` -> 0.32.0, the minor
    # with the `@stapel/core/dom` entry; `@stapel/shell-react` 0.21.0 and
    # `@stapel/tokens-antd` 0.23.0 both peer `>=0.32.0`.
    #
    # 0.33.0 (2026-12-02): `npm view @stapel/core version` -> 0.33.0, additive
    # (`themeBootstrapScript` in `@stapel/core/dom`).
    #
    # 0.34.0 (2026-12-09): `npm view @stapel/core version` -> 0.34.0, the minor
    # where every pair's client refreshes the session on 401 (the auth seam);
    # `@stapel/auth-react` 0.30.0 and later peer `>=0.34.0`.
    # 0.35.0 (2026-12-17): `npm view @stapel/core version` -> 0.35.0.
    # 0.36.1 (2026-12-17): `npm view @stapel/core version` -> 0.36.1.
    # 0.37.0 (2026-12-23): `npm view @stapel/core version` -> 0.37.0;
    # `@stapel/chat-react` 0.28.0 peers `>=0.37.0`.
    # 0.38.0 (2026-12-23): `npm view @stapel/core version` -> 0.38.0.
    # 0.38.1 (2026-12-23): `npm view @stapel/core version` -> 0.38.1.
    # 0.39.0 (2026-12-24): registry.npmjs.org `latest` -> 0.39.0; several
    # pinned pairs peer `>=0.39.0`.
    # 0.41.0 (2026-12-29): registry.npmjs.org `latest`; the whole set moved.
    "@stapel/core": "0.41.0",
    "@tanstack/react-query": "5.102.8",
}
# Only pulled in when >=1 selected module's registry entry has
# "default_component" set (i.e. the scaffold actually imports a `/default`
# antd-skinned component) — antd is a peer dep of those pairs, never of the
# headless-only ones (billing/calendar/recordings), so a project selecting
# only those stays antd-free.
FRONTEND_REACT_ANTD_DEPS = {
    "antd": "6.6.2",
    # 0.17.3, not 0.11.0: `@stapel/workspaces-react` 0.19.1 peers
    # `">=0.16.0"`, and 0.11.0 is therefore an ERESOLVE for any project that
    # selects workspaces — the 0.62.2 release-gating e2e, not anybody's
    # laptop (`check_npm_peer_graph.py`, which asks the registry rather than
    # a copy typed here). `npm view @stapel/tokens-antd version` -> 0.17.3
    # (2026-09-05); the pin is that command's output, and its own peer range
    # (`antd ">=6.0.0 <7"`) still holds against the `antd` pin above. The
    # reasons earlier floors existed still hold underneath: 0.11.0 was
    # `@stapel/calendar-react` 0.8.1's own floor, 0.8.0 is `@stapel/chat-
    # react` 0.6.1 and `@stapel/vocabularies-react` 0.1.0's, 0.7.0 is the
    # release whose bridge reads the neutral colour-role dictionary the
    # generated `stapel.theme.json` emits, and 0.5.0 was an ERESOLVE against
    # all 17 pairs.
    #
    # 0.22.0 (2026-09-14): raising the `profiles-react` pin to the published
    # 0.26.2 raised this floor with it — that release peers
    # `@stapel/tokens-antd ">=0.20.0"`, and the 0.17.3 pin was an ERESOLVE for
    # any project selecting profiles. Caught by `check_npm_peer_graph.py` in
    # the release-gating e2e, which is exactly the shape the 0.55.5 incident
    # put that gate there for: a pair raises a peer floor in ANOTHER repo and
    # no commit here says so. `npm view @stapel/tokens-antd version` ->
    # 0.22.0; its own peers (`@stapel/core ">=0.20.0 <1.0.0"`, `antd
    # ">=6.0.0 <7"`) hold against the pins above, and its `@stapel/tokens`
    # dependency is still `^0.8.0` — the range PUBLIC_DEV_DEPS carries.
    #
    # 0.22.1 (2026-09-18): the stale-pin backlog behind the 0.68.0-0.69.2
    # release chain — `npm view @stapel/tokens-antd version` -> 0.22.1, a
    # patch with no "Major Changes" heading; its peers are unchanged from
    # 0.22.0 and still hold against the pins above.
    #
    # 0.23.0 (2026-12-02): `npm view @stapel/tokens-antd version` -> 0.23.0;
    # the document runtime moved to `@stapel/core/dom` and is re-exported
    # unchanged; its `@stapel/core` peer floor is `>=0.32.0` (the pin above)
    # and it depends on `@stapel/tokens` ^0.9.0 (PUBLIC_DEV_DEPS).
    #
    # 0.24.0 (2026-12-23): `npm view @stapel/tokens-antd version` -> 0.24.0;
    # it depends on `@stapel/tokens` ^0.10.0 (PUBLIC_DEV_DEPS).
    "@stapel/tokens-antd": "0.24.2",
}

# Scripted-fullstack navigation (P1) — router deps for the generated
# frontend, added whenever routing is active (any of: `--auth`,
# `--landing`, or a selected pair's FRONTEND_REACT_LIBS entry carries a
# "nav" mirror — see `_write_frontend_scaffold`). `@stapel/shell-react`'s
# own peerDependencies pin `"react-router": ">=7.0.0 <8"` — the PLAIN `npm
# view react-router version` dist-tag is a v8 major (verified 2026-07-20:
# `8.2.0`), which would silently pull an incompatible major; the pin below
# is the latest v7 release instead (`npm view "react-router@^7" version` ->
# `7.18.3` on 2026-08-31, matching stapel-react's own shell-react
# devDependency range).
FRONTEND_ROUTER_DEPS = {
    "react-router": "7.18.3",
}

# `@stapel/shell-react` — published since 0.5.0 (`npm view
# @stapel/shell-react version` -> `0.5.0`, verified 2026-08-23; it 404'd at
# the 0.2.0 pin, which is why this constant used to carry an ahead-of-npm
# note). 0.5.0 is the minor that ships `PublicShell` and the two
# audience-named resolvers (`resolvePublicNav`/`resolveMemberNav`) the public
# storefront generator emits — a lower pin installs a shell with no public
# chrome at all. Added to deps whenever any selected pair contributes nav
# entries (`nav_wired_pairs` in `_write_frontend_scaffold`) — never for a
# project with routing active but no nav-bearing module (e.g. `--landing`
# alone never needs the shell).
FRONTEND_SHELL_REACT_PACKAGE = "@stapel/shell-react"
# 0.12.0 (`npm view @stapel/shell-react version`, 2026-09-02) — the minor where
# `resolveNav` carries `shortLabelKey` through, which is what the phone dock
# draws and what `@stapel/listings-react` 0.14.1 and `@stapel/search-react`
# 0.15.0 publish. Underneath it: 0.11.0's `phoneChrome`/`navBadges`, 0.10.0's
# `themeControl`, 0.9.0's brand and legal-footer slots off core's site seam
# (`useOptionalSite`), 0.8.0's classified layout and 0.7.2's `matchesLocation`
# fix for MULTI-SEGMENT relative paths (a nav entry like `workspaces/settings`
# highlights instead of never matching).
#
# The three floors below are separate numbers on purpose — each is the FIRST
# release carrying its contract, measured off that release's own published
# `.d.ts` rather than remembered, so a pin that ever moves BACK degrades the
# emission instead of emitting a prop the installed shell does not have.
#
# 0.18.1 (`npm view @stapel/shell-react version`, 2026-09-14) — raised with
# the rest of the stale-pin backlog, and it is the substrate half of that
# wave rather than a feature request: 0.12.0 was six minors behind what every
# generated project's pairs are built against. Everything between is ADDITIVE
# (the package's CHANGELOG carries no "Major Changes" heading; 0.13-0.18 add
# `scrolledChipRow`, a `headerSticky` default, `useRouteScrollReset` and the
# pinned-header seam), so the three floors below all stay satisfied and the
# container emits exactly what it emitted before. Its own peers
# (`@stapel/core ">=0.20.0 <1.0.0"`, `@stapel/tokens-antd ">=0.7.0"`,
# `react-router ">=7.0.0 <8"`) hold against the pins above.
#
# 0.19.0 (2026-09-18): same stale-pin backlog as the `@stapel/tokens-antd`
# bump above — `npm view @stapel/shell-react version` -> 0.19.0, additive
# over 0.18.1 (no "Major Changes" heading), peers unchanged.
#
# 0.20.0 (2026-10-15): `npm view @stapel/shell-react version` -> 0.20.0, the
# minor where both chromes take `slots` and `SHELL_TEMPLATES` /
# `shell-templates.json` ship (FRONTEND_SHELL_SLOTS_FLOOR below).
# 0.20.1 (2026-11-05): `npm view @stapel/shell-react version` -> 0.20.1, the
# patch with the shell cart icon (released with core 0.31.0).
# 0.22.0 (2026-12-23): `npm view @stapel/shell-react version` -> 0.22.0.
# 0.22.1 (2026-12-24): registry.npmjs.org `latest` -> 0.22.1.
# 0.25.0 (2026-12-29): registry.npmjs.org `latest`.
FRONTEND_SHELL_REACT_VERSION = "0.25.0"

#: `--locale`: en (every pair's inlined floor) plus the locales every pair
#: publishes a catalogue for (`<pkg>/i18n/<locale>`).
PROJECT_LOCALES = ("en", "ru", "es")

#: Django's own name for each `--locale`.
_LOCALE_NAMES = {"ru": "Русский", "es": "Español"}

_LOCALE_SETTINGS = """
# ─── Language (stapel-create-project --locale {locale}) ─────────────────────
# The product speaks one language ({name}): messages, emails and the admin.
# LANGUAGES holds it alone, so nothing negotiates another.
LANGUAGE_CODE = "{locale}"
LANGUAGES = [("{locale}", "{name}")]
"""


def _apply_locale_settings(settings_path: Path, locale: str) -> None:
    """Append the project's language to its settings (``--locale`` other than
    en; en keeps stapel-core's default and Django's full list)."""
    if locale == "en" or not settings_path.exists():
        return
    text = settings_path.read_text(encoding="utf-8")
    settings_path.write_text(
        text.rstrip("\n") + "\n" + _LOCALE_SETTINGS.format(locale=locale, name=_LOCALE_NAMES[locale]),
        encoding="utf-8")

# The first `@stapel/shell-react` release that themes ITSELF and reads the
# container's staff answer. Two facts, one release, because they are one
# change in the pair:
#
#   * `mode` becomes OPTIONAL. Up to and including 0.6.0 it is
#     `readonly mode: ThemeMode` — REQUIRED (verified against the 0.6.0
#     tarball's `dist/default/AppShell.d.ts` and `PublicShell.d.ts`), so a
#     generated container that stops passing it does not typecheck. From this
#     floor the shell follows the document's live `data-theme` through
#     `SkinTheme` and the prop only PINS a side.
#   * `AppShellProps` gains `staff` — the fact the container reads off auth's
#     session (`user.is_staff`), because the shell reads no session itself.
#
# Both are PUBLISHED as of 0.7.1 — `readonly mode?: ThemeMode` and
# `readonly staff?: boolean` read off the 0.7.1 tarball's own
# `dist/default/AppShell.d.ts` / `PublicShell.d.ts` (2026-08-27), not off the
# sibling checkout. Emitting them before that was the same "mirror ahead of
# npm" class that broke the 0.54.0 publish, wearing a TypeScript costume
# instead of a resolution one — so the emission stays gated on the PIN, not on
# memory: move `FRONTEND_SHELL_REACT_VERSION` and the generated container
# changes shape in the same commit. Below the floor a
# generated project keeps `mode="light"` (the published contract requires an
# answer, and a scaffold has no better one) and no `staff`, which leaves the
# admin section listed switched-off for everyone — wrong for staff, and
# honestly wrong rather than uncompilable.
FRONTEND_SHELL_SELF_THEMING_FLOOR = "0.7.1"


def shell_self_themes(version: str | None = None) -> bool:
    """Does the PINNED `@stapel/shell-react` theme itself and take `staff`?

    The pin is read at CALL time, never bound as a default: a default argument
    would freeze the value at import and make the answer unmovable by the very
    constant that is supposed to decide it.
    """
    version = FRONTEND_SHELL_REACT_VERSION if version is None else version

    def parts(text: str) -> tuple:
        out = []
        for chunk in text.split("."):
            digits = "".join(c for c in chunk if c.isdigit())
            out.append(int(digits) if digits else 0)
        return tuple(out)

    return parts(version) >= parts(FRONTEND_SHELL_SELF_THEMING_FLOOR)


# The first `@stapel/shell-react` release carrying `themeControl?: boolean` on
# both shells, and with it `<ShellThemeControl/>` at the foot of the Sider and
# the phone sheet. MEASURED, like the floor above: `themeControl` is absent
# from the 0.9.0 tarball's `dist/default/AppShell.d.ts` and present in
# 0.10.0's, and `dist/default/ShellThemeControl.js` first exists in 0.10.0.
#
# Nothing is EMITTED for it — the control is ON by default and the container
# wants the default. What the floor decides is the opposite: below it the
# container must keep pinning `mode`, and a pinned mode makes a theme switch
# that cannot switch anything. So this floor is what lets the generated
# container stop answering a question the shell now answers better.
FRONTEND_SHELL_THEME_CONTROL_FLOOR = "0.10.0"

# The first release carrying `phoneChrome?: "drawer" | "dock"` and
# `navBadges?: Readonly<Record<string, number>>` — both absent from 0.10.0's
# `dist/default/PublicShell.d.ts` and present in 0.11.0's.
#
# BOTH are emitted, and neither could be before: a `phoneChrome` prop the
# installed shell does not declare is a TypeScript error in a generated
# project, which is the failure this repo pins against.
FRONTEND_SHELL_PHONE_CHROME_FLOOR = "0.11.0"


def _shell_at_least(floor: str, version: str | None = None) -> bool:
    """Is the PINNED shell at or above *floor*? Reads the pin at CALL time for
    the same reason `shell_self_themes` does — a default argument freezes the
    answer at import and makes it unmovable by the constant that decides it."""
    version = FRONTEND_SHELL_REACT_VERSION if version is None else version

    def parts(text: str) -> tuple:
        out = []
        for chunk in text.split("."):
            digits = "".join(c for c in chunk if c.isdigit())
            out.append(int(digits) if digits else 0)
        return tuple(out)

    return parts(version) >= parts(floor)


def shell_has_theme_control(version: str | None = None) -> bool:
    """Does the pinned shell draw its own theme switch?"""
    return _shell_at_least(FRONTEND_SHELL_THEME_CONTROL_FLOOR, version)


def shell_has_phone_chrome(version: str | None = None) -> bool:
    """Does the pinned shell take `phoneChrome` and `navBadges`?"""
    return _shell_at_least(FRONTEND_SHELL_PHONE_CHROME_FLOOR, version)


# The first release where `AppShell` and `PublicShell` take
# `slots?: Partial<Record<ShellSlotId, ReactNode>>` (composition spec §2).
# Below it the container emits no `embeds.generated.tsx` and passes no
# `slots`, whatever the plan resolved.
FRONTEND_SHELL_SLOTS_FLOOR = "0.20.0"


def shell_has_slots(version: str | None = None) -> bool:
    """Does the pinned shell take `slots`?"""
    return _shell_at_least(FRONTEND_SHELL_SLOTS_FLOOR, version)

# The source-agnostic image renderer — added whenever a media source is wired
# (cdn, or a profiles avatar), so <Image meta={...image}> can render the
# StapelImage descriptor the backend denormalizes (AGENTS.md §7).
FRONTEND_IMAGE_PACKAGE = "@stapel/image"
# 0.4.2 (`npm view @stapel/image version`, 2026-08-31). `@stapel/search-react`
# peers `">=0.3.0"` and listings/profiles/cdn peer `">=0.2.0"`, so 0.3.0 was
# still resolvable — but the pin follows the registry, not the floor: a
# generated project that installs the pairs' own image renderer at a version
# BELOW what those pairs ship against gets two copies of it in the tree.
# 0.5.0 (`npm view @stapel/image dist-tags`, 2026-12-12): chat-react 0.26.0
# peers `">=0.5.0 <1.0.0"`. 0.6.1 (`npm view @stapel/image version`,
# 2026-12-16): what npm serves; every pair's peer range admits it.
# 0.6.2 (`npm view @stapel/image version`, 2026-12-17).
# 0.6.3 (`npm view @stapel/image version`, 2026-12-23).
# 0.8.0 (`npm view @stapel/image version`, 2026-12-30).
FRONTEND_IMAGE_VERSION = "0.8.0"


# Broker per project type: minimal never gets one, microservices requires one
# (services exchange events), monolith defaults to in-process + outbox — the
# outbox table already gives at-least-once without extra infra; NATS is the
# opt-in for worker isolation or a planned service split.
BROKER_DEFAULTS = {"monolith": "none", "microservices": "nats", "minimal": "none"}
BROKER_ALLOWED = {
    "monolith": ("none", "nats"),
    "microservices": ("nats", "kafka"),
    "minimal": ("none",),
}

# Dedicated broker for long-running Tasks (--task-broker). "none" means
# Tasks ride the Action transport (today's default). A monolith can keep
# Actions in-process while task.* events go through NATS to a worker
# (STAPEL_COMM["TASK_DISPATCH"]="bus"); microservices can split Tasks onto
# Kafka while events stay on NATS (STAPEL_BUS_BACKEND=routing).
TASK_BROKER_ALLOWED = {
    "monolith": ("none", "nats"),
    "microservices": ("none", "nats", "kafka"),
    "minimal": ("none",),
}


def _transports_for(broker: str) -> tuple[str, str]:
    """(ACTION_TRANSPORT, FUNCTION_TRANSPORT) for a broker choice."""
    if broker == "nats":
        return "bus", "nats"
    if broker == "kafka":
        # Kafka carries events; sync Functions fall back to internal HTTP
        # (configure FUNCTION_ROUTES) since there is no request-reply broker.
        return "bus", "http"
    return "inprocess", "inprocess"

PROJECT_TYPES = {
    "monolith": "Docker Compose monolith — single service, full infra (recommended)",
    "microservices": "Docker Compose microservices — multiple services, NATS/Kafka bus",
    "minimal": "Minimal — no Docker, SQLite, pip install only",
}


# ---------------------------------------------------------------------------
# Wizard helpers
# ---------------------------------------------------------------------------


def _ask(prompt: str, default: Optional[str] = None, required: bool = True) -> str:
    display = f"{prompt} [{default}]: " if default else f"{prompt}: "
    while True:
        value = input(display).strip()
        if not value and default is not None:
            return default
        if value or not required:
            return value
        print("  This field is required.")


def _ask_choice(prompt: str, choices: dict[str, str], default: Optional[str] = None) -> str:
    print(f"\n{prompt}")
    keys = list(choices)
    for i, key in enumerate(keys, 1):
        marker = " (recommended)" if key == default else ""
        print(f"  {i}. {choices[key]}{marker}")
    while True:
        raw = input(f"Choice [{'1' if default is None else str(keys.index(default) + 1)}]: ").strip()
        if not raw and default is not None:
            return default
        if raw.isdigit() and 1 <= int(raw) <= len(keys):
            return keys[int(raw) - 1]
        print(f"  Enter a number between 1 and {len(keys)}.")


def _ask_modules() -> list[str]:
    print("\nWhich modules to include?")
    selected = []
    for key, info in STAPEL_LIBS.items():
        if info["required"]:
            print(f"  [✓] {key:15} — {info['description']} (required)")
            selected.append(key)
        else:
            default_yes = info.get("default", False)
            hint = "Y/n" if default_yes else "y/N"
            choice = input(f"  [ ] {key:15} — {info['description']} [{hint}]: ").strip().lower()
            if (not choice and default_yes) or choice in ("y", "yes"):
                selected.append(key)
    return selected


def _ask_confirm(prompt: str) -> bool:
    answer = input(f"{prompt} [Y/n]: ").strip().lower()
    return answer in ("", "y", "yes")


# ---------------------------------------------------------------------------
# Project generation
# ---------------------------------------------------------------------------


def _write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _add_submodule(project_dir: Path, repo: str, target_dir: str):
    result = subprocess.run(
        ["git", "submodule", "add", repo, target_dir],
        cwd=project_dir,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"    Warning: git submodule add {target_dir} failed: {result.stderr.strip()}")
    else:
        print(f"    + submodule {target_dir}")


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9\-]", "-", name.lower()).strip("-")


def unreleased(modules: list[str]) -> list[str]:
    """Registry keys among ``modules`` that PyPI does not serve yet."""
    return [k for k in modules if STAPEL_LIBS.get(k, {}).get("released", True) is False]


def require_released(modules: list[str], *, allow_unreleased: bool = False) -> None:
    """Refuse a selection holding a brick with no PyPI release.

    ``allow_unreleased`` (``--allow-unreleased``) installs the sibling
    workspace checkout instead, a project that only builds inside the
    workspace."""
    pending = unreleased(modules)
    if pending and not allow_unreleased:
        names = ", ".join(f"stapel-{k}" for k in pending)
        raise ValueError(
            f"{names} not released on PyPI yet; a project selecting it would not "
            "install. Pass --allow-unreleased to install the sibling workspace "
            "checkout instead.")


def _expand_with_requires(
    modules: list[str], *, companions: bool = True, unreleased_companions: bool = False,
) -> list[str]:
    """Transitive closure of each module's hard ``requires`` (e.g. categories
    -> attributes), then re-ordered to STAPEL_LIBS registry order.

    A composite's ``companions`` (the backend of every frontend pair it
    installs beyond its own members) join the closure too, unless
    ``companions=False`` — the preset gate asks for the member set alone.
    A companion with no PyPI release (``"released": False``) joins only with
    ``unreleased_companions=True`` (``--allow-unreleased``): a released
    composite never pulls in a brick its pip install cannot resolve. A module
    named in ``modules`` itself is always kept.

    A hard requires is a real pyproject dependency (categories/listings on
    attributes) — without this expansion a project that only requested
    "categories" would ship a requirements.txt whose stapel-categories
    entry declares ``stapel-attributes>=0.3,<0.4`` that pip cannot resolve
    (attributes is not published to PyPI; only a project-local requirements
    line satisfies it). Silent, deterministic, idempotent: requesting the
    dependency explicitly too changes nothing.
    """
    needed = set(modules)
    changed = True
    while changed:
        changed = False
        for key in list(needed):
            info = STAPEL_LIBS.get(key, {})
            extra = [
                c for c in (info.get("companions", []) if companions else [])
                if unreleased_companions or STAPEL_LIBS.get(c, {}).get("released", True)
            ]
            deps = [*info.get("requires", []), *extra]
            for dep in deps:
                if dep not in needed:
                    needed.add(dep)
                    changed = True
    return [key for key in STAPEL_LIBS if key in needed]


# ---------------------------------------------------------------------------
# Project type generators
# ---------------------------------------------------------------------------


ROOT_README_MD = """\
# {title}

A Stapel project — Docker Compose, {compose_summary}.

## Dev — clone and go

```bash
git clone <this repo> && cd {slug_dir}
{dev_cmd}
```

{dev_note}

## Prod / stage

```bash
deploy/deploy.sh <env-file>   # refuses a dev/default env — see deploy/check-env.sh
```

{prod_note}
{checks_section}"""


def _write_agents_and_checks(
    project_dir: Path, slug: str, has_frontend: bool, has_media: bool = False,
    presenter_manage_dir: str | None = None, has_boot_contract: bool = False,
):
    """AGENTS.md (base OSS coding rules, §57 item 4) + `.pre-commit-config.yaml`
    (§57 item 5) — every project type. ``presenter_manage_dir`` (relative to
    the project root, "." for minimal, "svc-<slug>" for monolith) wires the
    PRESENTERS.MD freshness hook (§55; ``manage.py presenter_catalog
    --check``); None (microservices — per-service manage.py, follow-up)
    omits it."""
    from ._agents_template import AGENTS_MD, FRONTEND_SECTION, MEDIA_RENDER_SECTION
    from ._compose_templates import render_tokens
    from ._precommit_templates import (
        BOOT_CONTRACT_HOOK,
        PRE_COMMIT_CONFIG_BACKEND_ONLY,
        PRE_COMMIT_CONFIG_WITH_FRONTEND,
        presenter_catalog_hook,
    )

    # The image-rendering rule (§7) only when a media source is actually wired
    # — cdn, or a profiles avatar (avatar_image). Otherwise there is no
    # StapelImage on any payload and the rule would be noise.
    media_section = MEDIA_RENDER_SECTION if (has_frontend and has_media) else ""
    frontend_section = (
        render_tokens(FRONTEND_SECTION, {"SLUG": slug, "MEDIA_SECTION": media_section})
        if has_frontend
        else ""
    )
    agents_md = render_tokens(AGENTS_MD, {"FRONTEND_SECTION": frontend_section})
    _write(project_dir / "AGENTS.md", agents_md)
    config = (
        PRE_COMMIT_CONFIG_WITH_FRONTEND if has_frontend else PRE_COMMIT_CONFIG_BACKEND_ONLY
    )
    if presenter_manage_dir is not None:
        config += presenter_catalog_hook(presenter_manage_dir)
    if has_boot_contract:
        config += BOOT_CONTRACT_HOOK
    _write(project_dir / ".pre-commit-config.yaml", config)


def _generate_presenters_md(
    project_dir: Path, manage_dir: Path, settings_module: str,
    python: str | None = None,
) -> bool:
    """PRESENTERS.MD at the project root, through stapel-core's EXPORTED
    ``write_presenters_md()`` hook (§55 — the catalog API says explicitly it
    is the seam the scaffold generator calls; not reimplemented here).

    Best-effort by design: needs Django + stapel-core + the generated apps
    importable by *python* — true in stapel-assemble's environment and this
    repo's CI, not necessarily on a user machine that pip-installed
    stapel-tools alone. Failure prints a note with the manual command and
    returns False; it never fails the scaffold."""
    python = python or sys.executable
    out = (project_dir / "PRESENTERS.MD").resolve()
    script = (
        "import os, django\n"
        f"os.environ.setdefault('DJANGO_SETTINGS_MODULE', {settings_module!r})\n"
        "django.setup()\n"
        "from stapel_core.django.api.catalog import write_presenters_md\n"
        f"write_presenters_md({str(out)!r})\n"
    )
    import os as _os

    proc = subprocess.run(
        [python, "-c", script], cwd=manage_dir, capture_output=True, text=True,
        # No __pycache__/.pyc droppings inside the freshly generated tree —
        # they would make two generations of the same project byte-differ
        # (assemble_scaffold's determinism contract).
        env={**_os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )
    if proc.returncode != 0:
        print(
            "  note: PRESENTERS.MD not generated (stapel-core/Django not "
            "importable here — run `python manage.py presenter_catalog "
            "--out PRESENTERS.MD` once the project's requirements are "
            "installed). The presenter-catalog-check pre-commit hook keeps "
            "it fresh afterwards.",
            file=sys.stderr,
        )
        return False
    print("  generated PRESENTERS.MD (stapel-core presenter/swap catalog)")
    return True


def _write_shared_infra(project_dir: Path, frontends=None):
    """Configs referenced by the compose templates: nginx vhost and the
    postgres script that creates POSTGRES_MULTIPLE_DATABASES on startup.

    *frontends* (list of ``_compose_templates.Frontend``) decides what the SPA
    locations point at; ``None`` = the historical single app at ``/``.
    """
    from ._compose_templates import (
        NATS_CONF,
        NGINX_CONF,
        POSTGRES_ENSURE_DATABASES,
        render_nginx_conf,
    )

    _write(
        project_dir / "service-configs" / "nginx" / "nginx.conf",
        render_nginx_conf(NGINX_CONF, frontends),
    )
    ensure_script = project_dir / "service-configs" / "postgres" / "ensure-databases.sh"
    _write(ensure_script, POSTGRES_ENSURE_DATABASES)
    ensure_script.chmod(0o755)

    # Written ALWAYS, not only when broker="nats": compose mounts it by
    # path, and a missing file would make docker create a DIRECTORY there —
    # nats-server would silently fail to find its config. An extra file in
    # an NATS-less project is cheaper than that failure.
    _write(project_dir / "nats" / "nats.conf", NATS_CONF)


ENV_PRESETS = ("standalone", "studio")


def _write_env_local(
    project_dir: Path, ctx: dict, broker: str, task_broker: str,
    backend_upstream: str, env_preset: str = "standalone",
    billing_unconfigured: bool = False,
):
    """``.env.local`` — the COMMITTED dev environment (§57 item 7, revised by
    owner decision: a gitignored .env.local never reaches the next clone).
    Every value is DETERMINISTIC and recognizably a dev marker, never a
    secret: ``django-insecure-dev-*`` keys (refused at prod boot by
    stapel-core's existing prodguard prefix check), the ``stapel`` default
    DB password (refused by guard_db_password), ``admin`` superuser, and
    the ``STAPEL_LOCAL_ENV=1`` flag the generated ``deploy/check-env.sh``
    gate keys on. ``env_preset`` picks standalone (default) vs studio
    (email/oauth STUBS only — see _local_env_templates.py's docstring).

    ``billing_unconfigured`` — True when stapel-billing is selected and the
    project runs the library's own default payment provider
    (``_billing_dev_hatch_needed``): splices in
    ``DEV_BILLING_UNCONFIGURED_BLOCK`` (see _local_env_templates.py) so a
    fresh dev checkout can boot at all despite stapel_billing.E104. Never
    True for the prod template (.env.example) — that split is the guard."""
    from ._compose_templates import _broker_env
    from ._local_env_templates import DEV_BILLING_UNCONFIGURED_BLOCK, ENV_LOCAL_PRESETS

    if env_preset not in ENV_PRESETS:
        print(
            f"Error: env-preset '{env_preset}' is not valid (allowed: "
            f"{', '.join(ENV_PRESETS)})",
            file=sys.stderr,
        )
        sys.exit(1)

    slug = ctx["slug"]
    template = ENV_LOCAL_PRESETS[env_preset]
    text = template.format(
        # Deterministic on purpose — this file is committed; a random value
        # here would masquerade as a secret and churn every re-generation.
        postgres_password="stapel",
        secret_key=f"django-insecure-dev-{slug}-committed-local-only-never-deploy",
        jwt_secret_key=f"django-insecure-dev-{slug}-jwt-committed-local-only",
        superuser_password="admin",
        backend_upstream=backend_upstream,
        company_name=ctx["company_name"],
        company_email=ctx["company_email"],
        broker_env=_broker_env(broker, task_broker),
    )
    if billing_unconfigured:
        text += DEV_BILLING_UNCONFIGURED_BLOCK
    _write(project_dir / ".env.local", text)


def _write_deploy_scripts(project_dir: Path):
    """``deploy/`` — prod/stage deploy scripts with the hard dev-env gate
    (owner decision, §57 revision — see _deploy_templates.py) and the
    post-condition gate that checks the RESULT of ``up`` rather than the
    intention behind it. Emitted for every project type that ships a prod
    compose (monolith/microservices)."""
    from ._deploy_templates import (
        CHECK_ENV_SH,
        DEPLOY_SH,
        EACH_SH,
        PREFLIGHT_SH,
        RELEASE_STATIC_SH,
        SMOKE_SERVICES_SH,
        VERIFY_HOST_CONFIG_SH,
        VERIFY_STAND_STATE_SH,
    )

    scripts = {
        "check-env.sh": CHECK_ENV_SH,
        "deploy.sh": DEPLOY_SH,
        "preflight.sh": PREFLIGHT_SH,
        "verify-stand-state.sh": VERIFY_STAND_STATE_SH,
        "smoke-services.sh": SMOKE_SERVICES_SH,
        # Wave 2026-08-30 deploy-incident gates (see _deploy_templates.py):
        # host facts + releases/current canon, per-element outcomes, and the
        # config-outside-the-repo detector deploy.sh runs when a
        # host-config.manifest exists.
        "release-static.sh": RELEASE_STATIC_SH,
        "each.sh": EACH_SH,
        "verify-host-config.sh": VERIFY_HOST_CONFIG_SH,
    }
    for name, content in scripts.items():
        path = project_dir / "deploy" / name
        _write(path, content)
        path.chmod(0o755)


def _write_boot_contract(project_dir: Path):
    """``scripts/`` — the step runner every image bakes in, the canonical
    schema probe, and the meta-gate that keeps the next service from being
    written without them (see _boot_templates.py)."""
    from .new_service import _ensure_boot_contract_files

    _ensure_boot_contract_files(project_dir)


def _write_monitoring(project_dir: Path):
    """Prometheus scrape config + Grafana provisioning (datasource and the
    alert rules) + the opt-in monitoring compose overlay that reads them.

    The rule set is deliberately four facts, not one — see
    _monitoring_templates.py for the noDataState reasoning."""
    from ._monitoring_templates import (
        GRAFANA_ALERT_RULES_YAML,
        GRAFANA_DATASOURCE_YAML,
        MONITORING_COMPOSE_YML,
        PROMETHEUS_YML,
    )

    configs = project_dir / "service-configs"
    _write(configs / "prometheus" / "prometheus.yml", PROMETHEUS_YML)
    _write(
        configs / "grafana" / "provisioning" / "datasources" / "prometheus.yaml",
        GRAFANA_DATASOURCE_YAML,
    )
    _write(
        configs / "grafana" / "provisioning" / "alerting" / "rules.yaml",
        GRAFANA_ALERT_RULES_YAML,
    )
    _write(project_dir / "docker-compose.monitoring.yml", MONITORING_COMPOSE_YML)


def _append_prod_nginx_locations(project_dir: Path, upstream_service: str, prefixes: list[str]):
    """Append generated backend location blocks (admin + selected libs'
    canonical prefixes) to the prod nginx conf, same insertion discipline as
    stapel-new-service's per-service block (idempotent per prefix)."""
    from ._compose_templates import _nginx_location_path, nginx_prod_backend_location

    conf = project_dir / "service-configs" / "nginx" / "nginx.conf"
    if not conf.exists():
        return
    text = conf.read_text()
    for prefix in prefixes:
        modifier, path = _nginx_location_path(prefix)
        marker = f"location {modifier} {path} " if modifier else f"location {path} "
        if marker in text:
            continue
        insert_pos = text.rfind("}")
        if insert_pos == -1:
            return
        block = nginx_prod_backend_location(prefix, upstream_service)
        text = text[:insert_pos] + block + text[insert_pos:]
    conf.write_text(text)


# Sub-surfaces our canon's generic per-service URLconf (URLS_PY: health+api,
# admin.site.urls, get_dev_urls -> swagger/schema) would mount under a lib's
# OWN prefix if that lib became its own service tomorrow (a microservices
# split, or a future root-mount) — see URLS_PY in _templates.py. Deliberately
# NOT the bare module root: that belongs to the frontend router (a page can
# be named after its module, e.g. "/calendar" — the live-run collision this
# list exists to make impossible, in EITHER direction: forgetting a lib's
# backend surface, or over-reserving into the frontend's own namespace).
_MODULE_SUB_SURFACES = ("api/", "swagger/", "schema.json", "admin/")


def _reserved_paths_manifest(slug: str, feature_libs: list[str]) -> dict:
    """Single generated source of truth for every reserved backend path
    surface (owner directive, live-run "forgot /calendar in the proxy" bug,
    revised after the "/calendar page vs /calendar backend" collision it
    then caused by over-reserving a module's BARE root).

    nginx-local, prod-nginx and the Vite proxy all render off the
    ``"prefixes"`` list this returns — never re-derive it separately, or the
    three surfaces can drift apart again. The same dict is written verbatim
    to the generated project's own ``reserved-paths.json`` so a frontend
    lint rule can check route names against ``"prefixes"`` without
    re-encoding this logic in a second language.

    Fixed part: the service's own slug (today's actual, whole surface —
    health/api/admin/swagger genuinely all live under ``/<slug>/`` in the
    monolith) plus ``admin``/``staticfiles``/``media`` (framework-wide,
    independent of any lib selection). These reserve their ENTIRE subtree —
    unlike a lib's own prefix below, nothing under ``/<slug>/`` or
    ``/admin/`` is ever a legitimate frontend route today.

    Generated part, per selected HTTP lib: ONLY the named sub-surfaces in
    ``_MODULE_SUB_SURFACES`` (cross-checked against URLS_PY: api/, admin/,
    and get_dev_urls' swagger/schema) — never the module's bare root, and
    never an arbitrary sub-path (both are the frontend catch-all's).
    Headless libs (http=False) reserve nothing."""
    fixed = [f"{slug}/", "admin/", "staticfiles/", "media/"]
    modules: dict[str, list[str]] = {}
    for key in feature_libs:
        info = STAPEL_LIBS.get(key)
        if not info or not info.get("http", True):
            continue
        first_segment = (info.get("url_prefix") or f"{key}/").split("/", 1)[0]
        if not first_segment:
            continue
        modules[first_segment] = [
            f"{first_segment}/{sub}" for sub in _MODULE_SUB_SURFACES
        ]
    prefixes = list(fixed)
    for subs in modules.values():
        for sub in subs:
            if sub not in prefixes:
                prefixes.append(sub)
    # Socket routes live under the fleet's /ws/<mod>/ convention, outside the
    # module's own namespace (reserved_paths._MODULE_EXTRA_SURFACES, the same
    # declaration the storefront proxy reads). Proxied with the upgrade
    # headers; served only when the project runs the ASGI app (realtime).
    from .reserved_paths import _module_extra_entries

    sockets: list[str] = []
    extras: list[str] = []
    for key in feature_libs:
        for entry in _module_extra_entries(key):
            extras.append(entry["path"])
            if entry["ws"] and entry["path"].startswith("ws/"):
                sockets.append(f"{entry['path']}/")
    for sock in sockets:
        if sock not in prefixes:
            prefixes.append(sock)
    return {
        "slug": slug, "fixed": fixed, "modules": modules, "prefixes": prefixes,
        "sockets": sockets, "extras": extras,
    }


def _reserved_backend_prefixes(slug: str, feature_libs: list[str]) -> list[str]:
    """The reserved backend URL entries for a project — GENERATED from the
    actual lib selection via ``_reserved_paths_manifest`` (never a
    hand-maintained list). Bare entries (the slug, ``admin``) reserve their
    whole subtree; module entries (``"<mod>/api"`` etc.) reserve only that
    named sub-surface — see ``_reserved_paths_manifest``'s docstring.

    ``staticfiles``/``media`` are in the manifest's ``"fixed"`` list (for
    ``reserved-paths.json``/eslint) but NOT returned here: all three
    consumers already carry their OWN literal static/media block (``alias``
    in prod, a distinct proxy block in local-nginx/Vite) predating this
    generative list — appending them again here would duplicate/conflict
    with those, not complement them."""
    manifest = _reserved_paths_manifest(slug, feature_libs)
    # Trim the trailing slash the manifest carries for JSON/eslint
    # readability — the nginx/vite renderers below re-append it themselves
    # (and special-case the one dotted, extension-terminated entry).
    return [
        p[:-1] if p.endswith("/") else p
        for p in manifest["prefixes"]
        if p not in ("staticfiles/", "media/")
    ]


def _eslint_reserved_path_prefixes(slug: str, feature_libs: list[str]) -> list[str]:
    """The ``reservedPathPrefixes`` array for ``reserved-paths.json`` —
    schema agreed with ``@stapel/eslint-plugin``'s ``no-reserved-backend-
    route`` rule (stapel-react/packages/eslint-plugin/lib/data.js
    ``loadReservedPathCatalog``): a FLAT array of ``/``-leading,
    non-``/``-trailing path prefixes, admin/staticfiles/media plus each
    module's named sub-surfaces — deliberately NOT including the project's
    own slug (the eslint side's contract only covers the module/global
    surfaces a frontend route could plausibly guess at; the slug's own
    whole-subtree reservation is nginx/vite-only, enforced server-side
    regardless of what the frontend router defines). Never a bare module
    root — the rule's segment-boundary match already treats one as the
    frontend's, and the generator must not contradict that by listing one."""
    manifest = _reserved_paths_manifest(slug, feature_libs)
    prefixes = ["/admin", "/staticfiles", "/media"]
    for subs in manifest["modules"].values():
        for sub in subs:
            entry = f"/{sub[:-1] if sub.endswith('/') else sub}"
            if entry not in prefixes:
                prefixes.append(entry)
    # Every extra surface a selected module declares (/ws/chat, /rtc...), the
    # same entries `stapel-reserved-paths --check` re-renders.
    for extra in manifest["extras"]:
        if f"/{extra}" not in prefixes:
            prefixes.append(f"/{extra}")
    return prefixes


def _write_reserved_paths_json(project_dir: Path, slug: str, feature_libs: list[str]):
    """``reserved-paths.json`` at the project root — schema
    ``{"reservedPathPrefixes": [...]}``, the exact projection
    ``@stapel/eslint-plugin``'s ``no-reserved-backend-route`` rule reads
    (agreed with that plugin's own README/tests — do not add/rename keys
    without updating both sides). ``stapel-reserved-paths --check`` is the
    pre-commit drift gate that keeps this file in sync with stapel-tools'
    current module-sub-surface definition."""
    payload = {"reservedPathPrefixes": _eslint_reserved_path_prefixes(slug, feature_libs)}
    _write(project_dir / "reserved-paths.json", json.dumps(payload, indent=2) + "\n")


def _vite_proxy_rules(prefixes: list[str]) -> str:
    """The generated proxy table for vite.config.ts — backend prefixes +
    static/media, all pointed at the env-driven backendTarget.

    A bare entry (no ``/``, e.g. the slug or ``admin``) reserves its whole
    subtree (``"/x/"``, prefix-matched by Vite's proxy). A module entry
    (``"<mod>/api"`` etc.) reserves only that named sub-surface — appended
    with a trailing slash for a directory-style surface, or matched as-is
    for the one dotted, extension-terminated surface (``schema.json``) so a
    frontend route can never be shadowed by the rest of that module's
    namespace (the "/calendar page vs backend" collision this fixes)."""
    lines = []
    for prefix in [*prefixes, "staticfiles", "media"]:
        # Every entry is a directory-style whole-or-sub-surface reservation
        # EXCEPT the one dotted, extension-terminated surface (schema.json),
        # which is a single file and must not carry a trailing slash.
        key = prefix if prefix.endswith(".json") else f"{prefix}/"
        ws = ", ws: true" if prefix.startswith("ws/") else ""
        lines.append(f'        "/{key}": {{ target: backendTarget, changeOrigin: true{ws} }},')
    return "\n".join(lines)


def _frontend_react_entries(feature_libs: list[str]) -> list[dict]:
    """The project's selected libs, filtered to FRONTEND_REACT_LIBS and
    projected into the shape ``_frontend_templates.render_modules_tsx``
    consumes — registry order (same order STAPEL_LIBS/feature_libs already
    carries), never re-sorted, so the FIRST selected pair is deterministically
    the ``ModulesProvider`` default client."""
    return [
        {"key": key, **FRONTEND_REACT_LIBS[key]}
        for key in feature_libs
        if key in FRONTEND_REACT_LIBS and key not in pending_react_pairs(feature_libs)
    ]


def pending_react_pairs(feature_libs) -> list[str]:
    """Selected modules whose BACKEND is released while the React pair is not
    on npm (``released: False`` in its binding): the backend is installed, the
    pair is not, and the scaffold names it pending. A pair whose backend is
    unreleased too travels with ``--allow-unreleased`` (vendored), as before."""
    return [
        key for key in feature_libs
        if FRONTEND_REACT_LIBS.get(key, {}).get("released", True) is False
        and STAPEL_LIBS.get(key, {}).get("released", True) is not False
    ]


def _npm_spec(name: str, version: str) -> str:
    """The range ``package.json`` declares for *version* of *name*.

    Our own packages are EXACT. On 0.x a caret floats over patches, and a
    patch of one pair may raise its ``@stapel/core`` peer floor past the minor
    the project holds: the front end of an already generated project then
    stops building with no change in it. Third-party packages keep a caret."""
    return version if name.startswith("@stapel/") else f"^{version}"


def _render_frontend_package_json(
    rendered_base: str, react_entries: list[dict],
    *, routing_active: bool = False, shell_react_needed: bool = False,
    has_media: bool = False,
) -> str:
    """Injects the react-pair deps (+ their shared support deps, + antd/
    tokens-antd IFF at least one selected pair mounts a `/default` skin OR
    the scripted nav shell needs `<AppShell/>`), the router deps
    (``routing_active`` — P1, ``FRONTEND_ROUTER_DEPS``) and
    ``@stapel/shell-react`` (``shell_react_needed``) into the already
    SLUG-rendered ``PACKAGE_JSON`` template — via json.loads/dumps (not
    string tokens) so the result stays valid JSON regardless of key order or
    how many deps are added. Returns the input UNCHANGED (no parse
    round-trip at all) when there is nothing to inject — the exact current
    clean-shell output, byte for byte."""
    if not react_entries and not routing_active and not has_media:
        return rendered_base
    pkg = json.loads(rendered_base)
    deps = pkg.setdefault("dependencies", {})
    if has_media:
        deps[FRONTEND_IMAGE_PACKAGE] = _npm_spec(FRONTEND_IMAGE_PACKAGE, FRONTEND_IMAGE_VERSION)
    for entry in react_entries:
        deps[entry["package"]] = _npm_spec(entry["package"], entry["version"])
    for entry in react_entries:
        for key in entry.get("static_peer_pairs", ()):
            peer = FRONTEND_REACT_LIBS[key]
            deps.setdefault(peer["package"], _npm_spec(peer["package"], peer["version"]))
    if react_entries:
        for name, version in FRONTEND_REACT_CORE_DEPS.items():
            deps[name] = _npm_spec(name, version)
    if routing_active:
        for name, version in FRONTEND_ROUTER_DEPS.items():
            deps[name] = _npm_spec(name, version)
    if shell_react_needed:
        deps[FRONTEND_SHELL_REACT_PACKAGE] = _npm_spec(
            FRONTEND_SHELL_REACT_PACKAGE, FRONTEND_SHELL_REACT_VERSION)
        # @stapel/core is a peer of shell-react too — ensure it's present
        # even for a nav-bearing selection with no OTHER react pair wired
        # (can't happen with today's registry, since every nav-bearing pair
        # also has a `default_component`/needs @stapel/core itself, but
        # this keeps the invariant explicit rather than incidental).
        for name, version in FRONTEND_REACT_CORE_DEPS.items():
            deps.setdefault(name, _npm_spec(name, version))
    needs_antd = any(entry.get("default_component") for entry in react_entries) or shell_react_needed
    if needs_antd:
        for name, version in FRONTEND_REACT_ANTD_DEPS.items():
            deps[name] = _npm_spec(name, version)
    return json.dumps(pkg, indent=2) + "\n"


def _auto_anonymous_actions(
    feature_libs: list[str] | None, auth_comp, module_config: dict | None,
) -> tuple[str, ...]:
    """The elevation actions the generated SPA lets mint a guest session.

    A backend module that keys rows on the guest account (a stapel-auth
    guest is authenticated) declares its guest-admitting writes in
    ``STAPEL_LIBS[key]["elevation_actions"]``; the SPA's auth runtime then
    mints a guest at the moment of that act (``POST /anonymous/``, never on
    render). Empty unless guest sessions exist in this deployment: an auth
    model of ``public`` or ``anonymous`` with ``AUTH_ANONYMOUS`` left on.
    """
    if auth_comp is None or auth_comp.model not in ("public", "anonymous"):
        return ()
    if ((module_config or {}).get("auth") or {}).get("AUTH_ANONYMOUS", True) is False:
        return ()
    actions: list[str] = []
    for key in feature_libs or ():
        for action in (STAPEL_LIBS.get(key) or {}).get("elevation_actions", ()):
            if action not in actions:
                actions.append(action)
    return tuple(actions)


def _routed_screen_ids(composition) -> set[str]:
    """Nav entry ids the generated web frontend of ``composition`` routes."""
    from .composition.react.registry import react_entries
    from .composition.react.shell import plan_react_shell

    found: set[str] = set()

    def walk(node) -> None:
        if isinstance(node, dict):
            entry = node.get("entry")
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                found.add(entry["id"])
            for value in node.values():
                walk(value)
        elif isinstance(node, (list, tuple)):
            for value in node:
                walk(value)

    walk(plan_react_shell(composition, react_entries(composition.modules)).route_plan)
    return found


def _write_frontend_scaffold(
    project_dir: Path, ctx: dict, backend_upstream_default: str,
    backend_prefixes: list[str] | None = None,
    feature_libs: list[str] | None = None,
    want_auth: bool | None = None,
    want_landing: bool = False,
    theme: str | None = None,
    shell: str | None = None,
    slots: dict[str, str] | None = None,
    auth_model: str | None = None,
    auto_anonymous_actions: tuple[str, ...] = (),
    *,
    composition=None,
):
    """``frontend/`` — the React emitter's plan, written.

    The emitter (``stapel_tools.composition.react.emitter``) plans every file
    from one :class:`~stapel_tools.composition.model.Composition`; this
    wrapper writes the plan and prints its notes. Pass ``composition`` when
    the caller has one; the loose keywords build it the old way."""
    from .composition.emitter import build_composition, emitter_for, write_plan

    comp = composition
    if comp is None:
        from ._auth_model import AuthComposition

        comp = build_composition(
            ctx=ctx, project_type="monolith", feature_libs=feature_libs,
            want_auth=want_auth, want_landing=want_landing,
            auth_comp=AuthComposition(model=auth_model) if auth_model else None,
            theme=theme, shell=shell, slots=slots,
            backend_prefixes=backend_prefixes,
            backend_upstream_default=backend_upstream_default,
            auto_anonymous_actions=auto_anonymous_actions,
        )
    plan = emitter_for("react").plan(comp, comp.platform("react"))
    write_plan(project_dir, plan)
    for note in plan.notes:
        print(f"  note: {note}")


def _billing_dev_hatch_needed(
    billing_selected: bool, module_config: dict | None
) -> bool:
    """Does this generated project need stapel-billing's dev-only E104 hatch
    (``ALLOW_UNCONFIGURED_PAYMENT_PROVIDER``)?

    Yes exactly when billing is selected AND the project boots on the
    provider the LIBRARY ships by default — the Stripe one, whose only
    credential is ``STRIPE_SECRET_KEY``, a secret that reaches a deployment
    through the environment and can never be known at generation time. So
    `manage.py check` on a fresh checkout meets E104 unless the hatch is open.

    This used to ask ``module_config["billing"]["STRIPE_SECRET_KEY"]``, and
    that question could not be answered ``yes`` by anybody:
    ``validate_module_config`` REFUSES the key (stapel-billing's
    capabilities.json declares one billing axis, ``PAYMENT_PROVIDER``, and a
    secret is deliberately not among the keys a generator renders into a
    committed settings block). The branch was unreachable, so the hatch went
    into every billing project including the ones that had named their own
    payment backend — a dev placebo silently suppressing the one check that
    would have told them their provider was not configured.

    The real axis answers it. A project that names its own ``PAYMENT_PROVIDER``
    gets NO hatch: its provider is host code with host credentials, this
    generator knows nothing about whether it is configured, and E104 is
    exactly the right way for it to find out. Restating the library's own
    default is not naming your own — hence the comparison against
    capabilities.json rather than against "is the key present".
    """
    if not billing_selected:
        return False
    from ._module_config import axis_default

    supplied = (module_config or {}).get("billing", {}).get("PAYMENT_PROVIDER")
    if not supplied:
        return True
    default = axis_default("billing", "PAYMENT_PROVIDER")
    # An unswept/unreadable capabilities.json means the default is unknown;
    # a project that went to the trouble of naming a provider is then taken
    # at its word, because opening the hatch on a guess is the failure mode
    # this function exists to end.
    return supplied == default


def _create_monolith(project_dir: Path, ctx: dict, stapel_apps: list[str], broker: str, task_broker: str = "none", module_config: dict | None = None, env_preset: str = "standalone", feature_libs: list[str] | None = None, want_auth: bool | None = None, want_landing: bool = False, auth_comp=None, theme: str | None = None, shell: str | None = None, slots: dict[str, str] | None = None, navigation: dict | None = None, strict: bool = False, pitch: str = ""):
    from . import ui_wiring
    from ._signin_delivery import env_example_block, sends_codes
    from ._compose_templates import (
        MONOLITH_COMPOSE_BASE,
        MONOLITH_COMPOSE_LOCAL,
        MONOLITH_COMPOSE_PROD,
        MONOLITH_ENV_TEMPLATE,
        MONOLITH_GITIGNORE,
        MONOLITH_MAKEFILE,
        NGINX_LOCAL_CONF_TEMPLATE,
        PROD_BILLING_COMMENT_BLOCK,
        SMOKE_MEDIA_SH,
        Frontend,
        nginx_local_backend_locations,
        render_compose_base,
        render_env,
        render_frontend_delivery,
        render_tokens,
    )
    from .new_service import scaffold_service

    slug = ctx["slug"]
    dir_name = ctx["service_dir_name"]  # "svc-<slug>" — the backend's own dir
    backend_upstream_default = f"{dir_name}:8000"
    # stapel-billing selected on the library's DEFAULT payment provider (see
    # _billing_dev_hatch_needed, and the docstrings of
    # _local_env_templates.DEV_BILLING_UNCONFIGURED_BLOCK /
    # _compose_templates.PROD_BILLING_COMMENT_BLOCK): the dev env opens
    # stapel_billing's E104 hatch, the prod template never does — that split
    # is the guard.
    billing_selected = "billing" in (feature_libs or [])
    billing_unconfigured = _billing_dev_hatch_needed(billing_selected, module_config)
    # Reserved backend prefixes — generated from the actual lib selection
    # (owner directive), rendered into local-nginx, prod-nginx AND the Vite
    # proxy from the same list so they can never drift apart. Also written
    # verbatim as reserved-paths.json (below) — the project's own copy of
    # this same manifest, for a frontend eslint rule and for the
    # stapel-reserved-paths --check drift gate.
    backend_prefixes = _reserved_backend_prefixes(slug, feature_libs or [])
    _write_reserved_paths_json(project_dir, slug, feature_libs or [])
    action_transport, function_transport = _transports_for(broker)
    # A task broker in a broker-less monolith flips only the Task dispatch:
    # Actions stay in-process, task.* events travel through the broker.
    task_dispatch = "bus" if broker == "none" and task_broker != "none" else "action"
    if task_broker == broker:
        task_broker = "none"  # same broker — nothing extra to wire

    from ._frontend_templates import SCAFFOLD_PNPM_VERSION

    compose_ctx = {
        "SLUG": slug,
        "BACKEND_UPSTREAM_DEFAULT": backend_upstream_default,
        "PNPM_VERSION": SCAFFOLD_PNPM_VERSION,
    }

    # docker-compose files. The local stack is SELF-CONTAINED (no include —
    # see MONOLITH_COMPOSE_LOCAL's own docstring), so it needs the broker
    # blocks spliced in too, plus the service DB name for its own postgres.
    # One frontend, in this same repo, built by compose — the §57 shape this
    # project type has always had, now expressed through the shared delivery
    # renderer so the monolith and the microservice topology cannot drift.
    frontends = [Frontend()]
    _write(project_dir / "docker-compose.base.yml", render_compose_base(MONOLITH_COMPOSE_BASE, broker, task_broker, frontends))
    _write(
        project_dir / "docker-compose.yml",
        render_frontend_delivery(render_tokens(MONOLITH_COMPOSE_PROD, compose_ctx), frontends),
    )
    _write(
        project_dir / "docker-compose.local.yml",
        render_tokens(
            render_compose_base(MONOLITH_COMPOSE_LOCAL, broker, task_broker),
            {**compose_ctx, "DB_NAME": f"stapel_{slug.replace('-', '_')}"},
        ),
    )
    env_example_text = render_env(MONOLITH_ENV_TEMPLATE, broker, ctx, task_broker)
    if "notifications" in (feature_libs or []) and sends_codes(auth_comp):
        env_example_text += env_example_block(
            ctx["company_name"], brokered=(broker, task_broker) != ("none", "none"))
    # The prod placeholder names STRIPE_SECRET_KEY, which only the default
    # provider reads: a project running its own PAYMENT_PROVIDER would get a
    # committed prompt for a credential nothing in it consults.
    if billing_unconfigured:
        env_example_text += PROD_BILLING_COMMENT_BLOCK
    _write(project_dir / ".env.example", env_example_text)
    _write_env_local(
        project_dir, ctx, broker, task_broker, backend_upstream_default, env_preset,
        billing_unconfigured=billing_unconfigured,
    )
    _write(project_dir / ".gitignore", MONOLITH_GITIGNORE)
    _write(project_dir / "services.conf", f"{slug}\n")
    # Root controls surface (R3/§44 follow-up — studio controls contract runs
    # `make -C <root> lint/controls/test/boot-smoke` regardless of preset):
    # delegates into dir_name/Makefile (SVC_MAKEFILE, written by
    # scaffold_service below) with the exact same target names/semantics as
    # the minimal preset's own Makefile.
    _write(project_dir / "Makefile", render_tokens(MONOLITH_MAKEFILE, {
        "TITLE": ctx["title"], "DIR_NAME": dir_name,
    }) + ui_wiring.makefile_block(api_base=f"/{slug}/api"))
    _write(project_dir / ui_wiring.SCRIPT_PATH, ui_wiring.script_source())
    smoke_media = project_dir / "scripts" / "smoke-media.sh"
    _write(smoke_media, render_tokens(SMOKE_MEDIA_SH, {"DIR_NAME": dir_name}))
    smoke_media.chmod(0o755)
    _write_shared_infra(project_dir, frontends)
    # Before scaffold_service: the service Dockerfile COPYs the step runner,
    # and _update_prometheus appends this service's scrape job to the file
    # written here.
    _write_boot_contract(project_dir)
    _write_monitoring(project_dir)
    # Local-nginx canon (§57): a SEPARATE directory from service-configs/nginx/
    # (prod) — docker-compose.local.yml's `nginx` service override points its
    # conf.d AND templates mounts here instead. Contains only a *.template
    # (no bare *.conf), so mounting it at conf.d too stays inert until
    # nginx's own envsubst-on-templates step renders it (see the template's
    # docstring in _compose_templates.py).
    # MUST be named default.conf.template: the nginx image's envsubst step
    # renders templates/*.template into conf.d/, and only this exact name
    # OVERWRITES the image's shipped default.conf (see the local compose
    # nginx service's comment).
    _write(
        project_dir / "service-configs" / "nginx-local" / "default.conf.template",
        render_tokens(NGINX_LOCAL_CONF_TEMPLATE, {
            **compose_ctx,
            "BACKEND_LOCATIONS": nginx_local_backend_locations(backend_prefixes),
        }),
    )
    from .composition.emitter import build_composition

    composition = build_composition(
        ctx=ctx, project_type="monolith", feature_libs=feature_libs,
        want_auth=want_auth, want_landing=want_landing, auth_comp=auth_comp,
        theme=theme, shell=shell, slots=slots,
        backend_prefixes=backend_prefixes,
        backend_upstream_default=backend_upstream_default,
        auto_anonymous_actions=_auto_anonymous_actions(feature_libs, auth_comp, module_config),
        navigation=navigation, strict=strict, pitch=pitch,
    )
    _write_frontend_scaffold(project_dir, ctx, backend_upstream_default, composition=composition)
    _write_deploy_scripts(project_dir)
    _write_agents_and_checks(
        project_dir, slug, has_frontend=True,
        has_media=bool({"cdn", "profiles"} & set(feature_libs or [])),
        presenter_manage_dir=ctx["service_dir_name"],
        has_boot_contract=True,
    )
    from ._precommit_templates import README_CHECKS_SECTION_WITH_FRONTEND
    _write(project_dir / "README.md", ROOT_README_MD.format(
        title=ctx["title"],
        slug_dir=ctx["name"],
        dev_cmd="docker compose -f docker-compose.local.yml --env-file .env.local up",
        compose_summary="a Django backend (svc-{}/) and a Vite/React frontend (frontend/)".format(slug),
        dev_note=(
            "`.env.local` is COMMITTED (local dev only — recognizable "
            "dev-marker values, no secrets): clone and the command above "
            "just works, nothing to fill in by hand. Local-nginx routes the "
            "reserved backend namespace "
            f"(`/{slug}/`, `/staticfiles/`, `/media/`, plus each installed "
            "lib's own `/<mod>/api|swagger|schema.json|admin` — never its "
            "bare root, which stays free for a frontend page of the same "
            "name; see `reserved-paths.json`) to Django and everything else "
            "to the Vite dev server (hot reload; logs via "
            "`docker compose -f docker-compose.local.yml logs -f frontend`). "
            "Sign-in by code sends nothing here: the code is `0000`, and the "
            "backend's log says so at start. Staff and superusers are refused "
            f"that code: they sign in at `/{slug}/admin/` with a password "
            "(locally `admin` / `admin`, from `.env.local`)."
        ),
        prod_note=(
            "Deploy ONLY via `deploy/deploy.sh [env-file]` — it hard-refuses "
            "a default/dev env (the committed `.env.local`, placeholder "
            "secrets, `DEBUG=true`, mock providers; see "
            "`deploy/check-env.sh`), and AFTER `up` it refuses to accept a "
            "deployment that is not in the state it claims: nothing "
            "restarting beyond the baseline it took before `up`, nothing "
            "unhealthy, nothing dead, and no service running behind its own "
            "migrations (`deploy/verify-stand-state.sh`, then "
            "`deploy/smoke-services.sh`). Each service boots through "
            "`scripts/bootstrap_lib.sh`, whose steps are classified "
            "`require`/`optional` and whose closer asserts the schema is at "
            "head — `scripts/verify_boot_contract.sh` (a pre-commit hook) "
            "keeps the next service from being written without it. "
            "Generate a real env per stand "
            "(`.env.example` is the shape). nginx serves the built frontend "
            "(populated by the one-shot `frontend-build` service) as static "
            f"files with an SPA fallback, and proxies `/{slug}/` "
            "(api/admin/health), `/staticfiles/` and `/media/` to Django — "
            "see `service-configs/nginx/nginx.conf`."
        ),
        checks_section="\n" + README_CHECKS_SECTION_WITH_FRONTEND,
    ))

    # Scaffold the main service with the selected feature modules wired in
    scaffold_service(
        slug=slug,
        title=ctx["title"],
        prefix="svc-",
        project_root=project_dir,
        celery=False,
        dry_run=False,
        stapel_apps=stapel_apps,
        action_transport=action_transport,
        function_transport=function_transport,
        task_dispatch=task_dispatch,
        module_config=module_config,
        auth_composition=auth_comp,
    )
    _apply_locale_settings(
        project_dir / ctx["service_dir_name"] / "config" / "settings" / "base.py",
        ctx.get("locale", "en"))

    # cdn auto-wiring (cdn-scaffold-autowire.md): the [images] extra (pyvips)
    # is a REAL pip dependency regardless of whether stapel_cdn itself lands
    # via git submodule (vendored source only — its own transitive deps are
    # never pip-resolved) or pip (_setup_pip_deps, further below) — so it is
    # appended directly here, unconditionally, the one place guaranteed to
    # run for every monolith that selects cdn.
    if "cdn" in (feature_libs or []):
        _append_cdn_pip_requirement(project_dir / dir_name / "requirements.txt")

    # Prod nginx: scaffold_service just appended the /{slug} location; append
    # the GENERATED remainder (admin + each selected lib's canonical prefix)
    # from the same backend_prefixes list local-nginx and Vite were rendered
    # from — one source, three surfaces, zero drift.
    _append_prod_nginx_locations(
        project_dir, dir_name,
        [p for p in backend_prefixes if p != slug],
    )

    # PRESENTERS.MD (§55) — through core's exported write_presenters_md()
    # hook, against the service's base settings tier (dev.py would pull
    # debug_toolbar, which the generating environment need not have).
    _generate_presenters_md(
        project_dir, project_dir / ctx["service_dir_name"],
        settings_module="config.settings.base",
    )


def _mobile_request(
    project_type: str, slug: str, *, mobile_offline: bool, mobile_id: str | None,
    mobile_name: str | None, mobile_shell: str | None, mobile_maven_repo: str | None,
    mobile_avatar_upload: bool = False, mobile_providers: dict | None = None,
):
    """The KMP PlatformRequest of this invocation: CLI values, plus the backend
    facts the mobile app needs (dev port, the project's own module and its mount).
    ``mobile_providers``: the raw analytics / push flag values (``MOBILE_PROVIDER_FLAGS``);
    the Firebase config files are read here, so the emitter's plan reads nothing."""
    from .composition.kmp.providers import read_firebase_config
    from .composition.model import PlatformRequest

    providers = dict(mobile_providers or {})
    if providers.get("firebase_config"):
        providers["firebase_config"] = read_firebase_config(providers["firebase_config"])

    module = slug.replace("-", "_")
    if project_type == "minimal":
        # the project's own urls under /api/, next to the schema views (MINIMAL_URLS)
        custom = ((module, "/api/", "..", ("/api/schema/", "/api/docs/")),)
        dev_port = 8000
    else:
        custom = ((module, f"/{slug}/", f"../svc-{slug}", ()),)
        dev_port = 8080
    repo = "central"
    if mobile_maven_repo:
        repo = "local" if mobile_maven_repo == "local" else str(Path(mobile_maven_repo).resolve())
    return PlatformRequest(
        "kmp", shell=mobile_shell,
        options=(
            ("offline", bool(mobile_offline)), ("app_id", mobile_id), ("app_name", mobile_name),
            ("repo", repo), ("dev_port", dev_port), ("custom", custom),
            ("serve_well_known", project_type == "monolith"),
            ("avatar_upload", bool(mobile_avatar_upload)),
            *((k, v) for k, v in providers.items() if v is not None),
        ),
    )


#: ``create_project(mobile_providers=…)`` key -> its CLI flag (ARCH-PUSH-ANALYTICS §7).
MOBILE_PROVIDER_FLAGS = {
    "analytics": "--mobile-analytics", "consent": "--mobile-consent", "push": "--mobile-push",
    "push_ask": "--mobile-push-ask", "firebase_config": "--mobile-firebase-config",
}


def _mobile_composition(ctx, project_type, feature_libs, want_auth, auth_comp, theme,
                        mobile_request, *, validate: bool = False, navigation=None):
    from ._auth_model import resolve as resolve_auth_model
    from .composition.emitter import build_composition, emitter_for
    from .composition.navigation import plan_kmp_navigation

    if auth_comp is None and "auth" in feature_libs:
        auth_comp = resolve_auth_model(None, auth_selected=True)
    comp = build_composition(
        ctx=ctx, project_type=project_type, feature_libs=list(feature_libs),
        want_auth=want_auth, auth_comp=auth_comp, theme=theme, mobile=mobile_request,
        navigation=navigation,
    )
    if validate:
        emitter_for("kmp").validate(comp, mobile_request)
        plan_kmp_navigation(comp)
    return comp


#: The root Makefile's door to the mobile gates.
MOBILE_MAKE_TARGET = """
# The mobile app's proof gates (mobile/scripts/mobile-check.sh): PASS / FAIL / NOT RUN.
.PHONY: mobile-check
mobile-check:
\t$(MAKE) -C mobile check
"""

_NGINX_SERVICE_MARKER = "    # stapel-new-service appends one location block per backend service"


def _write_mobile(project_dir: Path, ctx: dict, project_type: str, feature_libs, want_auth,
                  auth_comp, theme, mobile_request, navigation=None) -> dict:
    """``mobile/`` — the KMP emitter's plan, written; nginx and make wired to it.
    The navigation block is echoed with its KMP plan into
    ``mobile/stapel.composition.json``; the emitter draws what the plan's
    chrome names (``AdaptiveTabs`` / ``Stack``). Returns the resolved plan."""
    from .composition.emitter import emitter_for, write_plan
    from .composition.navigation import plan_kmp_navigation

    comp = _mobile_composition(ctx, project_type, feature_libs, want_auth, auth_comp, theme,
                               mobile_request, navigation=navigation)
    kmp_nav = plan_kmp_navigation(comp)
    # The emitter draws the chrome the plan names (AdaptiveTabs / Stack).
    mobile_request = dataclasses.replace(mobile_request, shell=kmp_nav.template)
    comp = dataclasses.replace(comp, platforms=tuple(
        mobile_request if p.platform == "kmp" else p for p in comp.platforms))
    plan = emitter_for("kmp").plan(comp, mobile_request)
    echo_path = "mobile/stapel.composition.json"
    if echo_path in plan.files:
        echo = json.loads(plan.files[echo_path])
        echo["navigation"] = {"block": comp.navigation, "resolved": kmp_nav.resolved}
        plan.files[echo_path] = json.dumps(echo, indent=2) + "\n"
    write_plan(project_dir, plan)
    if plan.nginx_locations:
        conf = project_dir / "service-configs" / "nginx" / "nginx.conf"
        text = conf.read_text(encoding="utf-8")
        if _NGINX_SERVICE_MARKER not in text:
            raise RuntimeError("nginx.conf has no service marker to place the mobile locations at")
        block = ("    # Deep-link association files for the mobile app (mobile/README.md).\n"
                 + "".join(plan.nginx_locations) + "\n")
        conf.write_text(text.replace(_NGINX_SERVICE_MARKER, block + _NGINX_SERVICE_MARKER, 1),
                        encoding="utf-8")
    makefile = project_dir / "Makefile"
    if makefile.exists():
        makefile.write_text(makefile.read_text(encoding="utf-8") + MOBILE_MAKE_TARGET,
                            encoding="utf-8")
    print("  mobile/ (stapel-kmp: Android, iOS, desktop) — see mobile/README.md")
    for note in plan.notes:
        print(f"  note: {note}")
    return kmp_nav.resolved


def _create_minimal(project_dir: Path, ctx: dict, feature_modules: list[str] | None = None, module_config: dict | None = None, auth_comp=None):
    from ._minimal_templates import (
        MINIMAL_BILLING_UNCONFIGURED_BLOCK,
        MINIMAL_BOOT_SMOKE_SETTINGS,
        MINIMAL_CONFTEST,
        MINIMAL_ENV_EXAMPLE,
        MINIMAL_GITIGNORE,
        MINIMAL_MAKEFILE,
        MINIMAL_MANAGE,
        MINIMAL_PYPROJECT,
        MINIMAL_README,
        MINIMAL_REQUIREMENTS,
        MINIMAL_REQUIREMENTS_DEV,
        MINIMAL_SETTINGS,
        MINIMAL_TEST_SMOKE,
        MINIMAL_URLS,
    )
    from ._module_config import render_settings_block
    from ._signin_delivery import (
        env_example_block,
        MINIMAL_SETTINGS_BLOCK,
        SIGNIN_DELIVERY_PY,
        sends_codes,
    )
    slug = ctx["slug"]
    module = slug.replace("-", "_")
    module_cap = "".join(p.capitalize() for p in module.split("_"))

    # Wire selected Stapel feature modules into INSTALLED_APPS + urls so the
    # dependency written into requirements.txt is actually mounted (a module
    # in requirements but absent from INSTALLED_APPS is dead weight). Each
    # module is mounted under its own /<key>/api/ prefix, mirroring how
    # stapel-example-monolith wires per-module url includes.
    feature_modules = feature_modules or []
    stapel_apps_block = "".join(
        f'\n    "{STAPEL_LIBS[key]["dir"]}",' for key in feature_modules
        if STAPEL_LIBS[key].get("django_app", True)
    )
    # Mount prefix: stapel_tools._url_mounts.url_mount_for is the single
    # source of truth (the same one new_service.scaffold_service's
    # _url_include uses for monolith/microservice generation) — a lib's own
    # registry entry wins (the newer modules already bake their canonical
    # "/<mod>/" mount — some with an internal "api/" segment, some without —
    # see each urls.py docstring); libs with no "url_prefix" declared keep
    # the legacy "<key>/api/" mount (the first 8 onboarded libs, whose own
    # urls.py has no "api/" segment of its own). Headless libs ("http":
    # False, e.g. attributes/vault) get no url row at all — they mount
    # nowhere, not even bare.
    from ._url_mounts import url_mount_for

    url_includes = "".join(
        f'\n    path("{url_mount_for(STAPEL_LIBS[key]["dir"])}", '
        f'include("{STAPEL_LIBS[key]["dir"]}.urls")),'
        for key in feature_modules
        if STAPEL_LIBS[key].get("http", True)
    )

    # One settings.py with a DJANGO_ENV branch: the posture is live under
    # DJANGO_ENV=prod and prototype otherwise (stapel-auth then mocks OTP and
    # sends nothing), unless --posture prototype declares it everywhere.
    from ._auth_model import render_base_posture
    from ._auth_model import resolve as resolve_auth_model
    from ._module_config import inject_unbilled_workspaces
    from ._wiring import asgi_py, render_wiring, scopes_py, seed_commands

    module_config = inject_unbilled_workspaces(module_config, feature_modules)
    if auth_comp is None and "auth" in feature_modules:
        auth_comp = resolve_auth_model(None, auth_selected=True)
    if "auth" not in feature_modules:
        auth_comp = None
    from ._module_config import inject_instance_workspace, inject_recordings_ownership
    from ._wiring import instance_workspace_selected

    module_config = inject_instance_workspace(module_config, feature_modules, auth_comp)
    module_config = inject_recordings_ownership(module_config, feature_modules)
    seed_cmds = seed_commands(feature_modules) + (
        ['python manage.py workspaces_provision_space --owner "$DJANGO_SUPERUSER_USERNAME"']
        if instance_workspace_selected(feature_modules, auth_comp) else []
    )
    posture_block = render_base_posture(
        auth_comp,
        stage_expr=(
            None if auth_comp is None or auth_comp.stage == "prototype"
            else '"live" if _IS_PROD else "prototype"'
        ),
    )
    # Identity trust decided from the ROLE, exactly as new_service.make_context
    # does for the service presets (#349): a project that installs stapel_auth
    # IS the token issuer and must refuse an unknown subject; one that does not
    # consumes a neighbour's tokens and must shadow it. Never omitted, so no
    # future stapel-core default can answer this for the project silently.
    is_token_issuer = "auth" in feature_modules
    render_ctx = {
        **ctx,
        "MODULE": module,
        "MODULE_CAP": module_cap,
        "STAPEL_APPS": stapel_apps_block,
        "STAPEL_URL_INCLUDES": url_includes,
        "STAPEL_MODULE_CONFIG": render_settings_block(module_config) + posture_block,
        "STAPEL_WIRING": render_wiring(feature_modules, flavor="minimal") + (
            MINIMAL_SETTINGS_BLOCK
            if "notifications" in feature_modules and sends_codes(auth_comp) else ""
        ),
        "JWT_CREATE_USERS_FROM_TOKEN": "False" if is_token_issuer else "True",
        "IDENTITY_ROLE": "token ISSUER" if is_token_issuer else "token CONSUMER",
        # Reference-data seeds (the language catalogue, currencies) a monolith's
        # bootstrap.sh runs; here they follow `migrate` in the README and `make run`.
        "SEED_README": "".join(f"{cmd}\n" for cmd in seed_cmds),
        "SEED_MAKE": "".join(f"{cmd.replace('python ', '$(PYTHON) ', 1).replace('$D', '$$D')} && "
                             for cmd in seed_cmds),
    }

    def r(s):
        for k, v in render_ctx.items():
            s = s.replace(f"{{{{{k}}}}}", str(v))
        return s

    _write(project_dir / "manage.py", r(MINIMAL_MANAGE))
    _write(project_dir / "requirements.txt", r(MINIMAL_REQUIREMENTS))
    _write(project_dir / "requirements-dev.txt", MINIMAL_REQUIREMENTS_DEV)
    _write(project_dir / ".gitignore", MINIMAL_GITIGNORE)
    from ._precommit_templates import README_CHECKS_SECTION_BACKEND_ONLY
    _write(project_dir / "README.md", r(MINIMAL_README) + "\n" + README_CHECKS_SECTION_BACKEND_ONLY)
    _write_agents_and_checks(
        project_dir, slug, has_frontend=False, presenter_manage_dir=".",
    )
    # .env.example keeps a placeholder SECRET_KEY (committed); the shared
    # _write_env_from_ctx() call in create_project() turns it into a real
    # .env with a freshly generated secret (SEC-6), same as monolith/
    # microservices.
    # stapel-billing selected on the library's DEFAULT payment provider: open
    # the dev-only E104 hatch so `manage.py check`/migrate can even boot (see
    # _billing_dev_hatch_needed and MINIMAL_BILLING_UNCONFIGURED_BLOCK's own
    # docstring — this preset has one env file, so removing the flag before
    # DJANGO_ENV=prod is on the operator, same as SECRET_KEY/DEBUG already
    # are here).
    billing_unconfigured = _billing_dev_hatch_needed(
        "billing" in feature_modules, module_config
    )
    env_example_text = r(MINIMAL_ENV_EXAMPLE)
    if billing_unconfigured:
        env_example_text += MINIMAL_BILLING_UNCONFIGURED_BLOCK
    signin = "notifications" in feature_modules and sends_codes(auth_comp)
    if signin:
        env_example_text += env_example_block(ctx["company_name"])
        _write(project_dir / "config" / "signin_delivery.py", SIGNIN_DELIVERY_PY)
    _write(project_dir / ".env.example", env_example_text)
    from ._templates import CELERY_APP_PY, CONFIG_INIT_PY
    _write(project_dir / "config" / "__init__.py", CONFIG_INIT_PY)
    # DJANGO_SETTINGS_MODULE default differs from the service tier layout.
    _write(
        project_dir / "config" / "celery.py",
        CELERY_APP_PY.replace("{{MODULE}}", module).replace(
            "config.settings.base", "config.settings"
        ),
    )
    _write(project_dir / "config" / "settings.py", r(MINIMAL_SETTINGS))
    _apply_locale_settings(project_dir / "config" / "settings.py", ctx.get("locale", "en"))
    # boot-smoke gate (R3/§44, `make boot-smoke` — part of `make controls`):
    # dummy-DB overlay over this project's own settings; see its docstring.
    _write(project_dir / "config" / "settings_boot_smoke.py", MINIMAL_BOOT_SMOKE_SETTINGS)
    _write(project_dir / "config" / "urls.py", r(MINIMAL_URLS))
    asgi = asgi_py(feature_modules, settings_module="config.settings")
    if asgi is not None:
        _write(project_dir / "config" / "asgi.py", asgi)
    scopes = scopes_py(feature_modules)
    if scopes is not None:
        _write(project_dir / "config" / "scopes.py", scopes)
    _write(project_dir / "config" / "wsgi.py",
           "import os\n\n"
           "from django.core.wsgi import get_wsgi_application\n\n"
           "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')\n"
           "application = get_wsgi_application()\n")
    # apps/ is a REGULAR package (apps/__init__.py present) so INSTALLED_APPS
    # can carry the full dotted path "apps.<module>" (Django ticket #24801);
    # a namespace package there would break AppConfig discovery.
    _write(project_dir / "apps" / "__init__.py", "")
    _write(project_dir / "apps" / module / "__init__.py", "")
    _write(project_dir / "apps" / module / "models.py",
           "# Add your models here.\n# from django.db import models\n")
    _write(project_dir / "apps" / module / "views.py", "")
    _write(project_dir / "apps" / module / "urls.py", "urlpatterns = []\n")

    # Controls (G7's outbox/mailtrap integration test HARNESS is a
    # monolith/example-project concern — not shipped in minimal; see
    # _minimal_templates.MINIMAL_CONFTEST's docstring). A small non-harness
    # smoke test (AUTH_USER_MODEL + admin mount) ships instead so `make test`
    # has something real to collect out of the box.
    # The UI wiring check reads frontend/ (a public surface written there by
    # stapel-frontend-repo-init); without one it exits 2 and says so. The
    # project app is mounted at /api/ (MINIMAL_URLS).
    from . import ui_wiring
    _write(project_dir / "Makefile", r(MINIMAL_MAKEFILE) + ui_wiring.makefile_block(api_base="/api"))
    _write(project_dir / ui_wiring.SCRIPT_PATH, ui_wiring.script_source())
    _write(project_dir / "pyproject.toml", MINIMAL_PYPROJECT)
    _write(project_dir / "tests" / "__init__.py", "")
    _write(project_dir / "tests" / "conftest.py", r(MINIMAL_CONFTEST))
    _write(project_dir / "tests" / "test_project_smoke.py", MINIMAL_TEST_SMOKE)

    # PRESENTERS.MD (§55) — core's exported write_presenters_md() hook.
    _generate_presenters_md(project_dir, project_dir, settings_module="config.settings")


def _create_microservices(project_dir: Path, ctx: dict, broker: str, task_broker: str = "none"):
    from ._compose_templates import (
        MICRO_COMPOSE_BASE,
        MICRO_COMPOSE_PROD,
        MICRO_ENV_TEMPLATE,
        MONOLITH_GITIGNORE,
        Frontend,
        render_compose_base,
        render_env,
        render_frontend_delivery,
    )
    if task_broker == broker:
        task_broker = "none"  # same broker — nothing extra to wire
    # A microservice project's frontend lives in its OWN repository (that is
    # what makes it a microservice project), so compose cannot build it —
    # it pulls the dist-carrier image the frontend repo publishes, pinned by
    # ${FRONTEND_IMAGE}:${FRONTEND_TAG} in the env template. Declaring the
    # delivery here, at scaffold time, is the whole point: the shape this
    # replaces was a micro base whose nginx mounted no frontend at all, which
    # on a client stand meant serving a directory nothing ever wrote to.
    frontends = [Frontend(delivery="image")]
    _write(project_dir / "docker-compose.base.yml", render_compose_base(MICRO_COMPOSE_BASE, broker, task_broker, frontends))
    _write(project_dir / "docker-compose.yml", render_frontend_delivery(MICRO_COMPOSE_PROD, frontends))
    _write(project_dir / ".env.example", render_env(MICRO_ENV_TEMPLATE, broker, ctx, task_broker))
    _write(project_dir / ".gitignore", MONOLITH_GITIGNORE)
    _write(project_dir / "services.conf", "")
    _write_shared_infra(project_dir, frontends)
    _write_boot_contract(project_dir)
    _write_monitoring(project_dir)
    _write_deploy_scripts(project_dir)
    _write_agents_and_checks(project_dir, ctx["slug"], has_frontend=False,
                             has_boot_contract=True)
    from ._precommit_templates import README_CHECKS_SECTION_BACKEND_ONLY
    _write(project_dir / "README.md", ROOT_README_MD.format(
        title=ctx["title"],
        slug_dir=ctx["name"],
        dev_cmd="STAPEL_ENV_FILE=.env docker compose --env-file .env up",
        compose_summary="multiple Django backend services behind nginx",
        dev_note=(
            "Add services with `stapel-new-service <name> --prefix svc-`, "
            "then wire them into the compose files. Per-service frontend "
            "scaffolding and a committed `.env.local` are not built yet "
            "(§57 follow-up — monolith is the supported target today)."
        ),
        prod_note=(
            "Deploy ONLY via `deploy/deploy.sh [env-file]` — it hard-refuses "
            "a default/dev env (placeholder secrets, `DEBUG=true`, mock "
            "providers; see `deploy/check-env.sh`), and after `up` it refuses "
            "a deployment that is not in the state it claims "
            "(`deploy/verify-stand-state.sh`, `deploy/smoke-services.sh`). "
            "Each service boots through `scripts/bootstrap_lib.sh` "
            "(`require`/`optional` steps, schema-at-head closer); "
            "`scripts/verify_boot_contract.sh` checks every service has it. "
            "nginx proxies each "
            "service's own `/<slug>/` prefix — see "
            "`service-configs/nginx/nginx.conf`."
        ),
        checks_section="\n" + README_CHECKS_SECTION_BACKEND_ONLY,
    ))
    print("  Created microservices base. Use 'stapel-new-service' to add services.")


# ---------------------------------------------------------------------------
# Submodule setup
# ---------------------------------------------------------------------------


def _setup_submodules(project_dir: Path, modules: list[str], is_git: bool, service_dir: str = ""):
    """Add module repos as submodules.

    stapel_core always lands at the project root (shared by all services,
    copied into images by each Dockerfile). Feature modules land INSIDE the
    service directory that uses them — the service dir is then self-contained
    and `COPY <service-dir> .` brings the apps into the image.
    """
    if not is_git:
        return
    print("\nAdding submodules...")
    for key in modules:
        info = STAPEL_LIBS[key]
        if key == "core" or not service_dir:
            target = info["dir"]
        else:
            target = f"{service_dir}/{info['dir']}"
        _add_submodule(project_dir, info["repo"], target)


def _pypi_name(info: dict) -> str:
    """The PyPI project name for a STAPEL_LIBS entry — derived from its repo
    URL (``.../usestapel/stapel-core.git`` -> ``stapel-core``), which is also
    the dash-form pyproject.toml ``name`` for every module (checked against
    each module's own pyproject.toml, not just the import ``dir``)."""
    return info["repo"].rstrip("/").rsplit("/", 1)[-1].removesuffix(".git")


def _pin_ceiling(pin: str) -> str | None:
    """``"0.5.4"`` -> ``"0.6"`` (next-minor exclusive ceiling), mirroring the
    ``>=X.Y,<X.(Y+1)`` style each module's own pyproject.toml uses for its
    stapel-* dependencies (e.g. stapel-auth pins ``stapel-core>=0.8,<0.9``)."""
    parts = pin.split(".")
    if len(parts) < 2 or not all(p.isdigit() for p in parts[:2]):
        return None
    major, minor = int(parts[0]), int(parts[1])
    return f"{major}.{minor + 1}"


# §20 visibility gap (owner, 2026-07-11): auth is NOT split into separate
# PyPI packages — its modularity is (a) STAPEL_AUTH config axes (rendered
# into settings by _module_config.render_settings_block, untouched here) and
# (b) pip EXTRAS for the axes whose feature needs an external dependency
# (stapel-auth/pyproject.toml [project.optional-dependencies]: phone->twilio,
# oauth->social-auth-app-django, saml->lxml/signxml). Selecting an axis in
# module_config without also landing its extra in requirements.txt is
# exactly the bug this table closes: `AUTH_OAUTH_LOGIN: True` with a bare
# `stapel-auth>=...` pin installs fine but crashes at runtime (ModuleNotFound
# for the extra's dependency) the moment that feature's code path is hit.
#
# This is an EXPLICIT table, not derived from capabilities.json — the
# capabilities.json axis entries (stapel-auth/docs/capabilities.json) carry
# no axis->extra field today. Follow-up (generic mechanism, not just auth):
# teach each module's docs/capabilities.json to annotate the axes that need
# an extra (e.g. an `"extra": "oauth"` key on the axis object) and derive
# this table from that artifact for every onboarded module, the same way
# known_config_keys() already derives the axis/extension surface.
PIP_EXTRA_AXES: dict[str, dict[str, str]] = {
    "auth": {
        "AUTH_OAUTH_LOGIN": "oauth",
        "AUTH_OAUTH_REGISTRATION": "oauth",
        "AUTH_PHONE_LOGIN": "phone",
        "AUTH_PHONE_REGISTRATION": "phone",
        "AUTH_SSO_LOGIN": "saml",
    },
}


def _extras_for_lib(key: str, module_config: dict[str, dict] | None) -> list[str]:
    """Pip extras ``key``'s requirements.txt line needs, given the axes this
    project's ``module_config`` actually turned on for it.

    Deliberately reads ONLY the axes present in ``module_config`` (the same
    values ``render_settings_block`` renders into ``STAPEL_<MOD>`` — an axis
    left at its library default is not represented in the generated settings
    either, so an extra it would need is not claimed here). Sorted,
    de-duplicated; empty for a lib with no entry in ``PIP_EXTRA_AXES`` or
    when none of its dependency-bearing axes were turned on."""
    # A registry entry's own "extras" are unconditional (stapel-realtime's
    # [channels,redis]: a host that selected it serves sockets).
    always = set(STAPEL_LIBS.get(key, {}).get("extras", []))
    axis_map = PIP_EXTRA_AXES.get(key)
    if not axis_map or not module_config:
        return sorted(always)
    config = module_config.get(key) or {}
    extras = always | {extra for axis, extra in axis_map.items() if config.get(axis)}
    return sorted(extras)


def _append_cdn_pip_requirement(reqs_path: Path):
    """Append ``stapel-cdn[images]`` (pyvips) to an already-written service
    ``requirements.txt`` — cdn auto-wiring (cdn-scaffold-autowire.md),
    generalizing a client's hand fix. Same pin/ceiling convention as
    ``_setup_pip_deps``'s own entries (current STAPEL_LIBS["cdn"] registry
    pin, next-minor exclusive ceiling); called unconditionally whenever
    "cdn" is selected for a monolith, independent of the submodule-vs-pip
    choice for stapel_cdn itself — the [images] extra's native dependency
    (pyvips, needing the Dockerfile's vips-builder stage) is never satisfied
    by vendoring stapel_cdn's source alone."""
    if not reqs_path.exists():
        return
    info = STAPEL_LIBS["cdn"]
    pin = info.get("pin")
    ceiling = _pin_ceiling(pin) if pin else None
    entry = f"stapel-cdn[images]>={pin},<{ceiling}" if pin and ceiling else "stapel-cdn[images]"
    text = reqs_path.read_text()
    if entry in text:
        return
    comment = (
        "\n# stapel-cdn's image pipeline (auto-wired: cdn selected via "
        "--modules) — the [images]\n# extra pulls pyvips, and libvips is a "
        "SYSTEM library, not a wheel: this service's\n# Dockerfile builds "
        "the pyvips wheel in its vips-builder stage and installs\n# "
        "libvips42t64 plus the libheif codec plugins in the runtime stage. "
        "Which\n# formats decode is a property of THAT image, not of this "
        "line — see the\n# Dockerfile's apt line for the package behind "
        "each ALLOWED_IMAGE_EXTENSIONS\n# entry, and stapel_cdn.checks.E004 "
        "for what happens at boot when one is gone.\n"
    )
    with reqs_path.open("a", encoding="utf-8") as f:
        f.write(comment + entry + "\n")


#: The ASGI server a socket-serving project runs: prod RUN_CMD, and in dev the
#: `daphne` app turns `runserver` into it (_wiring.REALTIME_DEV).
_DAPHNE_REQUIREMENT = "daphne>=4,<5"
_DAPHNE_RUN_CMD = "RUN_CMD=daphne -b 0.0.0.0 -p 8000 config.asgi:application"


def _write_starter_catalog(
    project_dir: Path, ctx: dict, feature_libs: list[str], project_type: str,
) -> None:
    """``fixtures/catalog/`` under the service's BASE_DIR: the starter tree
    ``load_catalog --seed-if-empty`` (a bootstrap step after the project's
    seeds) loads into a catalog still empty then, so a fresh app has a
    category to publish into and a project's own categories stand alone."""
    from ._wiring import starter_catalog

    files = starter_catalog(feature_libs)
    if files is None:
        return
    base = project_dir / ctx["service_dir_name"] if project_type == "monolith" else project_dir
    for name, data in files.items():
        _write(base / "fixtures" / "catalog" / name, json.dumps(data, indent=2) + "\n")


#: The minimal preset's pyvips: the same release line the service tier's
#: vips-builder stage builds (_templates.DOCKERFILE_CDN), with libvips bundled.
_PYVIPS_BINARY_REQUIREMENT = "pyvips[binary]>=3.1,<4"


def _append_wiring_requirements(
    project_dir: Path, ctx: dict, feature_libs: list[str], project_type: str,
) -> None:
    """Requirements and run command the selection-derived wiring implies
    (:mod:`stapel_tools._wiring`): an ASGI server when stapel-realtime is
    selected (the sockets are not served by gunicorn's WSGI worker), and
    celery on the minimal preset when a module's beat schedule is written
    into settings (the helpers build celery crontabs)."""
    from ._wiring import beat_sources, realtime_selected

    if project_type == "monolith":
        reqs = project_dir / ctx["service_dir_name"] / "requirements.txt"
    else:
        reqs = project_dir / "requirements.txt"
    if not reqs.exists():
        return
    lines = reqs.read_text().splitlines()
    added = []
    if realtime_selected(feature_libs) and _DAPHNE_REQUIREMENT not in lines:
        added += ["# ASGI server for the WebSocket routes (config/asgi.py)", _DAPHNE_REQUIREMENT]
    if project_type == "minimal" and beat_sources(feature_libs) and not any(
        line.startswith("celery") for line in lines
    ):
        added += ["# The beat schedule in settings is built from celery crontabs", "celery>=5.3"]
    if project_type == "minimal" and "cdn" in feature_libs and not any(
        line.startswith("pyvips") for line in lines
    ):
        # stapel_cdn.images.E001 refuses to boot (and so to migrate) without
        # pyvips. The service tier gets libvips from its Dockerfile's
        # vips-builder stage; this preset runs natively with no image, so the
        # binary wheel carries libvips with it.
        added += [
            "# stapel-cdn's image pipeline: pyvips with libvips bundled (no Dockerfile",
            "# here to install the system library; stapel_cdn.images.E001 without it)",
            _PYVIPS_BINARY_REQUIREMENT,
        ]
    if added:
        reqs.write_text("\n".join([*lines, *added]) + "\n")
    if project_type == "monolith" and realtime_selected(feature_libs):
        env_example = project_dir / ".env.example"
        if env_example.exists():
            text = env_example.read_text()
            env_example.write_text(re.sub(
                r"^RUN_CMD=gunicorn config\.wsgi:application.*$",
                "# daphne, not gunicorn: stapel-realtime's sockets need the ASGI app\n"
                + _DAPHNE_RUN_CMD,
                text, count=1, flags=re.M,
            ))


def _vendor_unreleased(
    project_dir: Path, ctx: dict, feature_libs: list[str], project_type: str, output_dir: Path,
) -> None:
    """Snapshot every unreleased brick and pair of the selection into the
    project (see :mod:`stapel_tools._unreleased`), so the image builds."""
    from . import _unreleased as U

    project_dir = Path(project_dir).resolve()
    root = U.sibling_root(output_dir)
    backend = unreleased(feature_libs)
    pairs = unreleased_pairs([k for k in feature_libs if k in FRONTEND_REACT_LIBS]) \
        if project_type == "monolith" else []
    backend, pairs, absent = U.available(root, backend, pairs)
    for path in absent:
        print(f"  unreleased: no workspace checkout at {path}; the project installs it "
              "only next to that workspace", file=sys.stderr)
    service_dir = project_dir / ctx["service_dir_name"] if project_type == "monolith" else project_dir
    if backend:
        for snap in U.vendor_requirements(service_dir / "requirements.txt", service_dir, root, backend):
            print(f"  unreleased: {snap.path.relative_to(project_dir)} (stapel checkout {snap.commit[:12]})")
        if (service_dir / "Dockerfile").exists():
            U.vendor_dockerfile(service_dir / "Dockerfile")
    if pairs:
        frontend = project_dir / "frontend"
        packed = U.vendor_package_json(
            frontend / "package.json", frontend, root,
            [(k, FRONTEND_REACT_LIBS[k]["package"]) for k in pairs])
        for snap in packed:
            print(f"  unreleased: {snap.path.relative_to(project_dir)}"
                  + (f" (stapel-react checkout {snap.commit[:12]})" if snap.commit else ""))


def _is_celery_requirement(line: str) -> bool:
    """A requirements.txt line that installs celery itself (``celery>=5.3``,
    ``celery[redis]``), not a comment or another package starting with it."""
    name = re.split(r"[\[<>=!~;\s]", line.strip(), maxsplit=1)[0]
    return name.lower() == "celery"


def _setup_pip_deps(
    project_dir: Path,
    modules: list[str],
    module_config: dict[str, dict] | None = None,
):
    reqs = project_dir / "requirements.txt"
    if not reqs.exists():
        return
    lines = reqs.read_text().splitlines()
    has_celery = any(_is_celery_requirement(line) for line in lines)
    for key in modules:
        info = STAPEL_LIBS[key]
        pin = info.get("pin")
        pypi_name = _pypi_name(info)
        extras = _extras_for_lib(key, module_config)
        if has_celery and info.get("celery_extra"):
            extras = sorted({*extras, info["celery_extra"]})
        extras_suffix = f"[{','.join(extras)}]" if extras else ""
        if info.get("ahead_of_pypi"):
            # NOT resolvable from PyPI at this pin today (owner publishes
            # separately — some of these have no PyPI release at all yet).
            # Rendering a `name @ git+https://...` line here would look like
            # a working pin when it is not one: no vX.Y.Z tag exists upstream
            # for these local-only fixes, so `pip install` either 404s or
            # silently resolves an OLDER published version than what this
            # project was actually generated against. The honest, actually
            # -installable-today option is an editable install of the
            # sibling workspace checkout (this project's own directory is a
            # sibling of stapel-core/, stapel-auth/, ... under the same
            # workspace root) — NOT a claim that a pip/PyPI install works.
            # Extras compose the same way on an editable local install
            # (`-e ../stapel-auth[oauth]`) as on a published one.
            entry = f"-e ../{pypi_name}{extras_suffix}"
            note = (
                f"# {info['dir']} — v{pin} is NOT YET installable from PyPI "
                "(workspace-local, ahead of the last published release or "
                "not published at all; owner publishes separately). Editable "
                "install from the sibling checkout below; once published, "
                f"replace with: {pypi_name}{extras_suffix}>={pin},<{_pin_ceiling(pin) or '?'}"
            )
        else:
            ceiling = _pin_ceiling(pin) if pin else None
            entry = (
                f"{pypi_name}{extras_suffix}>={pin},<{ceiling}"
                if pin and ceiling else f"{pypi_name}{extras_suffix}"
            )
            note = f"# {info['dir']} — registry pin v{pin} (stapel-tools checks it against PyPI at release)"
        if entry not in lines:
            lines.append(note)
            lines.append(entry)
    reqs.write_text("\n".join(lines) + "\n")


_VENDORED_CORE_COPY = (
    "# stapel_core is vendored as a git submodule at the project root\n"
    "COPY stapel_core ./stapel_core\n"
)


def _setup_monolith_pip_deps(
    service_dir: Path, modules: list[str], module_config: dict[str, dict] | None,
):
    """Monolith without submodules: every selected library, core included,
    is a pinned PyPI requirement of the service, and the image does not copy
    a vendored stapel_core that was never checked out."""
    _setup_pip_deps(service_dir, modules, module_config)
    dockerfile = service_dir / "Dockerfile"
    if dockerfile.exists():
        text = dockerfile.read_text()
        if _VENDORED_CORE_COPY in text:
            dockerfile.write_text(text.replace(
                _VENDORED_CORE_COPY,
                "# Stapel libraries, stapel_core included, install from PyPI\n"
                "# (requirements.txt); no vendored checkout.\n",
            ))


def _write_env_from_ctx(project_dir: Path, ctx: dict):
    env_example = project_dir / ".env.example"
    if not env_example.exists():
        return
    env = project_dir / ".env"
    if not env.exists():
        # .env.example keeps placeholders (it gets committed); the real .env
        # gets freshly generated secrets.
        text = env_example.read_text()
        text = text.replace(
            "SECRET_KEY=change_me_to_a_long_random_string",
            f"SECRET_KEY={_random_secret()}",
        )
        text = text.replace(
            "JWT_SECRET_KEY=change_me_to_another_long_random_string",
            f"JWT_SECRET_KEY={_random_secret()}",
        )
        text = text.replace(
            "POSTGRES_PASSWORD=change_me",
            f"POSTGRES_PASSWORD={_random_secret(24)}",
        )
        env.write_text(text)
        print("  created .env from .env.example with generated secrets")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


BASE_IMAGE_ENV = "STAPEL_BASE_IMAGE"
_PY_FROM_RE = re.compile(r"^FROM\s+python:\S+(?P<rest>(?:\s+AS\s+\S+)?)\s*$", re.IGNORECASE)


def resolve_base_image(base_image: str | None = None) -> str | None:
    """The ``--base-image`` ref, else ``$STAPEL_BASE_IMAGE``, else ``None``
    (generated Dockerfiles keep their public ``python:`` default)."""
    ref = (base_image or os.environ.get(BASE_IMAGE_ENV) or "").strip()
    if not ref:
        return None
    if re.search(r"\s", ref):
        raise ValueError(f"base image ref must not contain whitespace: {ref!r}")
    return ref


#: The uid a prebuilt stapel base runs the service as.
RUNTIME_UID = "10001"

#: What the service writes at run time, relative to its WORKDIR: the settings
#: defaults (``BASE_DIR / "var"``) and the compose mount points of the shared
#: static/media volumes. An empty named volume inherits the owner of its mount
#: point IN THE IMAGE, so these must exist there, owned by the runtime uid.
RUNTIME_WRITABLE = ("var", "staticfiles", "media")

_COPY_RE = re.compile(r"^COPY\s+", re.IGNORECASE)
_WORKDIR_RE = re.compile(r"^WORKDIR\s+(?P<dir>\S+)\s*$", re.IGNORECASE)


def tiered_base_image(ref: str, dockerfile: Path, text: str) -> str:
    """``ref`` moved to the stapel base tier this service needs.

    The tier is stapel-image-lint's own answer (``service_need``, the IMG002
    rule): stapel-cdn[images] / recordings / video -> media-base, torch & co ->
    ml-base, on the same tag. Only ever raised, never lowered. A ref that is
    not a stapel base, or is pinned by digest (a digest names one image, not
    a tier), is returned unchanged.
    """
    from . import image_lint

    current = image_lint.stapel_base_name(ref)
    if current is None or "@" in ref:
        return ref
    need, _how = image_lint.service_need(dockerfile, text)
    want = image_lint.RANK_BASE[image_lint.NEED_RANK[need]]
    if image_lint.BASE_RANK[want] <= image_lint.BASE_RANK[current]:
        return ref
    head, _, last = ref.rpartition("/")
    _, sep, tag = last.partition(":")
    return f"{head}/{want}{sep}{tag}"


def apply_base_image(project_dir: Path, ref: str) -> list[Path]:
    """Point every generated Python service Dockerfile at ``ref``.

    A stapel base ``ref`` is moved per service to the tier its requirements
    need (``tiered_base_image``), so the scaffold never emits a FROM its own
    image lint rejects (IMG002).

    A prebuilt base runs as a non-root user (uid 10001), so each rewritten
    stage starts with ``USER root`` (the apt lines need it) and the final stage
    drops back to ``USER 10001`` before the service starts. Everything the
    final stage copies lands owned by that uid, and ``RUNTIME_WRITABLE`` is
    created owned by it, so collectstatic and uploads can write (core
    ``storage.E002`` otherwise refuses start). Dockerfiles that do not start
    from ``python:`` (the SPA's node image) are left alone.
    """
    changed: list[Path] = []
    for path in sorted(project_dir.rglob("Dockerfile")):
        if "node_modules" in path.parts or ".git" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        py_from = [i for i, ln in enumerate(lines) if _PY_FROM_RE.match(ln)]
        if not py_from:
            continue
        service_ref = tiered_base_image(ref, path, text)
        last_from = max(i for i, ln in enumerate(lines) if ln.upper().startswith("FROM "))
        final_is_python = last_from in py_from
        chown = f"--chown={RUNTIME_UID}:{RUNTIME_UID}"
        workdir = "/app"
        out: list[str] = []
        for i, ln in enumerate(lines):
            m = _PY_FROM_RE.match(ln)
            in_final = final_is_python and i > last_from
            if m:
                out += [f"FROM {service_ref}{m.group('rest')}", "USER root"]
                continue
            if in_final and _WORKDIR_RE.match(ln):
                workdir = _WORKDIR_RE.match(ln).group("dir").rstrip("/") or "/"
            if in_final and _COPY_RE.match(ln) and "--chown" not in ln:
                ln = _COPY_RE.sub(f"COPY {chown} ", ln, count=1)
            if in_final and ln.startswith("ENV DJANGO_SETTINGS_MODULE"):
                dirs = " ".join(f"{workdir}/{d}" for d in RUNTIME_WRITABLE)
                out += [
                    f"RUN install -d -o {RUNTIME_UID} -g {RUNTIME_UID} {dirs} "
                    f"&& chown {RUNTIME_UID}:{RUNTIME_UID} {workdir}",
                    f"USER {RUNTIME_UID}",
                ]
            out.append(ln)
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        changed.append(path)
    return changed


def create_project(
    name: str,
    project_type: str,
    title: str,
    url: str,
    company_name: str,
    company_email: str,
    modules: list[str],
    output_dir: Path,
    use_submodules: bool = True,
    init_git: bool = True,
    broker: str | None = None,
    task_broker: str | None = None,
    module_config: dict[str, dict] | None = None,
    env_preset: str = "standalone",
    want_auth: bool | None = None,
    want_landing: bool = False,
    auth_model: str | None = None,
    auth_kinds: list[str] | str | None = None,
    posture: str | None = None,
    theme: str | None = None,
    shell: str | None = None,
    slots: dict[str, str] | None = None,
    base_image: str | None = None,
    image_base: str | None = None,
    fleet_tag: str | None = None,
    allow_unreleased: bool = False,
    mobile: str | None = None,
    mobile_offline: bool = False,
    mobile_id: str | None = None,
    mobile_name: str | None = None,
    mobile_shell: str | None = None,
    mobile_maven_repo: str | None = None,
    mobile_avatar_upload: bool = False,
    mobile_providers: dict | None = None,
    navigation: dict | None = None,
    strict: bool = False,
    pitch: str = "",
    recipe: dict | None = None,
    locale: str = "en",
):
    """Generate a project. ``recipe`` (``{"name", "version"}``) names the
    recipe a control plane composed this project from; it is echoed into
    ``stapel.composition.json`` ``provenance.recipe``. ``pitch`` is the
    product in one line (the home page's lead; absent, the home shows the
    title and its destinations only). ``navigation`` is the navigation block
    (navigation-templates spec §3.2: preset, carriers per size class,
    header, destinations, semantic slots); ``strict`` turns "asked for but
    not rendered" into a refusal (Studio's mode)."""
    if not re.fullmatch(r"[a-zA-Z0-9_\-]+", name):
        print("Error: project name must contain only letters, numbers, dashes, underscores", file=sys.stderr)
        sys.exit(1)

    from . import runtime_image

    try:
        base_image_ref = resolve_base_image(base_image)
        image_base = runtime_image.resolve_image_base(image_base)
        if image_base == "fleet":
            fleet_tag = runtime_image.resolve_fleet_tag(fleet_tag)
            if base_image_ref:
                raise ValueError(
                    "--base-image and --image-base fleet both choose the FROM; pass one")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    broker = broker or BROKER_DEFAULTS[project_type]
    if broker not in BROKER_ALLOWED[project_type]:
        allowed = ", ".join(BROKER_ALLOWED[project_type])
        print(
            f"Error: broker '{broker}' is not valid for {project_type} projects "
            f"(allowed: {allowed})",
            file=sys.stderr,
        )
        sys.exit(1)

    task_broker = task_broker or "none"
    if task_broker not in TASK_BROKER_ALLOWED[project_type]:
        allowed = ", ".join(TASK_BROKER_ALLOWED[project_type])
        print(
            f"Error: task broker '{task_broker}' is not valid for {project_type} "
            f"projects (allowed: {allowed})",
            file=sys.stderr,
        )
        sys.exit(1)

    if env_preset not in ENV_PRESETS:
        print(
            f"Error: env-preset '{env_preset}' is not valid (allowed: "
            f"{', '.join(ENV_PRESETS)})",
            file=sys.stderr,
        )
        sys.exit(1)

    if allow_unreleased:
        # The composites' unreleased companions become explicit selections, so
        # every later closure over `modules` sees them (feed next to social,
        # reservations next to booking) exactly as it will once they ship.
        modules = [*modules, *(
            key for key in _expand_with_requires(
                [m for m in modules if m != "core"], unreleased_companions=True)
            if key not in modules
        )]
    try:
        require_released(
            _expand_with_requires([m for m in modules if m != "core"]),
            allow_unreleased=allow_unreleased)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    if module_config:
        if project_type == "microservices":
            print(
                "Error: --module-config applies to monolith/minimal projects; "
                "for microservices pass it to 'stapel-new-service' per service",
                file=sys.stderr,
            )
            sys.exit(1)
        from ._module_config import validate_module_config

        # Fail before any file is written: unknown module, or a key outside the
        # module's capabilities.json axes+extension+required surface, is a hard
        # error.
        validate_module_config(module_config, selected=[*modules, "core"])

    # The gdpr inventory is a FACT about the selection, not a question for the
    # caller: every participating library publishes its own owner name and
    # subject types, so the generator reads them and emits the map. Before the
    # gate below, because a derived map satisfies it — that is the whole point
    # (stapel-studio's scaffold-assembly task calls assemble_scaffold with
    # config=None and had no map to hand over, so every gdpr project it tried
    # to generate was refused).
    if project_type != "monolith" and (want_landing or want_auth):
        print(
            "Error: --landing/--auth wire the generated SPA's routes; only "
            f"monolith projects have a frontend ({project_type} has none). "
            "Sign-in on a minimal project is the backend's: --auth-model.",
            file=sys.stderr,
        )
        sys.exit(1)

    mobile_flags = [
        flag for flag, value in (
            ("--mobile-offline", mobile_offline), ("--mobile-id", mobile_id),
            ("--mobile-name", mobile_name), ("--mobile-shell", mobile_shell),
            ("--mobile-maven-repo", mobile_maven_repo),
            ("--mobile-avatar-upload", mobile_avatar_upload),
        ) if value
    ] + [MOBILE_PROVIDER_FLAGS[k] for k, v in (mobile_providers or {}).items() if v is not None]
    if mobile is None and mobile_flags:
        print(f"Error: {', '.join(mobile_flags)} need --mobile kmp", file=sys.stderr)
        sys.exit(1)
    if mobile_avatar_upload:
        from .composition.kmp.registry import KMP_AVATAR_UPLOAD_MODULE

        if "profiles" not in _expand_with_requires([m for m in modules if m != "core"]):
            print("Error: --mobile-avatar-upload is the profiles brick's avatar change; "
                  "select profiles", file=sys.stderr)
            sys.exit(1)
        if KMP_AVATAR_UPLOAD_MODULE not in modules:
            modules = [*modules, KMP_AVATAR_UPLOAD_MODULE]
            print(f"--mobile-avatar-upload: added {KMP_AVATAR_UPLOAD_MODULE} to the modules "
                  "(the avatar upload's backend)")

    if theme is not None:
        if project_type != "monolith" and mobile is None:
            print(f"Error: --theme styles the generated SPA; {project_type} has none", file=sys.stderr)
            sys.exit(1)
        from ._theme_presets import render_theme_json

        try:
            render_theme_json(title, theme)
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)

    # The auth model is a composition, not a pile of flags: it decides the
    # posture (base settings), the local prototype stage (mock OTP), the login
    # axes and whether the SPA gets a sign-in route. A model that needs
    # accounts brings the auth module with it.
    from ._auth_model import merge_auth_axes
    from ._auth_model import resolve as resolve_auth_model
    from ._signin_delivery import sends_codes

    if project_type == "microservices" and (auth_model or auth_kinds or posture):
        print(
            "Error: --auth-model/--auth-kinds/--posture apply to monolith/minimal "
            "projects; microservices declare the posture per service",
            file=sys.stderr,
        )
        sys.exit(1)
    try:
        auth_comp = resolve_auth_model(
            auth_model, auth_kinds, posture,
            auth_selected="auth" in _expand_with_requires([m for m in modules if m != "core"]),
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    if auth_comp is not None and auth_comp.needs_auth_module and "auth" not in modules:
        modules = [*modules, "auth"]
    # stapel-auth only hands a sign-in code over; stapel-notifications sends it.
    # Without it a stand answers 200 and nobody receives anything.
    if (project_type != "microservices" and sends_codes(auth_comp)
            and "notifications" not in _expand_with_requires([m for m in modules if m != "core"])):
        modules = [*modules, "notifications"]
        print("  Added notifications: it delivers the sign-in codes of this project.")
    if auth_comp is not None and auth_model is not None:
        if want_auth and not auth_comp.has_login_route:
            print(
                f"Error: --auth wires a sign-in route; --auth-model {auth_comp.model} has none",
                file=sys.stderr,
            )
            sys.exit(1)
        if want_auth is None:
            want_auth = auth_comp.has_login_route
    module_config = merge_auth_axes(module_config, auth_comp)

    # stapel-gdpr refuses to pass `manage.py check` (gdpr.E021) when nothing
    # shows the account's user row is in this project; a generated project
    # shows that only by installing stapel-auth. A microservices root wires no
    # feature module, so it has nothing to refuse.
    if project_type != "microservices":
        chosen = _expand_with_requires([m for m in modules if m != "core"])
        if "gdpr" in chosen and "auth" not in chosen:
            print("Error: gdpr requires auth: add auth or drop gdpr", file=sys.stderr)
            sys.exit(1)

    # The shell composition is checked here, before anything is written, with
    # the same inputs the frontend scaffold will plan from.
    web_nav = {k: v for k, v in (navigation or {}).items() if k != "platforms"}
    web_nav_platforms = {k for k in ((navigation or {}).get("platforms") or {}) if k != "kmp"}
    if shell is not None or slots or web_nav or web_nav_platforms:
        if project_type != "monolith":
            print(
                f"Error: --shell/--slot/--nav* compose the generated SPA's chrome; "
                f"{project_type} has none",
                file=sys.stderr,
            )
            sys.exit(1)
    routed_screens: set[str] = set()
    if project_type == "monolith":
        from .composition.emitter import build_composition, emitter_for
        from .composition.model import CompositionError

        selected = _expand_with_requires([m for m in modules if m != "core"])
        wants_auth = ("auth" in selected) if want_auth is None else bool(want_auth)
        try:
            probe = build_composition(
                ctx={"slug": _slugify(name), "title": title, "url": url},
                project_type="monolith", feature_libs=selected, want_auth=wants_auth,
                want_landing=want_landing, auth_comp=auth_comp, theme=theme, shell=shell,
                slots=slots, navigation=navigation, strict=strict,
            )
            emitter_for("react").validate(probe, probe.platform("react"))
            routed_screens = _routed_screen_ids(probe)
        except (CompositionError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)

    from ._gdpr_owners import inject_derived_data_owners

    # Over the EXPANDED selection: a composite's members and companions own
    # stores too (chat, media, profile, reviews under `--modules social gdpr`),
    # and an owner the map leaves out is gdpr.E002/E010.
    module_config = inject_derived_data_owners(
        module_config, [*_expand_with_requires([m for m in modules if m != "core"]), "core"],
    )

    # A library that raises a boot-fatal check when a setting is missing is
    # dead on arrival if the scaffold installs the app and emits nothing —
    # which is what happened to both example apps (stapel_gdpr installed,
    # STAPEL_GDPR nowhere, gdpr.E001 on first boot). The refusal belongs here,
    # while the person who chose the library is still in the room. Runs even
    # with no module_config at all: "supplied nothing" is the failing case.
    from ._module_config import check_required_settings

    check_required_settings(
        [*_expand_with_requires([m for m in modules if m != "core"]), "core"], module_config,
    )

    slug = _slugify(name)
    project_dir = output_dir / name

    mobile_request = None
    if mobile is not None:
        from .composition.model import CompositionError

        try:
            mobile_request = _mobile_request(
                project_type, slug, mobile_offline=mobile_offline, mobile_id=mobile_id,
                mobile_name=mobile_name, mobile_shell=mobile_shell,
                mobile_maven_repo=mobile_maven_repo,
                mobile_avatar_upload=mobile_avatar_upload, mobile_providers=mobile_providers,
            )
            _mobile_composition(
                {"slug": slug, "title": title, "url": url.rstrip("/")}, project_type,
                _expand_with_requires([m for m in modules if m != "core"]),
                want_auth, auth_comp, theme, mobile_request, validate=True,
                navigation=navigation,
            )
        except CompositionError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)

    if project_dir.exists():
        print(f"Error: {project_dir} already exists", file=sys.stderr)
        sys.exit(1)

    print(f"\nCreating {project_type} project '{name}' in {project_dir}/")
    project_dir.mkdir(parents=True)

    # Init git first so submodule add works
    is_git = False
    if init_git:
        result = subprocess.run(["git", "init"], cwd=project_dir, capture_output=True)
        is_git = result.returncode == 0
        if is_git:
            print("  git init")

    clean_url = url.rstrip("/")
    domain = urlparse(clean_url).netloc or clean_url
    ctx = {
        "name": name,
        "slug": slug,
        "title": title,
        "url": clean_url,
        "domain": domain,
        "company_name": company_name,
        "company_email": company_email,
        "service_dir_name": f"svc-{slug}",
        "locale": locale,
    }
    if locale not in PROJECT_LOCALES:
        raise SystemExit(
            f"--locale {locale!r}: one of {', '.join(PROJECT_LOCALES)} "
            "(the locales every pair publishes a catalogue for, plus en)")

    # Ensure core is always first, then close over any hard "requires" (a lib
    # requested without a dependency it hard-needs would ship a broken pip
    # install — see _expand_with_requires).
    feature_only = _expand_with_requires([m for m in modules if m != "core"])
    modules = ["core", *feature_only]

    # cdn auto-wiring (cdn-scaffold-autowire.md): self-documenting STAPEL_CDN/
    # STAPEL_PROFILES defaults — generalizes a hand-applied client
    # avatar fix. Both values below are already each module's OWN library
    # default (stapel-cdn's docs/capabilities.json ASSET_TYPES=["avatar"]/
    # ENABLED_SUBMODULES=["images"]; stapel-profiles' PROFILES_AVATAR_CHECK
    # default "comm") — rendered explicitly only so a generated project's
    # settings state its cdn wiring intent instead of silently relying on
    # upstream defaults, same rationale every other STAPEL_<MOD> block here
    # follows. Never overwrites an explicit --module-config entry for either
    # module; absent when cdn isn't selected (byte-identical regression).
    if "cdn" in feature_only:
        module_config = {**(module_config or {})}
        # A listing photo is stored under its own asset type, the one the
        # generated composer page uploads to (LISTING_IMAGE_ASSET_TYPE);
        # stapel-cdn refuses a type this list does not name.
        # A post picture likewise (POST_IMAGE_ASSET_TYPE, the feed page's
        # upload target). These upload targets are MERGED into an explicit
        # ASSET_TYPES too: a list without them refuses the page's own upload.
        from ._frontend_templates import LISTING_IMAGE_ASSET_TYPE, POST_IMAGE_ASSET_TYPE

        targets = tuple(
            asset for key, asset in (
                ("listings", LISTING_IMAGE_ASSET_TYPE), ("feed", POST_IMAGE_ASSET_TYPE))
            if key in feature_only
        )
        module_config.setdefault("cdn", {
            "ASSET_TYPES": ("avatar", *targets),
            "ENABLED_SUBMODULES": ("images",),
        })
        if targets:
            # stapel-cdn's own default is ("avatar",).
            explicit = tuple(module_config["cdn"].get("ASSET_TYPES") or ("avatar",))
            merged = (*explicit, *(t for t in targets if t not in explicit))
            module_config["cdn"] = {**module_config["cdn"], "ASSET_TYPES": merged}
        if "profiles" in feature_only:
            module_config.setdefault("profiles", {"PROFILES_AVATAR_CHECK": "comm"})
        # ...and the one cdn default that is NOT the library's: the shipped
        # ALLOWED_IMAGE_EXTENSIONS promises .bmp, which no libvips reads
        # without the ImageMagick module, so a generated project failed
        # `manage.py check` with the boot-fatal stapel_cdn.images.E004 on any
        # plain `pip install pyvips[binary]`. Narrowed to the portable web
        # set, per key — an explicit --module-config value still wins.
        from ._module_config import inject_decodable_image_extensions

        module_config = inject_decodable_image_extensions(module_config, feature_only)

    # Selection-derived settings no module can default for itself: listings
    # with no moderation approves on publish; search on the SQLite preset uses
    # the backend search ships for SQLite. Explicit values still win.
    from ._module_config import inject_listings_auto_approve, inject_search_backend_for_sqlite

    module_config = inject_listings_auto_approve(module_config, feature_only)
    if project_type == "minimal":
        module_config = inject_search_backend_for_sqlite(module_config, feature_only)

    # stapel-auth (>= 0.55) does not mount a route block whose axis is off,
    # and its guest door and admin API are off by default. Open exactly what
    # this project's own consumers call: the admin screens the generated SPA
    # routes, and the guest door when a selected module admits guest-keyed
    # writes. An explicit --module-config value still wins.
    if "auth" in feature_only:
        from ._auth_model import merge_surface_axes, surface_axes

        module_config = merge_surface_axes(module_config, surface_axes(
            screens=routed_screens,
            guests=bool(_auto_anonymous_actions(feature_only, auth_comp, module_config)),
        ))

    feature_apps = [
        STAPEL_LIBS[key]["dir"] for key in modules
        if key != "core" and STAPEL_LIBS[key].get("django_app", True)
    ]

    # Generate project structure
    if project_type == "monolith":
        _create_monolith(project_dir, ctx, stapel_apps=feature_apps, broker=broker, task_broker=task_broker, module_config=module_config, env_preset=env_preset, feature_libs=feature_only, want_auth=want_auth, want_landing=want_landing, auth_comp=auth_comp, theme=theme, shell=shell, slots=slots, navigation=navigation, strict=strict, pitch=pitch)
    elif project_type == "minimal":
        _create_minimal(project_dir, ctx, feature_modules=[k for k in modules if k != "core"], module_config=module_config, auth_comp=auth_comp)
        use_submodules = False  # minimal uses pip
    elif project_type == "microservices":
        _create_microservices(project_dir, ctx, broker=broker, task_broker=task_broker)
        if len(modules) > 1:
            print(
                "  Note: feature modules are wired per-service. After "
                "'stapel-new-service <name> --stapel-apps stapel_<mod>', add the "
                "module as a submodule inside the service dir."
            )
            modules = ["core"]  # only shared core lands at the project root

    # Wire in stapel libraries
    if use_submodules and is_git:
        service_dir = ctx["service_dir_name"] if project_type == "monolith" else ""
        _setup_submodules(project_dir, modules, is_git, service_dir=service_dir)
    elif project_type == "monolith":
        _setup_monolith_pip_deps(project_dir / ctx["service_dir_name"], modules, module_config)
    else:
        _setup_pip_deps(project_dir, modules, module_config)

    if allow_unreleased and project_type in ("monolith", "minimal"):
        _vendor_unreleased(project_dir, ctx, feature_only, project_type, output_dir)

    kmp_resolved = None
    if mobile_request is not None:
        kmp_resolved = _write_mobile(project_dir, ctx, project_type, feature_only, want_auth,
                                     auth_comp, theme, mobile_request, navigation=navigation)

    # The project-root composition (navigation-templates spec §3.2, D3): the
    # inputs this project was generated from and the navigation block with
    # every platform's resolved plan — what `stapel-nav-regenerate` rebuilds
    # from and what Studio reads.
    if project_type == "monolith" or mobile_request is not None:
        _write_root_composition(
            project_dir, ctx=ctx, project_type=project_type, feature_libs=feature_only,
            want_auth=want_auth, want_landing=want_landing, auth_model=auth_model,
            auth_kinds=auth_kinds, posture=posture, theme=theme, shell=shell, slots=slots,
            navigation=navigation, strict=strict, kmp_resolved=kmp_resolved, pitch=pitch,
            recipe=recipe,
        )

    if project_type in ("monolith", "minimal"):
        _append_wiring_requirements(project_dir, ctx, feature_only, project_type)
        _write_starter_catalog(project_dir, ctx, feature_only, project_type)

    _write_env_from_ctx(project_dir, ctx)

    if base_image_ref:
        apply_base_image(project_dir, base_image_ref)
    if image_base == "fleet":
        runtime_image.apply_image_base(project_dir, image_base, fleet_tag)

    if is_git and (project_dir / ".gitmodules").exists():
        subprocess.run(["git", "add", "."], cwd=project_dir, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "chore: initialize project"],
            cwd=project_dir, capture_output=True,
        )
        print("  initial commit created")

    print(f"\nProject '{name}' created at {project_dir}/")
    # .env was already created from .env.example with freshly generated
    # secrets (SEC-6) — don't tell the user to re-copy .env.example over it,
    # that would clobber the generated secrets with the shipped placeholders.
    if project_type == "minimal":
        print("  cd", project_dir)
        print("  python -m venv .venv && source .venv/bin/activate")
        print("  pip install -r requirements.txt")
        from ._wiring import seed_commands

        print("  " + " && ".join(["python manage.py migrate", *seed_commands(feature_only),
                                  "python manage.py runserver"]))
        if "auth" in feature_only:
            print("  # first staff account (it asks for a username and a password):")
            print("  python manage.py createsuperuser")
    else:
        print("  cd", project_dir)
        print("  docker compose -f docker-compose.local.yml --env-file .env.local up -d   # this machine")
        print("  # a stand: .env was created with generated secrets (SECRET_KEY, "
              "JWT_SECRET_KEY, POSTGRES_PASSWORD) — review, then:")
        print("  deploy/deploy.sh .env")
        if project_type == "monolith" and "auth" in feature_only:
            print("  # first staff account on that stand, once it is up (it asks for a password):")
            print("  " + superuser_command(ctx["service_dir_name"]))


def superuser_command(service: str) -> str:
    """The one command that creates the first staff account of a deployed
    monolith, run from the project root. ``STAPEL_ENV_FILE`` is what the
    service file reads its environment from. No ``--email``: the user model
    takes no such argument."""
    return ("STAPEL_ENV_FILE=.env docker compose -f docker-compose.yml --env-file .env "
            f"exec {service} python manage.py createsuperuser")


ROOT_COMPOSITION = "stapel.composition.json"

#: The provenance block's shape (README "Project provenance").
PROVENANCE_SCHEMA = "stapel.provenance/1"
#: The trees whose every file the provenance block hashes.
PROVENANCE_TREES: tuple[str, ...] = ("frontend", "mobile")


def _tools_version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("stapel-tools")
    except PackageNotFoundError:
        return "0+unknown"


def scaffold_provenance(project_dir: Path, *, recipe: dict | None = None) -> dict:
    """``stapel.composition.json`` ``provenance``: who generated the project
    and the sha256 of every file the scaffold wrote under ``frontend/`` and
    ``mobile/``, as written. ``regenerated`` names the files
    ``stapel-nav-regenerate`` owns (they must still match after a regenerate);
    every other listed file is the project's from then on. A control plane
    verifies it with sha256 over the file bytes, without stapel-tools."""
    import hashlib

    from .nav_cli import REGENERATED

    root = Path(project_dir)
    files: dict[str, str] = {}
    for tree in PROVENANCE_TREES:
        base = root / tree
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and ".git" not in path.relative_to(root).parts:
                files[path.relative_to(root).as_posix()] = hashlib.sha256(
                    path.read_bytes()).hexdigest()
    regenerated = sorted(f"frontend/{rel}" for rel in REGENERATED
                         if f"frontend/{rel}" in files)
    return {
        "schema": PROVENANCE_SCHEMA,
        "tool": "stapel-tools",
        "version": _tools_version(),
        "recipe": dict(recipe) if recipe else None,
        "hash": "sha256",
        "files": files,
        "regenerated": regenerated,
    }


def _write_root_composition(
    project_dir: Path, *, ctx: dict, project_type: str, feature_libs, want_auth,
    want_landing, auth_model, auth_kinds, posture, theme, shell, slots, navigation,
    strict, kmp_resolved, pitch: str = "", recipe: dict | None = None,
) -> None:
    """``stapel.composition.json`` at the project root: input and echo.

    ``input`` is everything ``stapel-nav-regenerate`` needs to plan the
    frontend again without the original command line; ``navigation`` the
    block as given (aliases resolved); ``resolved`` each platform's plan, the
    same objects ``frontend/`` and ``mobile/`` echo."""
    from .composition.navigation import alias_block, merge_blocks

    resolved: dict = {}
    front = project_dir / "frontend" / ROOT_COMPOSITION
    frontend_input: dict = {}
    if front.exists():
        echo = json.loads(front.read_text(encoding="utf-8"))
        resolved["react"] = echo["navigation"]["resolved"]
    if kmp_resolved is not None:
        resolved["kmp"] = kmp_resolved
    if project_type == "monolith":
        dir_name = ctx["service_dir_name"]
        frontend_input = {
            "backendPrefixes": _reserved_backend_prefixes(ctx["slug"], list(feature_libs)),
            "backendUpstreamDefault": f"{dir_name}:8000",
        }
    block = merge_blocks(alias_block(shell, None), navigation or {})
    doc = {
        "version": 1,
        "generator": "stapel-create-project",
        "provenance": scaffold_provenance(project_dir, recipe=recipe),
        "input": {
            "name": ctx["name"], "slug": ctx["slug"], "type": project_type,
            "title": ctx["title"], "url": ctx["url"], "modules": list(feature_libs),
            "auth": want_auth, "landing": bool(want_landing), "authModel": auth_model,
            "authKinds": auth_kinds, "posture": posture, "theme": theme,
            "slots": dict(slots or {}), "strict": bool(strict), **frontend_input,
            **({"pitch": pitch} if pitch else {}),
            **({"locale": ctx["locale"]} if ctx.get("locale", "en") != "en" else {}),
        },
        "navigation": block,
        "resolved": resolved,
    }
    _write(project_dir / ROOT_COMPOSITION, json.dumps(doc, indent=2) + "\n")
    if project_type == "monolith" and not (project_dir / "stapel.app-nav.json").exists():
        from ._frontend_templates import render_app_nav_json

        # The project's own pages: written once, then the project's.
        _write(project_dir / "stapel.app-nav.json", render_app_nav_json())


def _random_secret(length: int = 64) -> str:
    import secrets
    import string
    # Letters and digits only: values land in .env files, where '#', '$'
    # and quotes are unsafe.
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def run_wizard() -> dict:
    print("\n" + "=" * 60)
    print("  stapel-create-project wizard")
    print("=" * 60)

    name = _ask("Project name (slug)", required=True)
    while not re.fullmatch(r"[a-zA-Z0-9_\-]+", name):
        print("  Use only letters, numbers, dashes, underscores.")
        name = _ask("Project name (slug)", required=True)

    title = _ask("Display name", default=" ".join(w.capitalize() for w in name.replace("-", " ").replace("_", " ").split()))
    project_type = _ask_choice("Project type", PROJECT_TYPES, default="monolith")

    broker = BROKER_DEFAULTS[project_type]
    if project_type == "microservices":
        broker = _ask_choice(
            "Event/RPC broker",
            {
                "nats": "NATS — JetStream events + request-reply RPC, one tiny binary",
                "kafka": "Kafka — heavyweight; pick for hard retention/replay needs",
            },
            default="nats",
        )
    elif project_type == "monolith":
        broker = _ask_choice(
            "Communication transport",
            {
                "none": "In-process + outbox — no broker, same delivery guarantees",
                "nats": "NATS — isolate event handlers in a worker / prepare a service split",
            },
            default="none",
        )

    # Task broker — asked only where the answer differs from the event broker
    # choice in a meaningful way.
    task_broker = "none"
    if project_type == "monolith" and broker == "none":
        task_broker = _ask_choice(
            "Task broker (broker for long-running Tasks)?",
            {
                "none": "none (in-process) — Tasks run where the requested-event lands",
                "nats": "NATS — task.* events go through a broker to a dedicated worker",
            },
            default="none",
        )
    elif project_type == "microservices" and broker != "kafka":
        task_broker = _ask_choice(
            "Task broker?",
            {
                "none": f"same as events ({broker})",
                "kafka": "Kafka — dedicated broker for task.* (hard retention/replay)",
            },
            default="none",
        )
    url = _ask("Site URL", default=f"https://{_slugify(name)}.com")
    company_name = _ask("Company / sender name for emails", default=title)
    company_email = _ask("Company email address", default=f"hello@{_slugify(name)}.com")

    modules: list[str] = []
    if project_type != "minimal":
        modules = _ask_modules()
    else:
        # minimal always gets core + whatever user picks, but no submodules
        print("\nMinimal project uses pip, not submodules. Core is always included.")
        modules = ["core"]
        for key, info in STAPEL_LIBS.items():
            if info["required"]:
                continue
            choice = input(f"  Include {key} ({info['description']})? [y/N]: ").strip().lower()
            if choice in ("y", "yes"):
                modules.append(key)

    print()
    return {
        "name": name,
        "project_type": project_type,
        "title": title,
        "url": url,
        "company_name": company_name,
        "company_email": company_email,
        "modules": modules,
        "broker": broker,
        "task_broker": task_broker,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", nargs="?", help="Project name / slug")
    parser.add_argument("--type", dest="project_type", choices=list(PROJECT_TYPES), help="Project type")
    parser.add_argument("--title", help="Display name")
    parser.add_argument("--url", help="Site URL")
    parser.add_argument("--company-name", help="Company name for emails")
    parser.add_argument("--company-email", help="Company email address")
    parser.add_argument(
        "--modules", nargs="+",
        choices=list(STAPEL_LIBS), metavar="MODULE",
        help="Modules to include (besides core which is always included). "
             f"Available: {', '.join(k for k, v in STAPEL_LIBS.items() if not v['required'] and v.get('released', True))}. "
             f"Not on PyPI yet (needs --allow-unreleased): {', '.join(unreleased(list(STAPEL_LIBS))) or 'none'}",
    )
    parser.add_argument(
        "--allow-unreleased", action="store_true",
        help="Accept modules with no PyPI release; they install from the sibling "
             "workspace checkout (-e ../stapel-<name>), so the project builds "
             "only inside the workspace.",
    )
    parser.add_argument(
        "--broker", choices=["none", "nats", "kafka"],
        help="Event/RPC broker: minimal=none; monolith=none (default) or nats; "
             "microservices=nats (default) or kafka",
    )
    parser.add_argument(
        "--task-broker", choices=["none", "nats", "kafka"],
        help="Dedicated broker for long-running Tasks (default: none — Tasks "
             "ride the Action transport). monolith: nats keeps Actions "
             "in-process while task.* goes through NATS to a worker; "
             "microservices: a broker differing from --broker routes task.* "
             "to it via STAPEL_BUS_BACKEND=routing; minimal: none only",
    )
    parser.add_argument(
        "--module-config", type=Path, metavar="PATH",
        help="JSON file {module: {SETTING_KEY: value}} rendered as "
             "STAPEL_<MOD> = {...} blocks in the generated settings "
             "(non-default capability axes only, e.g. from the CTO brief; "
             "keys validated against the module's docs/capabilities.json "
             "when a sibling checkout has one). Monolith/minimal only.",
    )
    parser.add_argument(
        "--env-preset", choices=list(ENV_PRESETS), default="standalone",
        help="Dev-env channel origin (§57 item 7): 'standalone' (default, "
             "mock providers only) or 'studio' (for projects spun up from "
             "stapel-studio — adds documented email/OAuth STUBS, no real "
             "sender/studio-OAuth infra exists yet). Monolith only today.",
    )
    parser.add_argument("--output-dir", type=Path, default=Path.cwd(), help="Parent directory for the project")
    parser.add_argument("--no-submodules", action="store_true", help="Use pip install instead of git submodules")
    parser.add_argument("--no-git", action="store_true", help="Skip git init")
    parser.add_argument(
        "--landing", action="store_true",
        help="Scaffold a LandingPage.tsx + \"/\" route (scripted-fullstack "
             "navigation, P1). Monolith only today.",
    )
    parser.add_argument(
        "--auth", dest="auth", action="store_true", default=None,
        help="Wire \"/login\" + the /app ProtectedRoute gate into the "
             "generated react-router tree (default: on iff the 'auth' "
             "module is selected). Monolith only today.",
    )
    parser.add_argument(
        "--no-auth", dest="auth", action="store_false",
        help="Never wire auth into the generated route tree, even if the "
             "'auth' module is selected (its runtime still wires into "
             "modules.tsx as usual — just no /login route/ProtectedRoute).",
    )
    parser.add_argument(
        "--auth-model", choices=["none", "anonymous", "public", "internal"],
        help="Who gets an account: none (no accounts, no sign-in route), "
             "anonymous (guest sessions only), public (street "
             "self-registration, stapel-core public_space posture) or "
             "internal (in-house tool: registration closed, accounts created "
             "inside, password sign-in; private_space posture). Default: "
             "public when the auth module is selected. Brings the auth "
             "module and the /login route with it.",
    )
    parser.add_argument(
        "--auth-kinds", metavar="KINDS",
        help="Comma list of sign-in methods for public/internal: "
             "phone,email,password,oauth,magic,sso,passkey,qr. Every login "
             "axis is then stated (unlisted ones off). Default: the "
             "library's for public, password,email for internal.",
    )
    parser.add_argument(
        "--posture", choices=["prototype", "live"],
        help="Posture stage of the inherited settings (default live). The "
             "local settings are always prototype: OTP is mocked (code 0000, "
             "refused to staff and superusers, who sign in to the Django admin "
             "with a password) there, never on a live deployment.",
    )
    parser.add_argument(
        "--theme", metavar="PRESET|PATH",
        help="Colour theme of the generated SPA (frontend/stapel.theme.json): "
             "a preset (default, ocean, forest, crimson, graphite, amber; "
             "each passes @stapel/tokens' contrast gate) or a path to a "
             "theme file copied as is. Monolith only.",
    )
    from ._shell_templates import SHELL_TEMPLATES
    from .nav_cli import add_nav_arguments

    parser.add_argument(
        "--shell", choices=list(SHELL_TEMPLATES), default=None,
        help="Legacy shell template id, an alias of a navigation preset: "
             "topbar-sidenav = --nav-preset dashboard, topbar-only = --nav-preset "
             "shop, sidenav-only = dashboard with --nav-header none. Monolith only.",
    )
    parser.add_argument(
        "--slot", action="append", metavar="SLOT=EMBED[,EMBED]|none", default=None,
        help="Resolve a shell slot: the embed id that fills it (when two "
             "modules claim a single-capacity slot), or none to silence it. "
             "Repeatable, e.g. --slot topbar.end=none, or a comma list to "
             "keep a subset: --slot topbar.end=notifications.bell,auth.account_menu. "
             "Monolith only.",
    )
    parser.add_argument(
        "--base-image", metavar="REF", default=None,
        help="FROM of every generated Python service Dockerfile (also read "
             f"from ${BASE_IMAGE_ENV}). Default: the public python:3.12-slim "
             "image. Use it to build from your own registry's base.",
    )
    parser.add_argument(
        "--image-base", choices=("upstream", "fleet"), default=None,
        help="upstream (default): public python/node images. fleet: backend "
             "FROM stapel-images stapel-runtime (the catalog's closure "
             "preinstalled, a thin project layer), frontend built on "
             "node-build with an alpine export stage that ships only dist/.",
    )
    parser.add_argument(
        "--fleet-tag", metavar="YYYYMMDD-SHA", default=None,
        help="The stapel-images tag for --image-base fleet (also read from "
             "$STAPEL_FLEET_IMAGE_TAG). Default: the tag this stapel-tools "
             "release names.",
    )
    mobile_group = parser.add_argument_group(
        "mobile app (Kotlin Multiplatform: Android, iOS, desktop) — see mobile/README.md")
    mobile_group.add_argument(
        "--mobile", choices=("kmp",), default=None,
        help="Also generate mobile/: a stapel-kmp app over the same backend, with the "
             "installed bricks that have a KMP library, the web's theme and the "
             "project's own modules' generated clients. Selected modules with no KMP "
             "library are listed as pending; sign-in kinds the mobile client cannot "
             "complete (oauth, magic, sso, passkey, qr) are left out, and --mobile is "
             "refused when no selected kind is completable.",
    )
    mobile_group.add_argument(
        "--mobile-offline", action="store_true",
        help="Add the durable cache (stapel-cache-room) and its one offline(...) line.",
    )
    mobile_group.add_argument(
        "--mobile-id", metavar="REVERSE.DNS",
        help="Android application id and iOS bundle id. Default: from --url and the "
             "project name (https://shop.example + shop -> example.shop).",
    )
    mobile_group.add_argument(
        "--mobile-name", metavar="NAME", help="The app's display name. Default: --title.")
    mobile_group.add_argument(
        "--mobile-shell", metavar="TEMPLATE",
        help="stapel-shell template: AdaptiveTabs (default) or Stack.")
    mobile_group.add_argument(
        "--mobile-maven-repo", metavar="local|DIR",
        help="Resolve stapel-kmp artifacts that are not on Maven Central yet from "
             "mavenLocal (local) or a staging repository directory. Required while the "
             "train is unreleased; written to mobile/gradle.properties (stapel.repo).",
    )
    mobile_group.add_argument(
        "--mobile-avatar-upload", action="store_true",
        help="The profiles brick's avatar change: adds cdn (its uploader's backend) to the "
             "modules. The app still passes its picker: ProfilesBrick(picker = ...).",
    )
    mobile_group.add_argument(
        "--mobile-analytics", nargs="?", const="", default=None, metavar="SINKS",
        help="Analytics behind the stapel-analytics hub: a comma list of firebase, appmetrica, "
             "stapel (the project's own analytics backend). Bare: firebase (+ stapel when the "
             "analytics module is selected).")
    mobile_group.add_argument(
        "--mobile-consent", choices=("opt-in", "opt-out"), default=None,
        help="Analytics consent default. Default: opt-in (nothing is collected before consent).")
    mobile_group.add_argument(
        "--mobile-push", nargs="?", const="", default=None, metavar="PROVIDERS",
        help="Push through stapel-push and the notifications module's device registry. Bare: "
             "firebase. Needs notifications in --modules and a completable sign-in.")
    mobile_group.add_argument(
        "--mobile-push-ask", choices=("on-demand", "after-sign-in"), default=None,
        help="When the OS notification permission is asked. Default: on-demand.")
    mobile_group.add_argument(
        "--mobile-firebase-config", metavar="android=PATH,ios=PATH",
        help="The Firebase app's google-services.json / GoogleService-Info.plist (gitignored in "
             "mobile/). Its package name / bundle id must equal the app id. Without it Firebase "
             "is wired as a no-op that says so.")
    parser.add_argument(
        "--locale", default=None, choices=PROJECT_LOCALES,
        help="The one language the product speaks: the frontend registers every pair's "
             "catalogue for it and runs in it, the backend gets LANGUAGE_CODE / LANGUAGES "
             "with that language alone. No language switcher is generated.")
    parser.add_argument(
        "--pitch", default=None, metavar="TEXT",
        help="The product in one line: the lead of the generated home page. Absent, the "
             "home shows the title and the entry points to the top destinations.")
    add_nav_arguments(parser)
    args = parser.parse_args()
    from .composition.model import CompositionError
    from .nav_cli import load_composition_file, navigation_from_args

    file_values = load_composition_file(args.composition) if args.composition else {}
    for attr, key in (
        ("name", "name"), ("project_type", "project_type"), ("title", "title"),
        ("url", "url"), ("company_name", "company_name"),
        ("company_email", "company_email"), ("modules", "modules"),
        ("auth_model", "auth_model"), ("auth_kinds", "auth_kinds"),
        ("posture", "posture"), ("theme", "theme"), ("shell", "shell"),
        ("mobile", "mobile"), ("pitch", "pitch"), ("locale", "locale"),
    ):
        if getattr(args, attr) is None and file_values.get(key) is not None:
            value = file_values[key]
            if attr == "auth_kinds" and isinstance(value, list):
                value = ",".join(value)
            setattr(args, attr, value)
    if args.auth is None and file_values.get("want_auth") is not None:
        args.auth = file_values["want_auth"]
    if not args.landing and file_values.get("want_landing"):
        args.landing = True
    strict = bool(args.strict if args.strict is not None else file_values.get("strict"))
    try:
        navigation = navigation_from_args(args, file_values.get("navigation"))
    except CompositionError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    from ._shell_slots import parse_slot_args

    try:
        slot_choices = parse_slot_args(args.slot) or file_values.get("slots") or None
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    module_config = None
    if args.module_config:
        from ._module_config import load_module_config_file

        module_config = load_module_config_file(args.module_config)

    # Determine if wizard is needed
    non_interactive = (
        args.name
        and args.project_type
        and args.title
        and args.url
        and args.company_name
        and args.company_email
        and args.modules is not None
    )

    if not non_interactive and not sys.stdin.isatty():
        # No terminal to ask on: the wizard would read EOF, and a script or an
        # agent would see rc 0 with no project. Name what the call is missing.
        missing = [
            flag for flag, value in (
                ("<name>", args.name),
                ("--type", args.project_type),
                ("--title", args.title),
                ("--url", args.url),
                ("--company-name", args.company_name),
                ("--company-email", args.company_email),
                ("--modules", args.modules),
            ) if value is None or value == ""
        ]
        parser.error(
            "stdin is not a terminal, so the wizard cannot ask; pass "
            + ", ".join(missing) + " to run non-interactively"
        )

    if non_interactive:
        params = {
            "name": args.name,
            "project_type": args.project_type,
            "title": args.title,
            "url": args.url,
            "company_name": args.company_name,
            "company_email": args.company_email,
            "modules": args.modules or [],
            "broker": args.broker,
            "task_broker": args.task_broker,
        }
    else:
        # Wizard — pre-fill known values, ask for the rest
        try:
            params = run_wizard()
            # Override with any CLI args that were explicitly provided
            if args.name:
                params["name"] = args.name
            if args.project_type:
                params["project_type"] = args.project_type
            if args.title:
                params["title"] = args.title
            if args.url:
                params["url"] = args.url
            if args.company_name:
                params["company_name"] = args.company_name
            if args.company_email:
                params["company_email"] = args.company_email
            if args.modules:
                params["modules"] = args.modules
            if args.broker:
                params["broker"] = args.broker
            if args.task_broker:
                params["task_broker"] = args.task_broker
        except (KeyboardInterrupt, EOFError):
            print("\nAborted: no project was created.", file=sys.stderr)
            sys.exit(130)

    create_project(
        name=params["name"],
        project_type=params["project_type"],
        title=params["title"],
        url=params["url"],
        company_name=params["company_name"],
        company_email=params["company_email"],
        modules=params["modules"],
        output_dir=args.output_dir,
        use_submodules=not args.no_submodules,
        init_git=not args.no_git,
        broker=params.get("broker"),
        task_broker=params.get("task_broker"),
        module_config=module_config,
        env_preset=args.env_preset,
        want_auth=args.auth,
        want_landing=args.landing,
        auth_model=args.auth_model,
        auth_kinds=args.auth_kinds,
        posture=args.posture,
        theme=args.theme,
        shell=args.shell,
        slots=slot_choices,
        base_image=args.base_image,
        image_base=args.image_base,
        fleet_tag=args.fleet_tag,
        allow_unreleased=args.allow_unreleased,
        mobile=args.mobile,
        mobile_offline=args.mobile_offline,
        mobile_id=args.mobile_id,
        mobile_name=args.mobile_name,
        mobile_shell=args.mobile_shell,
        mobile_maven_repo=args.mobile_maven_repo,
        mobile_avatar_upload=args.mobile_avatar_upload,
        mobile_providers={k: getattr(args, f"mobile_{k}") for k in MOBILE_PROVIDER_FLAGS},
        navigation=navigation or None,
        strict=strict,
        pitch=args.pitch or "",
        recipe=file_values.get("recipe"),
        locale=args.locale or "en",
    )


if __name__ == "__main__":
    main()
