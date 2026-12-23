"""stapel-cdn-lint: one fixture tree per rule, positive and negative."""
from __future__ import annotations

import json
import textwrap
from pathlib import Path

import pytest

from stapel_tools import cdn_lint, escape, lint_profile, verify

HEAD = "from django.db import models\nfrom stapel_core.django.cdn import CdnClaim, CdnRefField, CdnRefListField\n\n"

PROOF_TEST = '''
from stapel_cdn.testing import sweep_survival


def test_post_media_survives_sweep():
    with sweep_survival() as media:
        media.assert_survives("post/" + "a" * 64)


def test_the_claim_key_is_frozen():
    assert claim_key(post) == ("posts", "post", "1")


def test_without_the_harness():
    assert True
'''


def _tree(tmp_path: Path, files: dict[str, str], *, library: bool = True) -> Path:
    if library:
        files = {"pyproject.toml": '[project]\nname = "stapel-posts"\n', **files}
    for rel, body in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(body), encoding="utf-8")
    return tmp_path


def _rules(project: Path) -> list[tuple[str, str, int]]:
    return sorted((f.rule, f.path, f.line) for f in cdn_lint.lint_project(project))


def _codes(project: Path) -> list[str]:
    return sorted(f.rule for f in cdn_lint.lint_project(project))


GOOD_MODEL = HEAD + '''\
class Post(models.Model):
    status = models.CharField(max_length=16)
    images = CdnRefListField(blank=True)
    cover = CdnRefField(blank=True, default="")

    cdn_claim = CdnClaim(
        service="posts", entity_type="post",
        live=lambda post: post.status != "deleted",
        watch=("status",),
        proof="tests/test_cdn_claims.py::test_post_media_survives_sweep",
    )

    class Meta:
        app_label = "posts"
'''


def test_a_holder_on_the_type_is_clean(tmp_path):
    project = _tree(tmp_path, {"models.py": GOOD_MODEL, "tests/test_cdn_claims.py": PROOF_TEST})
    assert cdn_lint.lint_project(project) == []


# --------------------------------------------------------------------------- CDN001


def test_cdn001_media_named_plain_columns(tmp_path):
    project = _tree(tmp_path, {"models.py": '''\
        from django.db import models


        class Post(models.Model):
            images = models.JSONField(default=list)
            cover = models.CharField(max_length=150, blank=True)
            title = models.CharField(max_length=150)
        '''})
    findings = cdn_lint.lint_project(project)
    assert [(f.rule, f.line) for f in findings] == [("CDN001", 5), ("CDN001", 6)]
    assert "CdnRefListField" in findings[0].message  # the message names the fix
    assert "CdnRefField" in findings[1].message
    assert "CDN_EXEMPT_FIELDS" in findings[0].message


def test_cdn001_bare_imported_field_and_array_field(tmp_path):
    project = _tree(tmp_path, {"models.py": '''\
        from django.contrib.postgres.fields import ArrayField
        from django.db.models import CharField, Model


        class Album(Model):
            photos = ArrayField(CharField(max_length=150))
        '''})
    assert _codes(project) == ["CDN001"]


def test_cdn001_hint_in_help_text_and_comment(tmp_path):
    project = _tree(tmp_path, {"models.py": '''\
        from django.db import models


        class Page(models.Model):
            hero = models.CharField(max_length=150, help_text="CDN ref of the hero picture")
            # the CDN ref of the header strip
            strip = models.CharField(max_length=150)
            kind = models.CharField(max_length=10, choices=[("cdn", "CDN")], help_text="cdn or url")
            short = models.CharField(max_length=20, help_text="cdn slug")
        '''})
    # an enum or a column too short for `<kind>/<64 hex>` is a discriminator
    assert [line for _r, _p, line in _rules(project)] == [5, 7]


