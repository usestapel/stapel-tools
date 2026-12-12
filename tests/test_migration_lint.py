"""migration-lint tests — every §3.2 rule, floor computation, base-sha check."""
import json
import subprocess
import tomllib

import pytest

from stapel_tools.migration_lint import (
    FLOOR_ZERO,
    app_report,
    compute_reversible_floor,
    discover_apps,
    lint_paths,
    main,
    resolve_app_label,
    scan_migration_file,
)

# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

HEADER = "from django.db import migrations, models\n\n\nclass Migration(migrations.Migration):\n"


def make_migration(app_dir, name, operations, marker=None, extra_body=""):
    mig_dir = app_dir / "migrations"
    mig_dir.mkdir(parents=True, exist_ok=True)
    (mig_dir / "__init__.py").write_text("")
    lines = []
    for one in [marker] if isinstance(marker, str) else (marker or []):
        lines.append(f"# stapel: {one}")
    lines.append(HEADER)
    lines.append("    dependencies = []\n")
    if extra_body:
        lines.append(extra_body)
    lines.append("    operations = [")
    for op in operations:
        lines.append(f"        {op},")
    lines.append("    ]")
    (mig_dir / f"{name}.py").write_text("\n".join(lines) + "\n")


def make_app(tmp_path, label="shop"):
    app_dir = tmp_path / label
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


CREATE_ORDER = (
    "migrations.CreateModel(name='Order', fields=["
    "('id', models.BigAutoField(primary_key=True)), "
    "('status', models.CharField(max_length=32, null=True)), "
    "('note', models.CharField(max_length=100))])"
)


def run_lint(tmp_path, base_sha=None):
    violations, apps = lint_paths([str(tmp_path)], base_sha=base_sha)
    return violations, apps


def rules(violations):
    return [v.rule for v in violations]


# ---------------------------------------------------------------------------
# MIG001 — destructive ops need the contract-phase marker
# ---------------------------------------------------------------------------