def test_cdn001_cdn_validator_on_the_field_and_on_the_assignment(tmp_path):
    project = _tree(tmp_path, {
        "models.py": '''\
            from django.db import models
            from stapel_core.django.cdn.validators import validate_cdn_reference


            class Banner(models.Model):
                hero = models.CharField(max_length=150, validators=[validate_cdn_reference])
                strip_key = models.CharField(max_length=150)
                plain = models.CharField(max_length=150)
            ''',
        "services.py": '''\
            def set_strip(banner, value):
                validate_cdn_reference(value)
                banner.strip_key = value
                banner.save()
            ''',
    })
    assert [line for _r, _p, line in _rules(project)] == [6, 7]


def test_cdn001_serializer_and_form_fields_are_not_columns(tmp_path):
    project = _tree(tmp_path, {"serializers.py": '''\
        from django import forms
        from rest_framework import serializers
        from rest_framework.serializers import CharField


        class PostSerializer(serializers.Serializer):
            images = serializers.ListField(child=serializers.CharField())
            cover = serializers.CharField()
            avatar = CharField()


        class PostForm(forms.Form):
            image = forms.CharField()
        '''})
    assert cdn_lint.lint_project(project) == []


def test_cdn001_exemption_with_a_reason_and_without(tmp_path):
    project = _tree(tmp_path, {"models.py": '''\
        from django.db import models


        class Email(models.Model):
            CDN_EXEMPT_FIELDS = {
                "attachments": "metadata dicts of a captured message; no CDN refs",
            }
            attachments = models.JSONField(default=list)


        class Card(models.Model):
            CDN_EXEMPT_FIELDS = {"image": ""}
            image = models.CharField(max_length=500)
        '''})
    findings = cdn_lint.lint_project(project)
    assert [(f.rule, f.line) for f in findings] == [("CDN001", 12)]
    assert "has no reason" in findings[0].message


def test_cdn001_abstract_base_reported_once(tmp_path):
    project = _tree(tmp_path, {"models.py": '''\
        from django.db import models


        class Content(models.Model):
            og_image = models.CharField(max_length=150)

            class Meta:
                abstract = True


        class Page(Content):
            pass


        class Article(Content):
            pass
        '''})
    assert _rules(project) == [("CDN001", "models.py", 5)]


# --------------------------------------------------------------------------- CDN002


@pytest.mark.parametrize(
    "distribution, rel, fires",
    [
        ("stapel-tools", "stapel_tools/cdn_lint.py", False),
        ("stapel-tools", "stapel_tools/other.py", True),
        ("stapel-posts", "stapel_tools/cdn_lint.py", True),
    ],
    ids=["the-vocabulary", "another-file", "another-distribution"],
)
def test_cdn002_skips_only_the_linters_own_vocabulary(tmp_path, distribution, rel, fires):
    project = _tree(tmp_path, {
        "pyproject.toml": f'[project]\nname = "{distribution}"\n',
        rel: 'SYNC_NAMES = frozenset({"cdn.refs_sync"})\n',
    }, library=False)
    assert _rules(project) == ([("CDN002", rel, 1)] if fires else [])


def test_cdn002_hand_rolled_registration(tmp_path):
    project = _tree(tmp_path, {
        "services.py": '''\
            from stapel_core.comm import call
            from stapel_core.django.cdn.ref_sync import sync_cdn_refs


            def save_post(post):
                sync_cdn_refs("posts", "post", post.pk, [], post.images)
                call("cdn.refs_sync", {"refs": post.images})
            ''',
        "conf.py": 'DEFAULTS = {"MEDIA_REFS_FUNCTION": "cdn.refs_sync"}\n',
        # a comment or docstring naming it is prose, not a mechanism
        "notes.py": '"""Hosts once called ``cdn.refs_sync`` by hand."""\n# cdn.refs_sync\n',
        # a test may drive the mechanism on purpose
        "tests/test_x.py": 'sync_cdn_refs("a", "b", 1, [], [])\n',
    })
    findings = cdn_lint.lint_project(project)
    assert [(f.rule, f.path, f.line) for f in findings] == [
        ("CDN002", "conf.py", 1),
        ("CDN002", "services.py", 6),
        ("CDN002", "services.py", 7),
    ]
    assert "CdnRefField" in findings[1].message and "cdn_claims_sync" in findings[1].message


@pytest.mark.parametrize("dist", ["stapel-core", "stapel-cdn"])
def test_cdn002_does_not_apply_to_the_owners(tmp_path, dist):
    project = _tree(tmp_path, {
        "pyproject.toml": f'[project]\nname = "{dist}"\n',
        "ref_sync.py": 'def go():\n    sync_cdn_refs("a", "b", 1, [], [])\n',
    }, library=False)
    assert cdn_lint.lint_project(project) == []


# --------------------------------------------------------------------------- CDN003


def test_cdn003_bypassing_writes(tmp_path):
    project = _tree(tmp_path, {
        "models.py": GOOD_MODEL,
        "tests/test_cdn_claims.py": PROOF_TEST,
        "services.py": '''\
            from django.db import connection
            from django.db.models import F
            from stapel_core.django.cdn import claims

            from .models import Post


            def bad_update(pk):
                Post.objects.filter(pk=pk).update(images=[])


            def bad_restore(pk):
                Post.objects.filter(pk=pk).update(status="live")


            def bad_f(pk):
                qs = Post.objects.filter(pk=pk)
                qs.update(cover=F("cover"))


            def bad_bulk(objs):
                Post.objects.bulk_update(objs, ["cover", "status"])


            def bad_raw(pk):
                with connection.cursor() as cur:
                    cur.execute("UPDATE posts_post SET cover = '' WHERE id = %s", [pk])


            def bad_raw_delete(qs):
                Post.objects.all()._raw_delete("default")


            def fine_other_column(pk):
                Post.objects.filter(pk=pk).update(title="x")


            def fine_sanctioned(pk):
                claims.update(Post.objects.filter(pk=pk), images=[])
                claims.bulk_update([], ["cover"])


            def fine_resynced(pk):
                qs = Post.objects.filter(pk=pk)
                qs.update(images=[])
                claims.resync(qs)


            def fine_dict(d):
                d.update(images=[])


            def fine_read():
                return connection.cursor().execute("SELECT cover FROM posts_post")
            ''',
    })
    findings = [f for f in cdn_lint.lint_project(project) if f.rule == "CDN003"]
    assert [f.line for f in findings] == [9, 13, 18, 22, 27, 31]
    assert "F() expression" in findings[2].message
    assert all("claims.update(queryset" in f.message for f in findings)


def test_cdn003_reads_migrations_after_adoption_only(tmp_path):
    rewrite = '''\
        from django.db import migrations


        def forwards(apps, schema_editor):
            Post = apps.get_model("posts", "Post")
            for post in Post.objects.all():
                Post.objects.filter(pk=post.pk).update(images=[])
        '''
    project = _tree(tmp_path, {
        "models.py": GOOD_MODEL,
        "tests/test_cdn_claims.py": PROOF_TEST,
        "migrations/__init__.py": "",
        "migrations/0001_initial.py": "from django.db import migrations\n",
        "migrations/0002_rewrite_images.py": rewrite,
        "migrations/0003_cdn_ref_fields.py": "import stapel_core.django.cdn.fields\n# CdnRefListField\n",
        "migrations/0004_rewrite_again.py": rewrite,
    })
    assert _rules(project) == [("CDN003", "migrations/0004_rewrite_again.py", 7)]


def test_cdn003_tests_may_assert_the_runtime_guard(tmp_path):
    project = _tree(tmp_path, {
        "models.py": GOOD_MODEL,
        "tests/test_cdn_claims.py": PROOF_TEST + '''

def test_refused():
    with pytest.raises(UntrackedCdnRefWrite):
        Post.objects.update(cover="x")
''',
    })
    assert cdn_lint.lint_project(project) == []


# --------------------------------------------------------------------------- CDN004