class TestDestructiveMarker:
    @pytest.mark.parametrize("op", [
        "migrations.RemoveField(model_name='order', name='note')",
        "migrations.DeleteModel(name='Order')",
        "migrations.RenameField(model_name='order', old_name='note', new_name='memo')",
        "migrations.RenameModel(old_name='Order', new_name='Purchase')",
    ])
    def test_destructive_without_marker_errors(self, tmp_path, op):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_contract", [op])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert violations[0].level == "error"

    def test_destructive_with_marker_passes(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_contract",
            ["migrations.RemoveField(model_name='order', name='note')"],
            marker="contract-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_alterfield_null_to_not_null_is_destructive(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_tighten",
            ["migrations.AlterField(model_name='order', name='status', "
             "field=models.CharField(max_length=32))"],
        )
        violations, _ = run_lint(tmp_path)
        # MIG001: N-1 code may still write NULL; MIG004: nothing fills the
        # NULLs already in the table.
        assert rules(violations) == ["MIG001", "MIG004"]
        assert "null → NOT NULL" in violations[0].message

    def test_alterfield_max_length_shrink_is_destructive(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_shrink",
            ["migrations.AlterField(model_name='order', name='note', "
             "field=models.CharField(max_length=50))"],
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert "max_length 100 → 50" in violations[0].message

    def test_alterfield_widening_passes(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_widen",
            ["migrations.AlterField(model_name='order', name='note', "
             "field=models.CharField(max_length=200, null=True))"],
        )
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_alterfield_unknown_previous_state_passes(self, tmp_path):
        # Field never seen in this app's migrations (e.g. created before the
        # lint's history horizon) — conservative: no false positive.
        app = make_app(tmp_path)
        make_migration(
            app, "0002_orphan_alter",
            ["migrations.AlterField(model_name='ghost', name='x', "
             "field=models.CharField(max_length=10))"],
        )
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_state_tracks_addfield_then_narrow(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_add",
            ["migrations.AddField(model_name='order', name='tag', "
             "field=models.CharField(max_length=10, null=True))"],
        )
        make_migration(
            app, "0003_narrow",
            ["migrations.AlterField(model_name='order', name='tag', "
             "field=models.CharField(max_length=10, default=''))"],
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert violations[0].path.endswith("0003_narrow.py")


# ---------------------------------------------------------------------------
# MIG001 / MIG005 — cutover-phase, the second legitimate shape
# ---------------------------------------------------------------------------

DELETE_ORDER = "migrations.DeleteModel(name='Order')"
CARRY_OUT = "migrations.RunPython(carry_out, migrations.RunPython.noop)"


class TestCutoverPhase:
    def test_cutover_with_data_path_passes(self, tmp_path):
        # The shape the marker exists for: rows carried out, then the table
        # dropped — one release, one migration.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover", [CARRY_OUT, DELETE_ORDER],
            marker="cutover-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_cutover_without_data_path_still_errors(self, tmp_path):
        # The marker cannot be claimed by typing it: no RunPython, no cutover.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_cutover", [DELETE_ORDER], marker="cutover-phase")
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert "no data-carrying RunPython precedes" in violations[0].message

    def test_cutover_data_path_after_destruction_errors(self, tmp_path):
        # Drop first, copy second — the data path is dead by the time it runs.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover", [DELETE_ORDER, CARRY_OUT],
            marker="cutover-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]

    def test_cutover_noop_forward_is_not_a_data_path(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover",
            ["migrations.RunPython(migrations.RunPython.noop, "
             "migrations.RunPython.noop)", DELETE_ORDER],
            marker="cutover-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]

    def test_cutover_does_not_cover_runsql(self, tmp_path):
        # RunSQL is not accepted as the data path: from the AST a copying
        # INSERT…SELECT and a destructive DDL string look identical.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover",
            ["migrations.RunSQL('INSERT INTO other SELECT * FROM shop_order', "
             "reverse_sql='DELETE FROM other')", DELETE_ORDER],
            marker="cutover-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]

    def test_cutover_covers_only_ops_after_the_data_path(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover",
            ["migrations.RemoveField(model_name='order', name='note')",
             CARRY_OUT, DELETE_ORDER],
            marker="cutover-phase",
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert "RemoveField 'order.note'" in violations[0].message

    def test_both_phase_markers_is_a_contradiction(self, tmp_path):
        # Neither claim is licensed: the author does not know which one they
        # are making, so the destructive op is reported too.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_cutover", [CARRY_OUT, DELETE_ORDER],
            marker=["contract-phase", "cutover-phase"],
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG005", "MIG001"]
        assert all(v.level == "error" for v in violations)
        assert "contradict each other" in violations[0].message

    def test_destructive_with_no_marker_at_all_still_errors(self, tmp_path):
        # Non-vacuity: the data path alone licenses nothing.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_cutover", [CARRY_OUT, DELETE_ORDER])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG001"]
        assert "stapel: cutover-phase" in violations[0].message

    def test_scan_sees_the_cutover_marker(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_x", [CREATE_ORDER], marker="cutover-phase")
        scan = scan_migration_file(app / "migrations" / "0001_x.py")
        assert scan.markers == {"cutover-phase"}


# ---------------------------------------------------------------------------
# MIG003 / floor — irreversible data ops
# ---------------------------------------------------------------------------


class TestIrreversible:
    def test_runpython_without_reverse_errors(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(
            app, "0001_backfill",
            ["migrations.RunPython(forward)"],
            extra_body="",
        )
        # inject the forward callable so the file stays syntactically valid
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG003"]

    def test_runpython_with_reverse_passes(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_backfill", [
            "migrations.RunPython(forward, migrations.RunPython.noop)",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_runpython_reverse_code_none_errors(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_backfill", [
            "migrations.RunPython(forward, reverse_code=None)",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG003"]

    def test_runsql_without_reverse_errors_and_marker_clears(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_raw", ["migrations.RunSQL('DROP INDEX foo')"])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG003"]

        app2 = make_app(tmp_path, "shop2")
        make_migration(
            app2, "0001_raw", ["migrations.RunSQL('DROP INDEX foo')"],
            marker="irreversible",
        )
        violations, apps = lint_paths([str(app2)])
        assert violations == []

    def test_floor_is_latest_irreversible(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_backfill", ["migrations.RunPython(forward)"],
            marker="irreversible",
        )
        make_migration(app, "0003_more", [
            "migrations.AddField(model_name='order', name='x', "
            "field=models.CharField(max_length=5, null=True))",
        ])
        _, apps = run_lint(tmp_path)
        (scan,) = apps
        assert compute_reversible_floor(scan) == "0002_backfill"
        assert scan.watermark == "0003_more"

    def test_floor_zero_when_fully_reversible(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        _, apps = run_lint(tmp_path)
        assert compute_reversible_floor(apps[0]) == FLOOR_ZERO

    def test_stale_irreversible_marker_warns_but_lowers_floor(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER], marker="irreversible")
        violations, apps = run_lint(tmp_path)
        assert rules(violations) == ["MIG102"]
        assert violations[0].level == "warning"
        # the declaration is trusted for the floor (conservative for rollback)
        assert compute_reversible_floor(apps[0]) == "0001_initial"


# ---------------------------------------------------------------------------
# MIG004 — NOT NULL AddField on an existing model
# ---------------------------------------------------------------------------


class TestNotNullAddField:
    def test_not_null_without_default_errors(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert "neither default= nor db_default=" in violations[0].message

    @pytest.mark.parametrize("field", [
        "models.CharField(max_length=10, null=True)",
        "models.CharField(max_length=10, db_default='x')",
        "models.CharField(max_length=10, default='x', db_default='x')",
        "models.JSONField(default=dict, db_default={})",
        "models.DateTimeField(default=timezone.now, db_default=Now())",
        "models.ManyToManyField(to='shop.tag')",
        "models.GeneratedField(expression=F('a'), output_field=models.IntegerField(), "
        "db_persist=True)",
        "models.BigAutoField(primary_key=True)",
    ])
    def test_safe_addfield_variants_pass(self, tmp_path, field):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            f"migrations.AddField(model_name='order', name='kind', field={field})",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    @pytest.mark.parametrize("field", [
        "models.CharField(max_length=10, default='x')",
        "models.BooleanField(default=False)",
        "models.JSONField(default=dict)",
        "models.DateTimeField(default=timezone.now)",
        "models.CharField(max_length=10, default='x', preserve_default=False)",
        "models.CharField(max_length=10, null=False, default='')",
    ])
    def test_python_default_alone_errors(self, tmp_path, field):
        # The default lives in Python: Django backfills existing rows with it
        # and drops it from the column, so the N-1 INSERT that omits the
        # column hits NotNullViolation.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            f"migrations.AddField(model_name='order', name='kind', field={field})",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert "Python-level default=" in violations[0].message
        assert "db_default=" in violations[0].message

    @pytest.mark.parametrize("kw", ["default=None", "db_default=None"])
    def test_none_is_not_a_default(self, tmp_path, kw):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            f"field=models.CharField(max_length=10, {kw}))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]

    def test_real_shape_reason_column_on_a_log_table(self, tmp_path):
        # A machine-reason column added to an existing delivery log, blank
        # default only in Python: published once, broke N-1 inserts.
        app = make_app(tmp_path, "notifications")
        make_migration(app, "0001_initial", [
            "migrations.CreateModel(name='NotificationLog', fields=["
            "('id', models.BigAutoField(primary_key=True))])",
        ])
        make_migration(app, "0015_categories", [
            "migrations.AddField(model_name='notificationlog', name='reason', "
            "field=models.CharField(blank=True, default='', help_text='Why.', "
            "max_length=40))",
            "migrations.CreateModel(name='CategoryPreference', fields=["
            "('id', models.BigAutoField(primary_key=True)), "
            "('category', models.CharField(max_length=40))])",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert "'notificationlog.reason'" in violations[0].message

    def test_real_shape_invitation_phone_and_payload(self, tmp_path):
        # New tables plus FKs onto them in the same file are exempt; the two
        # columns added to the existing invitation table are not.
        app = make_app(tmp_path, "invites")
        make_migration(app, "0001_initial", [
            "migrations.CreateModel(name='WorkspaceInvitation', fields=["
            "('id', models.UUIDField(default=uuid.uuid4, primary_key=True)), "
            "('email', models.EmailField(max_length=254))])",
        ])
        make_migration(app, "0002_membership_entry", [
            "migrations.CreateModel(name='JoinRequest', fields=["
            "('id', models.UUIDField(default=uuid.uuid4, primary_key=True)), "
            "('payload', models.JSONField(blank=True, default=dict))])",
            "migrations.AddField(model_name='workspace', name='join_code', "
            "field=models.CharField(blank=True, max_length=32, null=True, unique=True))",
            "migrations.AddField(model_name='workspaceinvitation', name='payload', "
            "field=models.JSONField(blank=True, default=dict))",
            "migrations.AddField(model_name='workspaceinvitation', name='phone', "
            "field=models.CharField(blank=True, default='', max_length=16))",
            "migrations.AlterField(model_name='workspaceinvitation', name='email', "
            "field=models.EmailField(blank=True, default='', max_length=254))",
            "migrations.AddField(model_name='joinrequest', name='user', "
            "field=models.ForeignKey(on_delete=models.CASCADE, to='auth.user'))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004", "MIG004"]
        messages = " ".join(v.message for v in violations)
        assert "'workspaceinvitation.payload'" in messages
        assert "'workspaceinvitation.phone'" in messages

    def test_same_file_create_model_is_exempt(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [
            CREATE_ORDER,
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10))",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    @pytest.mark.parametrize("fix", [
        "models.CharField(max_length=10, default='', db_default='')",
        "models.CharField(max_length=10, null=True)",
    ])
    def test_published_addfield_fixed_forward_passes(self, tmp_path, fix):
        # The shipped AddField cannot be edited into a fix; a later AlterField
        # that puts the default into the column is the fix.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, default=''))",
        ])
        make_migration(app, "0003_db_default", [
            f"migrations.AlterField(model_name='order', name='kind', field={fix})",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_fix_forward_on_another_field_does_not_count(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, default=''))",
        ])
        make_migration(app, "0003_db_default", [
            "migrations.AlterField(model_name='order', name='note', "
            "field=models.CharField(max_length=100, db_default=''))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert violations[0].path.endswith("0002_add.py")

    def test_alterfield_before_the_addfield_is_not_a_fix(self, tmp_path):
        # Order matters: a db_default that a LATER AddField overwrites is gone.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_alter", [
            "migrations.AlterField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, db_default=''))",
        ])
        make_migration(app, "0003_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, default=''))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]

    def test_create_model_in_an_earlier_file_is_not_exempt_without_base(self, tmp_path):
        # Without --base-sha nothing says 0001 is unreleased: it is an
        # existing table.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, default='x'))",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]

    def test_noqa_suppresses(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10)),  # noqa: MIG004",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_noqa_on_the_opening_line_of_a_multiline_call(self, tmp_path):
        # makemigrations writes one keyword per line; the marker goes on the
        # line the call opens on, which is the line the finding reports.
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(  # noqa: MIG004\n"
            "            model_name='order',\n"
            "            name='kind',\n"
            "            field=models.CharField(max_length=10, default=''),\n"
            "        )",
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_noqa_on_a_later_line_does_not_suppress(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [
            "migrations.AddField(\n"
            "            model_name='order',\n"
            "            name='kind',\n"
            "            field=models.CharField(max_length=10, default=''),  # noqa: MIG004\n"
            "        )",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert violations[0].line == scan_line(app, "0002_add", "AddField(")


def scan_line(app_dir, name, needle):
    text = (app_dir / "migrations" / f"{name}.py").read_text().splitlines()
    return next(i for i, line in enumerate(text, 1) if needle in line)


TIGHTEN_STATUS = (
    "migrations.AlterField(model_name='order', name='status', "
    "field=models.CharField(max_length=32{extra}))"
)
BACKFILL = "migrations.RunPython(backfill, migrations.RunPython.noop)"


class TestNotNullAlterField:
    """null → NOT NULL: the existing NULL rows need a value from somewhere.
    The contract-phase marker answers MIG001 (N-1 stopped writing NULL) and
    isolates the MIG004 question in these tests."""

    def _lint(self, tmp_path, ops):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_tighten", ops, marker="contract-phase")
        violations, _ = run_lint(tmp_path)
        return violations

    def test_tighten_without_fill_errors(self, tmp_path):
        violations = self._lint(tmp_path, [TIGHTEN_STATUS.format(extra="")])
        assert rules(violations) == ["MIG004"]
        assert "AlterField 'order.status'" in violations[0].message
        assert "existing NULL row aborts" in violations[0].message

    @pytest.mark.parametrize("extra", [", db_default='new'", ", default='new'"])
    def test_tighten_with_a_default_passes(self, tmp_path, extra):
        # Django's four-step alter fills the NULLs from the default first.
        violations = self._lint(tmp_path, [TIGHTEN_STATUS.format(extra=extra)])
        assert violations == []

    def test_backfill_before_passes(self, tmp_path):
        violations = self._lint(
            tmp_path, [BACKFILL, TIGHTEN_STATUS.format(extra="")],
        )
        assert violations == []

    def test_backfill_after_errors(self, tmp_path):
        violations = self._lint(
            tmp_path, [TIGHTEN_STATUS.format(extra=""), BACKFILL],
        )
        assert rules(violations) == ["MIG004"]

    def test_noop_runpython_is_not_a_backfill(self, tmp_path):
        violations = self._lint(tmp_path, [
            "migrations.RunPython(migrations.RunPython.noop, migrations.RunPython.noop)",
            TIGHTEN_STATUS.format(extra=""),
        ])
        assert rules(violations) == ["MIG004"]

    def test_noqa_suppresses(self, tmp_path):
        violations = self._lint(
            tmp_path, [TIGHTEN_STATUS.format(extra="") + ",  # noqa: MIG004"],
        )
        assert violations == []

    def test_widening_and_unchanged_nullability_pass(self, tmp_path):
        violations = self._lint(tmp_path, [
            "migrations.AlterField(model_name='order', name='note', "
            "field=models.CharField(max_length=200))",
        ])
        assert violations == []

    def test_tighten_on_a_model_created_in_the_same_file_is_exempt(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [
            CREATE_ORDER,
            "migrations.AlterField(model_name='order', name='status', "
            "field=models.CharField(max_length=32))",
        ], marker="contract-phase")
        violations, _ = run_lint(tmp_path)
        assert violations == []


# ---------------------------------------------------------------------------
# MIG101 — dynamic operations
# ---------------------------------------------------------------------------


class TestDynamicOperations:
    def test_dynamic_operations_warn(self, tmp_path):
        app = make_app(tmp_path)
        mig_dir = app / "migrations"
        mig_dir.mkdir(parents=True)
        (mig_dir / "__init__.py").write_text("")
        (mig_dir / "0001_dyn.py").write_text(
            "from django.db import migrations\n"
            "def build(): return []\n"
            "class Migration(migrations.Migration):\n"
            "    operations = build()\n"
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG101"]
        assert violations[0].level == "warning"


# ---------------------------------------------------------------------------
# MIG002 — base-sha reference check (throwaway git repo)
# ---------------------------------------------------------------------------


def _git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True,
        env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
             "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
             "PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(repo)},
    )


def _sha(repo):
    out = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    )
    return out.stdout.strip()


@pytest.fixture
def git_repo(tmp_path):
    repo = tmp_path / "proj"
    repo.mkdir()
    _git(repo, "init", "-q")
    return repo


class TestBaseShaCheck:
    def _seed(self, repo, models_body):
        app = repo / "shop"
        app.mkdir(exist_ok=True)
        (app / "models.py").write_text(models_body)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        _git(repo, "add", ".")
        _git(repo, "commit", "-q", "-m", "base")
        return app, _sha(repo)

    def test_reference_at_base_errors_even_with_marker(self, git_repo):
        app, base = self._seed(
            git_repo,
            "class Order:\n    def summary(self):\n        return self.note\n",
        )
        make_migration(
            app, "0002_contract",
            ["migrations.RemoveField(model_name='order', name='note')"],
            marker="contract-phase",
        )
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert rules(violations) == ["MIG002"]
        assert "still referenced at base" in violations[0].message
        assert "models.py:3" in violations[0].message

    def test_no_reference_at_base_passes(self, git_repo):
        app, base = self._seed(git_repo, "class Order:\n    pass\n")
        make_migration(
            app, "0002_contract",
            ["migrations.RemoveField(model_name='order', name='note')"],
            marker="contract-phase",
        )
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert violations == []

    def test_migration_already_at_base_is_skipped(self, git_repo):
        # A contract migration that shipped in a PREVIOUS release is not
        # re-checked against the new base.
        app = git_repo / "shop"
        app.mkdir()
        (app / "models.py").write_text("note = 'referenced word note'\n")
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_contract",
            ["migrations.RemoveField(model_name='order', name='note')"],
            marker="contract-phase",
        )
        _git(git_repo, "add", ".")
        _git(git_repo, "commit", "-q", "-m", "base with contract already shipped")
        base = _sha(git_repo)
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert violations == []

    def test_base_sources_exclude_migrations(self, git_repo):
        # the removed field's name obviously appears in old migrations — that
        # must not count as a code reference
        app, base = self._seed(git_repo, "class Order:\n    pass\n")
        make_migration(
            app, "0002_contract",
            ["migrations.RenameField(model_name='order', old_name='note', "
             "new_name='memo')"],
            marker="contract-phase",
        )
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert violations == []

    def test_mig004_table_created_since_base_is_exempt(self, git_repo):
        # 0002 creates the table and is new since the base; 0003 adds a
        # column to it. No released code writes that table.
        app, base = self._seed(git_repo, "class Order:\n    pass\n")
        make_migration(app, "0002_tag", [
            "migrations.CreateModel(name='Tag', fields=["
            "('id', models.BigAutoField(primary_key=True))])",
        ])
        make_migration(app, "0003_tag_kind", [
            "migrations.AddField(model_name='tag', name='kind', "
            "field=models.CharField(max_length=10, default=''))",
        ])
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert violations == []
        # Without the base the same tree reads 0002 as released.
        violations, _ = lint_paths([str(git_repo)])
        assert rules(violations) == ["MIG004"]

    def test_mig004_table_present_at_base_is_not_exempt(self, git_repo):
        app, base = self._seed(git_repo, "class Order:\n    pass\n")
        make_migration(app, "0002_kind", [
            "migrations.AddField(model_name='order', name='kind', "
            "field=models.CharField(max_length=10, default=''))",
        ])
        violations, _ = lint_paths([str(git_repo)], base_sha=base)
        assert rules(violations) == ["MIG004"]

    def test_bad_base_sha_is_a_clear_error(self, git_repo):
        app, _ = self._seed(git_repo, "class Order:\n    pass\n")
        make_migration(
            app, "0002_contract",
            ["migrations.RemoveField(model_name='order', name='note')"],
            marker="contract-phase",
        )
        with pytest.raises(SystemExit, match="base sha"):
            lint_paths([str(git_repo)], base_sha="deadbeef" * 5)


# ---------------------------------------------------------------------------
# Discovery, labels, CLI
# ---------------------------------------------------------------------------


class TestDiscoveryAndCli:
    def test_app_label_from_apps_py(self, tmp_path):
        app = make_app(tmp_path, "stapel_auth")
        (app / "apps.py").write_text(
            "from django.apps import AppConfig\n"
            "class AuthConfig(AppConfig):\n"
            "    name = 'stapel_auth'\n"
            "    label = 'authentication'\n"
        )
        make_migration(app, "0001_initial", [CREATE_ORDER])
        (scan,) = discover_apps(tmp_path)
        assert scan.label == "authentication"

    def test_app_label_falls_back_to_dir_name(self, tmp_path):
        app = make_app(tmp_path, "orders")
        make_migration(app, "0001_initial", [CREATE_ORDER])
        assert resolve_app_label(app) == "orders"

    def test_venv_is_skipped(self, tmp_path):
        hidden = tmp_path / ".venv" / "lib" / "pkg"
        make_migration(hidden, "0001_initial", [CREATE_ORDER])
        assert discover_apps(tmp_path) == []

    def test_app_report_shape(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(
            app, "0002_backfill", ["migrations.RunPython(forward)"],
            marker="irreversible",
        )
        _, apps = run_lint(tmp_path)
        report = app_report(apps[0])
        assert report == {
            "watermark": "0002_backfill",
            "reversible_floor": "0002_backfill",
            "migrations": ["0001_initial", "0002_backfill"],
            "irreversible": ["0002_backfill"],
        }

    def test_cli_json_and_exit_codes(self, tmp_path, capsys):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_bad", [
            "migrations.RemoveField(model_name='order', name='note')",
        ])
        code = main([str(tmp_path), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert code == 1
        assert payload["ok"] is False
        assert payload["errors"] == 1
        assert payload["violations"][0]["rule"] == "MIG001"
        assert payload["apps"]["shop"]["watermark"] == "0002_bad"

    def test_cli_clean_exit_zero(self, tmp_path, capsys):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        assert main([str(tmp_path)]) == 0
        assert "No violations" in capsys.readouterr().out

    def test_strict_promotes_warnings(self, tmp_path, capsys):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER], marker="irreversible")
        assert main([str(tmp_path)]) == 0          # MIG102 is a warning
        assert main([str(tmp_path), "--strict"]) == 1

    def test_marker_detected_by_scan(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_x", [CREATE_ORDER], marker="contract-phase")
        scan = scan_migration_file(app / "migrations" / "0001_x.py")
        assert scan.markers == {"contract-phase"}

    def test_separate_database_and_state_recurses(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_split", [
            "migrations.SeparateDatabaseAndState(database_operations=["
            "migrations.RunSQL('DROP TABLE x')], state_operations=[])",
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG003"]


# ---------------------------------------------------------------------------
# MIG006 — a dependency that names this app by its package, not its label
# ---------------------------------------------------------------------------


def _app_with_label(tmp_path, dir_name, label):
    app = tmp_path / dir_name
    app.mkdir(parents=True, exist_ok=True)
    (app / "apps.py").write_text(
        "from django.apps import AppConfig\n\n\n"
        "class Config(AppConfig):\n"
        f"    name = '{dir_name.replace('-', '_')}'\n"
        f"    label = '{label}'\n"
    )
    return app


def _migration_depending_on(app, name, dep_label, dep_name):
    mig_dir = app / "migrations"
    mig_dir.mkdir(parents=True, exist_ok=True)
    (mig_dir / "__init__.py").write_text("")
    (mig_dir / f"{name}.py").write_text(
        "from django.db import migrations, models\n\n\n"
        "class Migration(migrations.Migration):\n"
        "    dependencies = [\n"
        f"        ('{dep_label}', '{dep_name}'),\n"
        "    ]\n\n"
        "    operations = [\n"
        "        migrations.AlterField(model_name='thing', name='x', "
        "field=models.CharField(max_length=10)),\n"
        "    ]\n"
    )


class TestMIG006DependencyNamesTheLabel:
    """Django resolves dependencies by LABEL. A hand-written migration is
    written by somebody looking at the PACKAGE name, so `("stapel_cdn", …)`
    gets typed where the label is `cdn`. The graph then carries a dangling
    node and every host installing the app fails with NodeNotFoundError on the
    first test that touches a database — while the library's own suite stays
    green, because it never builds the graph.

    Transcribed from the two it was written for, both made in one hour and
    both released: stapel-cdn 0010 and stapel-translate 0023.
    """

    def test_the_package_name_in_place_of_the_label_is_reported(self, tmp_path):
        app = _app_with_label(tmp_path, "stapel-cdn", "cdn")
        make_migration(app, "0009_audio", ["migrations.AddField(model_name='a', name='b', field=models.CharField(max_length=1, null=True))"])
        _migration_depending_on(app, "0010_widen", "stapel_cdn", "0009_audio")

        violations, _apps = lint_paths([str(tmp_path)])
        mig006 = [v for v in violations if v.rule == "MIG006"]
        assert len(mig006) == 1, [str(v) for v in violations]
        assert "this app's label is 'cdn'" in mig006[0].message
        assert "('cdn', '0009_audio')" in mig006[0].message

    def test_the_correct_label_is_silent(self, tmp_path):
        app = _app_with_label(tmp_path, "stapel-cdn", "cdn")
        make_migration(app, "0009_audio", ["migrations.AddField(model_name='a', name='b', field=models.CharField(max_length=1, null=True))"])
        _migration_depending_on(app, "0010_widen", "cdn", "0009_audio")

        assert [v for v in lint_paths([str(tmp_path)])[0] if v.rule == "MIG006"] == []

    def test_a_dependency_on_another_apps_initial_is_not_a_finding(self, tmp_path):
        """THE false positive this rule had on its first sweep, and the reason
        it is not simply "a label we do not recognise": `0001_initial` exists
        in every app in the world, so a legitimate cross-app dependency on
        somebody else's `0001_initial` lit up on three studio apps and on
        stapel-workspaces. Every one of those was correct code."""
        app = _app_with_label(tmp_path / "svc", "studio_cto", "studio_cto")
        make_migration(app, "0001_initial", ["migrations.AddField(model_name='a', name='b', field=models.CharField(max_length=1, null=True))"])
        _migration_depending_on(app, "0002_rls", "studio_projects", "0001_initial")

        assert [v for v in lint_paths([str(tmp_path)])[0] if v.rule == "MIG006"] == []

    def test_a_cross_distribution_dependency_is_never_graded(self, tmp_path):
        """Another distribution's label is not knowable from here."""
        app = _app_with_label(tmp_path, "stapel-workspaces", "workspaces")
        make_migration(app, "0001_initial", ["migrations.AddField(model_name='a', name='b', field=models.CharField(max_length=1, null=True))"])
        _migration_depending_on(app, "0009_audit", "stapel_eventstore", "0001_initial")

        assert [v for v in lint_paths([str(tmp_path)])[0] if v.rule == "MIG006"] == []


# ---------------------------------------------------------------------------
# MIG004 history: published fleet list, pyproject baseline, --write-baseline
# ---------------------------------------------------------------------------

from stapel_tools._mig004_published import PUBLISHED_BEFORE_DB_DEFAULT  # noqa: E402
from stapel_tools.migration_lint import load_baseline, write_baseline  # noqa: E402

PY_DEFAULT_ADD = (
    "migrations.AddField(model_name='{model}', name='{field}', "
    "field=models.CharField(blank=True, default='', max_length=16))"
)


def _invitation_app(tmp_path):
    app = make_app(tmp_path, "workspaces")
    make_migration(app, "0001_initial", [
        "migrations.CreateModel(name='WorkspaceInvitation', fields=["
        "('id', models.BigAutoField(primary_key=True))])",
    ])
    make_migration(app, "0014_membership_entry", [
        PY_DEFAULT_ADD.format(model="workspaceinvitation", field="payload"),
        PY_DEFAULT_ADD.format(model="workspaceinvitation", field="phone"),
    ])
    return app


class TestMig004History:
    # (1) a library with no configuration stays green on what it published
    def test_published_fleet_migrations_need_no_configuration(self, tmp_path):
        _invitation_app(tmp_path)
        notifications = make_app(tmp_path, "notifications")
        make_migration(notifications, "0001_initial", [
            "migrations.CreateModel(name='NotificationLog', fields=["
            "('id', models.BigAutoField(primary_key=True))])",
        ])
        make_migration(notifications, "0015_categories_inbox_quiet_hours", [
            PY_DEFAULT_ADD.format(model="notificationlog", field="reason"),
        ])
        assert not (tmp_path / "pyproject.toml").exists()
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_the_list_keeps_the_two_cases_since_fixed_forward(self):
        # Both shipped live and have since been fixed forward by an
        # AlterField adding db_default in a patch release; the list keeps
        # the original AddFields, which are history either way.
        assert "reason" in " ".join(
            PUBLISHED_BEFORE_DB_DEFAULT["notifications"]["0015_categories_inbox_quiet_hours"]
        )
        assert PUBLISHED_BEFORE_DB_DEFAULT["workspaces"]["0014_membership_entry"] >= {
            "workspaceinvitation.payload", "workspaceinvitation.phone",
        }

    # (2) a migration written after the list is graded in full
    def test_a_new_migration_in_a_listed_app_is_graded(self, tmp_path):
        app = _invitation_app(tmp_path)
        make_migration(app, "0015_invitation_channel", [
            PY_DEFAULT_ADD.format(model="workspaceinvitation", field="channel"),
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert violations[0].path.endswith("0015_invitation_channel.py")

    def test_a_field_added_to_a_listed_migration_is_graded(self, tmp_path):
        # The list names fields, not files: editing an old migration to add
        # another column does not ride on its exemption.
        app = _invitation_app(tmp_path)
        make_migration(app, "0014_membership_entry", [
            PY_DEFAULT_ADD.format(model="workspaceinvitation", field="payload"),
            PY_DEFAULT_ADD.format(model="workspaceinvitation", field="phone"),
            PY_DEFAULT_ADD.format(model="workspaceinvitation", field="locale"),
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert "'workspaceinvitation.locale'" in violations[0].message

    def test_an_unlisted_app_is_graded_with_no_configuration(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0014_membership_entry", [
            PY_DEFAULT_ADD.format(model="order", field="phone"),
        ])
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]

    # (3) no git: tags, history and a checkout are never consulted
    def test_grading_never_runs_git(self, tmp_path, monkeypatch):
        app = _invitation_app(tmp_path)
        make_migration(app, "0015_invitation_channel", [
            PY_DEFAULT_ADD.format(model="workspaceinvitation", field="channel"),
        ])

        def no_git(*args, **kwargs):
            raise AssertionError(f"git consulted: {args!r}")

        monkeypatch.setattr("stapel_tools.migration_lint.subprocess.run", no_git)
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]

    # pyproject baseline
    def _shop_with_history(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [PY_DEFAULT_ADD.format(model="order", field="a")])
        make_migration(app, "0003_add", [PY_DEFAULT_ADD.format(model="order", field="b")])
        return app

    @pytest.mark.parametrize("value", ['"0002"', "2", '"0002_add"'])
    def test_baseline_exempts_up_to_its_number(self, tmp_path, value):
        self._shop_with_history(tmp_path)
        (tmp_path / "pyproject.toml").write_text(
            f"[tool.stapel.migration_lint]\nmig004_baseline = {{ shop = {value} }}\n"
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
        assert violations[0].path.endswith("0003_add.py")

    def test_baseline_also_covers_alterfield_tightening(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_tighten", [TIGHTEN_STATUS.format(extra="")],
                       marker="contract-phase")
        (tmp_path / "pyproject.toml").write_text(
            '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "0002" }\n'
        )
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_baseline_for_another_app_does_not_apply(self, tmp_path):
        self._shop_with_history(tmp_path)
        (tmp_path / "pyproject.toml").write_text(
            '[tool.stapel.migration_lint]\nmig004_baseline = { other = "0099" }\n'
        )
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004", "MIG004"]

    @pytest.mark.parametrize("body", [
        '[tool.stapel.migration_lint]\nmig004_baseline = "0002"',
        '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "latest" }',
        "[tool.stapel.migration_lint]\nmig004_baseline = { shop = true }",
        "[tool.stapel.migration_lint]\nmig004_baseline = { shop = 1.9 }",
        '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "1.9" }',
        "[tool.stapel.migration_lint]\nmig004_baseline = { shop = -1 }",
        '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "-1" }',
        "[tool.stapel]\nmigration_lint = 5",
        "[tool]\nstapel = 5",
        "[tool.stapel.migration_lint\nbroken",
    ])
    def test_malformed_config_exits_2(self, tmp_path, body, capsys):
        self._shop_with_history(tmp_path)
        (tmp_path / "pyproject.toml").write_text(body + "\n")
        with pytest.raises(SystemExit) as raised:
            run_lint(tmp_path)
        assert raised.value.code == 2
        assert main([str(tmp_path), "--strict"]) == 2
        assert "pyproject.toml" in capsys.readouterr().err

    def test_missing_path_exits_2(self, tmp_path, capsys):
        assert main([str(tmp_path / "nope")]) == 2
        assert "does not exist" in capsys.readouterr().err

    def test_an_ancestor_pyproject_outside_git_is_not_read(self, tmp_path):
        # No checkout: only the linted directory configures the lint.
        project = tmp_path / "proj"
        project.mkdir()
        self._shop_with_history(project)
        (tmp_path / "pyproject.toml").write_text(
            '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "9999" }\n'
        )
        violations, _ = lint_paths([str(project)])
        assert rules(violations) == ["MIG004", "MIG004"]

    def test_inside_git_the_checkout_root_pyproject_applies_to_a_subdir(self, git_repo):
        service = git_repo / "svc"
        service.mkdir()
        self._shop_with_history(service)
        (git_repo / "pyproject.toml").write_text(
            '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "0003" }\n'
        )
        violations, _ = lint_paths([str(service)])
        assert violations == []

    def test_write_baseline_records_history_and_grades_what_follows(self, tmp_path, capsys):
        app = self._shop_with_history(tmp_path)
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "shop"\n\n[tool.ruff]\nline-length = 100\n'
        )
        assert main([str(tmp_path), "--strict", "--write-baseline"]) == 0
        text = (tmp_path / "pyproject.toml").read_text()
        assert 'name = "shop"' in text and "line-length = 100" in text
        assert load_baseline(tmp_path / "pyproject.toml") == {"shop": 3}
        # the next migration is graded in full
        make_migration(app, "0004_add", [PY_DEFAULT_ADD.format(model="order", field="c")])
        assert main([str(tmp_path), "--strict"]) == 1
        assert "0004_add.py" in capsys.readouterr().out

    def test_write_baseline_creates_the_file_and_never_moves_down(self, tmp_path):
        self._shop_with_history(tmp_path)
        assert main([str(tmp_path), "--write-baseline"]) == 0
        pyproject = tmp_path / "pyproject.toml"
        assert load_baseline(pyproject) == {"shop": 3}
        write_baseline(pyproject, {"shop": 1, "other": 7})
        assert load_baseline(pyproject) == {"shop": 3, "other": 7}
        assert pyproject.read_text().count("[tool.stapel.migration_lint]") == 1

    def test_write_baseline_keeps_other_keys_of_the_table(self, tmp_path):
        self._shop_with_history(tmp_path)
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text(
            '[tool.stapel.migration_lint]\nmig004_baseline = { shop = "0001" }\n'
            'future_key = 1\n\n[tool.other]\nx = 2\n'
        )
        assert main([str(tmp_path), "--write-baseline"]) == 0
        text = pyproject.read_text()
        assert "future_key = 1" in text and "[tool.other]" in text
        assert load_baseline(pyproject) == {"shop": 3}

    def test_write_baseline_without_findings_writes_nothing(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        assert main([str(tmp_path), "--write-baseline"]) == 0
        assert not (tmp_path / "pyproject.toml").exists()


class TestWriteBaselineLayouts:
    """--write-baseline places the line in whatever layout the file uses, or
    writes nothing. The new text is read back before the file is touched."""

    def _app(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [CREATE_ORDER])
        make_migration(app, "0002_add", [PY_DEFAULT_ADD.format(model="order", field="a")])
        make_migration(app, "0003_add", [PY_DEFAULT_ADD.format(model="order", field="b")])

    @pytest.mark.parametrize("layout, kept", [
        ("[tool.stapel.migration_lint]  # lint config\nother = 1\n", "# lint config"),
        ("[ tool.stapel.migration_lint ]\nother = 1\n", "[ tool.stapel.migration_lint ]"),
        ("[tool]\nstapel.migration_lint.other = 1\n", "stapel.migration_lint.other = 1"),
        ("[tool.stapel]\nmigration_lint.other = 1\n", "migration_lint.other = 1"),
        ("[tool]\nstapel.migration_lint.mig004_baseline = { shop = \"0001\" }  # old\n"
         "stapel.migration_lint.other = 1\n", "# old"),
        ("[tool.stapel.migration_lint]\nmig004_baseline = { shop = \"0001\" }  # history\n"
         "other = 1\n", "# history"),
    ])
    def test_layouts(self, tmp_path, layout, kept):
        self._app(tmp_path)
        pyproject = tmp_path / "pyproject.toml"
        pyproject.write_text('[project]\nname = "x"\n\n' + layout)
        assert main([str(tmp_path), "--strict", "--write-baseline"]) == 0
        text = pyproject.read_text()
        assert kept in text
        data = tomllib.loads(text)
        assert data["tool"]["stapel"]["migration_lint"]["other"] == 1
        assert data["project"]["name"] == "x"
        assert load_baseline(pyproject) == {"shop": 3}

    def test_an_unplaceable_layout_writes_nothing_and_exits_2(self, tmp_path, capsys):
        self._app(tmp_path)
        pyproject = tmp_path / "pyproject.toml"
        original = '[tool.stapel.migration_lint.mig004_baseline]\nshop = "0001"\n'
        pyproject.write_text(original)
        assert main([str(tmp_path), "--write-baseline"]) == 2
        assert pyproject.read_text() == original
        assert "nothing was written" in capsys.readouterr().err


class TestCreateModelSubclass:
    def test_create_model_if_absent_creates_the_table(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [
            "CreateModelIfAbsent(name='TaskRecord', fields=["
            "('id', models.BigAutoField(primary_key=True)), "
            "('note', models.CharField(max_length=10, null=True))])",
            PY_DEFAULT_ADD.format(model="taskrecord", field="kind"),
        ])
        violations, _ = run_lint(tmp_path)
        assert violations == []

    def test_its_fields_seed_the_state_for_a_later_tightening(self, tmp_path):
        app = make_app(tmp_path)
        make_migration(app, "0001_initial", [
            "CreateModelIfAbsent(name='TaskRecord', fields=["
            "('id', models.BigAutoField(primary_key=True)), "
            "('note', models.CharField(max_length=10, null=True))])",
        ])
        make_migration(app, "0002_tighten", [
            "migrations.AlterField(model_name='taskrecord', name='note', "
            "field=models.CharField(max_length=10))",
        ], marker="contract-phase")
        violations, _ = run_lint(tmp_path)
        assert rules(violations) == ["MIG004"]