@pytest.mark.parametrize(
    ("claim", "expected"),
    [
        ("", "declares no `cdn_claim`"),
        ('cdn_claim = CdnClaim(service="posts", entity_type="post")', "has no `proof=`"),
        (
            'cdn_claim = CdnClaim(service="posts", entity_type="post", '
            'proof="tests/test_missing.py::test_x")',
            "does not exist",
        ),
        (
            'cdn_claim = CdnClaim(service="posts", entity_type="post", '
            'proof="tests/test_cdn_claims.py::test_renamed")',
            "is not defined",
        ),
        (
            'cdn_claim = CdnClaim(service="posts", entity_type="post", '
            'proof="tests/test_cdn_claims.py::test_without_the_harness")',
            "does not use stapel_cdn.testing.sweep_survival",
        ),
    ],
)
def test_cdn004_claim_without_a_proof(tmp_path, claim, expected):
    project = _tree(tmp_path, {
        "models.py": HEAD + f'''\
class Post(models.Model):
    cover = CdnRefField(blank=True, default="")
    {claim}
''',
        "tests/test_cdn_claims.py": PROOF_TEST,
    })
    findings = [f for f in cdn_lint.lint_project(project) if f.rule == "CDN004"]
    assert len(findings) == 1
    assert expected in findings[0].message
    assert "sweep_survival()" in findings[0].message  # names the fix


def test_cdn004_proof_through_a_helper_and_a_class(tmp_path):
    project = _tree(tmp_path, {
        "models.py": HEAD + '''\
class Post(models.Model):
    cover = CdnRefField(blank=True, default="")
    cdn_claim = CdnClaim(
        service="posts", entity_type="post",
        proof="tests/test_cdn_claims.py::TestClaims::test_survives[case-1]",
    )


class Draft(models.Model):
    cover = CdnRefField(blank=True, default="")
    cdn_claim = CdnClaim(
        service="posts", entity_type="draft",
        proof="tests/test_cdn_claims.py::test_draft_survives",
    )
''',
        "tests/test_cdn_claims.py": '''\
from stapel_cdn import testing


def _check():
    with testing.sweep_survival() as media:
        media.assert_survives("x")


class TestClaims:
    def test_survives(self):
        _check()


def test_draft_survives():
    _check()


def test_pins():
    assert key == ("posts", "post")
    assert key == ("posts", "draft")
''',
    })
    assert cdn_lint.lint_project(project) == []


def test_cdn004_extra_refs_only_claim_needs_a_proof(tmp_path):
    project = _tree(tmp_path, {"models.py": HEAD + '''\
class Report(models.Model):
    evidence = models.JSONField(default=dict)
    cdn_claim = CdnClaim(service="moderation", entity_type="report", extra_refs=len, watch=("evidence",))
'''})
    assert _codes(project) == ["CDN004", "CDN005"]


# --------------------------------------------------------------------------- CDN005


def test_cdn005_default_identity_in_a_library(tmp_path):
    files = {
        "models.py": HEAD + '''\
class Post(models.Model):
    cover = CdnRefField(blank=True, default="")
    cdn_claim = CdnClaim(proof="tests/test_cdn_claims.py::test_post_media_survives_sweep")
''',
        "tests/test_cdn_claims.py": PROOF_TEST,
    }
    findings = cdn_lint.lint_project(_tree(tmp_path / "lib", files))
    assert [(f.rule, f.level) for f in findings] == [("CDN005", "warning")]
    assert 'service="<app>"' in findings[0].message
    # a host project is free to rely on the derived identity
    assert cdn_lint.lint_project(_tree(tmp_path / "host", {**files, "manage.py": ""})) == []


def test_cdn005_stated_identity_not_pinned_by_a_test(tmp_path):
    project = _tree(tmp_path, {
        "models.py": GOOD_MODEL.replace('entity_type="post"', 'entity_type="article"'),
        "tests/test_cdn_claims.py": PROOF_TEST,
    })
    findings = cdn_lint.lint_project(project)
    assert [(f.rule, f.level) for f in findings] == [("CDN005", "warning")]
    assert "no test pins it" in findings[0].message


# --------------------------------------------------------------------------- plumbing


def test_vocabulary_fallback_equals_core():
    """The fallback copy is the one core owns; a drift is red here. Read off
    the installed core's source, as the lint does (no Django settings)."""
    source = cdn_lint._core_claims_source()
    if source is None:
        pytest.skip("stapel-core >= 0.105.0 not installed")
    names, origin = cdn_lint.media_field_names()
    assert origin == str(source)
    assert names == cdn_lint._MEDIA_FIELD_NAMES_FALLBACK
    assert "avatar" in names and "images" in names


def test_wired_into_verify_profile_and_escape_registry():
    assert "stapel-cdn-lint" in verify.COMPOSED_LINTERS
    assert lint_profile.LINTER_SURFACES["stapel-cdn-lint"] == "python"
    for code in ("CDN001", "CDN002", "CDN003", "CDN004", "CDN005"):
        info = escape.RULE_REGISTRY[code]
        assert info.linter == "stapel-cdn-lint"


def test_verify_reports_cdn_findings(tmp_path):
    project = _tree(tmp_path, {"models.py": "from django.db import models\n\n\nclass P(models.Model):\n    avatar = models.CharField(max_length=200)\n"})
    reports = {r.name: r for r in verify.verify_project(project)}
    assert reports["stapel-cdn-lint"].errors == 1
    assert reports["stapel-cdn-lint"].findings[0]["rule"] == "CDN001"


def test_cli_json_and_exit_codes(tmp_path, capsys):
    clean = _tree(tmp_path / "clean", {"models.py": GOOD_MODEL, "tests/test_cdn_claims.py": PROOF_TEST})
    assert cdn_lint.main([str(clean), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True

    warn = _tree(tmp_path / "warn", {
        "models.py": GOOD_MODEL.replace('entity_type="post"', 'entity_type="article"'),
        "tests/test_cdn_claims.py": PROOF_TEST,
    })
    assert cdn_lint.main([str(warn)]) == 0
    assert cdn_lint.main([str(warn), "--strict"]) == 1

    red = _tree(tmp_path / "red", {"models.py": "from django.db import models\n\n\nclass P(models.Model):\n    logo = models.TextField()\n"})
    assert cdn_lint.main([str(red)]) == 1
    assert cdn_lint.main([str(tmp_path / "missing")]) == 2


def test_inversion_script_red_on_old_green_on_new(tmp_path):
    """The checked-in inversion run, over a synthetic holder: red at the old
    tag, clean at the fixed one, and a wrong expectation turns it red."""
    import importlib.util
    import subprocess

    spec = importlib.util.spec_from_file_location(
        "cdn_lint_inversion",
        Path(__file__).resolve().parents[1] / "scripts" / "cdn_lint_inversion.py",
    )
    inversion = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inversion)

    repo = tmp_path / "stapel-holder"
    repo.mkdir()

    def git(*args):
        subprocess.run(
            ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com",
             "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
            check=True, capture_output=True,
        )

    git("init", "-q")
    _tree(repo, {"models.py": "from django.db import models\n\n\nclass Post(models.Model):\n    cover = models.CharField(max_length=150)\n"})
    git("add", "models.py", "pyproject.toml")
    git("commit", "-q", "-m", "old")
    git("tag", "v0.1.0")
    _tree(repo, {"models.py": GOOD_MODEL, "tests/test_cdn_claims.py": PROOF_TEST})
    git("add", "models.py", "tests/test_cdn_claims.py")
    git("commit", "-q", "-m", "new")
    git("tag", "v0.2.0")

    ok, rows = inversion.run(tmp_path, [("stapel-holder", "v0.1.0", {"CDN001": 1}, "v0.2.0")])
    assert ok, rows
    assert rows[0]["found_old"] == {"CDN001": 1} and rows[0]["found_new"] == {}

    ok, _rows = inversion.run(tmp_path, [("stapel-holder", "v0.1.0", {}, "v0.2.0")])
    assert not ok
    ok, _rows = inversion.run(tmp_path, [("stapel-holder", "v0.1.0", {"CDN001": 1}, "v0.1.0")])
    assert not ok
