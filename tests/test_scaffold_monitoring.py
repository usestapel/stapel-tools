"""The monitoring overlay a generated project gets, checked on the generated
tree: safe by default, metrics that matter on one VPS, rules with windows,
delivery that is never silently absent, backup and log signals, dashboards
that read only what the stack scrapes, error tracking off unless asked, and
the operator's page.

Structural checks run everywhere. The container checks (promtool over the
scrape config, a Grafana that boots the provisioning) run only with
STAPEL_DOCKER_TESTS=1 - the CI job `monitoring-overlay` sets it.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
from base64 import b64encode

import pytest
import yaml

from stapel_tools import _monitoring_templates as mt
from stapel_tools.create_project import create_project
from stapel_tools.new_service import scaffold_service


def _create(out_dir, ptype="monolith", name="app"):
    create_project(
        name=name, project_type=ptype, title=name.capitalize(),
        url="https://x.dev", company_name="X", company_email="x@x.dev",
        modules=["core"], output_dir=out_dir,
        use_submodules=False, init_git=False,
    )
    return out_dir / name


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    return _create(tmp_path_factory.mktemp("mon"))


@pytest.fixture(scope="module")
def overlay(generated):
    return yaml.safe_load((generated / "docker-compose.monitoring.yml").read_text())


@pytest.fixture(scope="module")
def rules(generated):
    doc = yaml.safe_load((generated / "service-configs" / "grafana" / "provisioning"
                          / "alerting" / "rules.yaml").read_text())
    return {r["uid"]: r for g in doc["groups"] for r in g["rules"]}


def _scrape_jobs(project):
    doc = yaml.safe_load((project / "service-configs" / "prometheus" / "prometheus.yml").read_text())
    return {j["job_name"]: j for j in doc["scrape_configs"]}


# ─── 1. Safe by default ──────────────────────────────────────────────────────

class TestSafeByDefault:
    def test_every_published_port_is_bound_to_localhost(self, overlay):
        published = {}
        for name, svc in overlay["services"].items():
            for port in svc.get("ports", []):
                assert str(port).startswith("127.0.0.1:"), (name, port)
                published[name] = port
        # Grafana and Prometheus only; exporters publish nothing.
        assert set(published) == {"grafana", "prometheus"}

    def test_grafana_password_is_required_and_the_doors_are_shut(self, overlay):
        env = overlay["services"]["grafana"]["environment"]
        assert env["GF_SECURITY_ADMIN_PASSWORD"].startswith("${GRAFANA_ADMIN_PASSWORD:?")
        assert env["GF_AUTH_ANONYMOUS_ENABLED"] == "false"
        assert env["GF_USERS_ALLOW_SIGN_UP"] == "false"

    def test_example_env_leaves_the_password_empty_and_the_real_env_fills_it(self, generated):
        example = (generated / ".env.example").read_text()
        assert re.search(r"^GRAFANA_ADMIN_PASSWORD=$", example, re.M)
        real = (generated / ".env").read_text()
        m = re.search(r"^GRAFANA_ADMIN_PASSWORD=(\S+)$", real, re.M)
        assert m and len(m.group(1)) >= 20

    def test_images_are_pinned_by_exact_tag(self, overlay):
        for name, svc in overlay["services"].items():
            image = svc["image"]
            assert re.search(r":v?\d+\.\d+\.\d+$", image), (name, image)
            assert image == mt.IMAGES[name]

    def test_every_container_has_memory_and_cpu_limits_sized_for_4gb(self, overlay):
        total = 0
        for name, svc in overlay["services"].items():
            assert "mem_limit" in svc and "cpus" in svc, name
            total += int(svc["mem_limit"].rstrip("m"))
        # Ceilings that leave the application most of a 4 GB host.
        assert total <= 1536, total

    @pytest.mark.skipif(shutil.which("docker") is None, reason="docker CLI not installed")
    def test_compose_refuses_to_start_without_the_password(self, generated):
        env = generated / ".env.nopw"
        env.write_text(re.sub(r"^GRAFANA_ADMIN_PASSWORD=.*$", "GRAFANA_ADMIN_PASSWORD=",
                              (generated / ".env").read_text(), flags=re.M))
        try:
            proc = subprocess.run(
                ["docker", "compose", "--env-file", str(env), "-f", "docker-compose.yml",
                 "-f", "docker-compose.monitoring.yml", "config", "-q"],
                cwd=generated, capture_output=True, text=True,
                env={**os.environ, "STAPEL_ENV_FILE": str(env)},
            )
        finally:
            env.unlink()
        assert proc.returncode != 0
        assert "GRAFANA_ADMIN_PASSWORD" in proc.stderr


# ─── 2. Metrics that matter on one VPS ───────────────────────────────────────

class TestScrapedMetrics:
    def test_the_host_the_stores_and_the_edge_are_scraped(self, generated):
        jobs = _scrape_jobs(generated)
        assert jobs["node"]["static_configs"][0]["targets"] == ["node-exporter:9100"]
        assert jobs["postgres"]["static_configs"][0]["targets"] == ["postgres-exporter:9187"]
        assert jobs["redis"]["static_configs"][0]["targets"] == ["redis-exporter:9121"]
        probe = jobs["public-url"]
        assert probe["static_configs"][0]["targets"] == ["https://x.dev/"]
        assert probe["relabel_configs"][-1]["replacement"] == "blackbox-exporter:9115"

    def test_every_service_is_scraped_at_cores_metrics_endpoint(self, generated):
        job = _scrape_jobs(generated)["svc-app"]
        assert job["metrics_path"] == "/app/api/metrics/"
        assert job["static_configs"][0]["targets"] == ["svc-app:8000"]

    def test_exporters_reuse_the_projects_env_names(self, overlay):
        pg = overlay["services"]["postgres-exporter"]["environment"]
        assert pg["DATA_SOURCE_USER"] == "${POSTGRES_USER:-stapel}"
        assert pg["DATA_SOURCE_PASS"].startswith("${POSTGRES_PASSWORD")
        redis = overlay["services"]["redis-exporter"]["environment"]
        assert redis["REDIS_ADDR"].startswith("${REDIS_URL")

    def test_the_celery_queue_of_each_service_is_a_checked_key(self, generated, overlay):
        keys = overlay["services"]["redis-exporter"]["environment"]["REDIS_EXPORTER_CHECK_SINGLE_KEYS"]
        assert keys == "db0=app"
        settings = (generated / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert 'CELERY_TASK_DEFAULT_QUEUE = "app"' in settings

    def test_new_and_removed_services_keep_the_queue_keys_in_step(self, tmp_path):
        from stapel_tools.remove_service import _remove_monitoring_queue_key

        proj = _create(tmp_path, "microservices", "micro")
        path = proj / "docker-compose.monitoring.yml"
        keys = lambda: yaml.safe_load(path.read_text())["services"]["redis-exporter"][  # noqa: E731
            "environment"]["REDIS_EXPORTER_CHECK_SINGLE_KEYS"]
        assert keys() == ""
        scaffold_service(slug="orders", title="Orders", prefix="svc-", project_root=proj, celery=True)
        scaffold_service(slug="billing", title="Billing", prefix="svc-", project_root=proj)
        assert keys() == "db0=orders,db0=billing"
        _remove_monitoring_queue_key(proj, "orders")
        assert keys() == "db0=billing"


# ─── 3. Alert rules ──────────────────────────────────────────────────────────

REQUIRED_RULES = {
    "stapel-container-down", "stapel-service-down", "stapel-container-restarting",
    "stapel-schema-behind", "stapel-schema-probe-blind",
    "stapel-disk-warning", "stapel-disk-critical", "stapel-inodes", "stapel-memory-low",
    "stapel-datastore-down", "stapel-db-connections", "stapel-queue-backlog",
    "stapel-5xx-ratio", "stapel-latency-p95",
    "stapel-backup-stale", "stapel-cert-expiry", "stapel-public-probe",
}


class TestAlertRules:
    def test_every_required_rule_is_present(self, rules):
        assert REQUIRED_RULES <= set(rules)

    def test_every_rule_has_a_window_a_threshold_and_a_summary(self, rules):
        for uid, rule in rules.items():
            assert re.fullmatch(r"\d+[smh]", rule["for"]), uid
            query, threshold = rule["data"]
            assert query["datasourceUid"] == "prometheus", uid
            assert threshold["datasourceUid"] == "__expr__", uid
            assert threshold["model"]["expression"] == query["refId"], uid
            assert rule["condition"] == threshold["refId"], uid
            assert rule["annotations"]["summary"], uid
            assert rule["labels"]["severity"] in {"critical", "warning"}, uid

    @pytest.mark.parametrize("uid,op,value", [
        ("stapel-disk-warning", "gt", 85), ("stapel-disk-critical", "gt", 95),
        ("stapel-memory-low", "lt", 10), ("stapel-db-connections", "gt", 80),
        ("stapel-5xx-ratio", "gt", 5), ("stapel-latency-p95", "gt", 1),
        ("stapel-backup-stale", "gt", 93600), ("stapel-cert-expiry", "lt", 14),
    ])
    def test_thresholds(self, rules, uid, op, value):
        ev = rules[uid]["data"][1]["model"]["conditions"][0]["evaluator"]
        assert (ev["type"], ev["params"]) == (op, [value])

    def test_rule_uids_are_unique_across_groups(self, generated):
        doc = yaml.safe_load((generated / "service-configs" / "grafana" / "provisioning"
                              / "alerting" / "rules.yaml").read_text())
        uids = [r["uid"] for g in doc["groups"] for r in g["rules"]]
        assert len(uids) == len(set(uids))


# ─── 4. Delivery ─────────────────────────────────────────────────────────────

def _run_entrypoint(generated, tmp_path, **env):
    tmp_path.mkdir(parents=True, exist_ok=True)
    dst = tmp_path / "dst"
    fake_run = tmp_path / "run.sh"
    fake_run.write_text('#!/bin/sh\necho "RUN $GF_PATHS_PROVISIONING"\n')
    fake_run.chmod(0o755)
    proc = subprocess.run(
        ["sh", str(generated / "service-configs" / "grafana" / "grafana-entrypoint.sh")],
        capture_output=True, text=True,
        env={"PATH": os.environ["PATH"],
             "STAPEL_PROVISIONING_SRC": str(generated / "service-configs" / "grafana" / "provisioning"),
             "STAPEL_PROVISIONING_DST": str(dst), "STAPEL_GRAFANA_RUN": str(fake_run), **env},
    )
    delivery = dst / "alerting" / "delivery.yaml"
    return proc, (yaml.safe_load(delivery.read_text()) if delivery.exists() else None)


class TestDelivery:
    def test_nothing_configured_starts_and_says_so_twice(self, generated, tmp_path):
        proc, doc = _run_entrypoint(generated, tmp_path)
        assert proc.returncode == 0, proc.stderr
        assert "ALERTS ARE NOT DELIVERED" in proc.stderr
        assert f"RUN {tmp_path / 'dst'}" in proc.stdout
        rule = doc["groups"][0]["rules"][0]
        assert rule["uid"] == "stapel-delivery-unconfigured"
        assert rule["data"][0]["model"]["expr"] == "vector(1)"
        assert "contactPoints" not in doc
        # a channel switched off since the last start does not linger
        assert doc["resetPolicies"] == [1]
        assert {c["uid"] for c in doc["deleteContactPoints"]} == {"stapel-telegram", "stapel-webhook"}
        # the static provisioning came along
        assert (tmp_path / "dst" / "alerting" / "rules.yaml").exists()
        assert (tmp_path / "dst" / "dashboards" / "stapel.yaml").exists()

    def test_telegram(self, generated, tmp_path):
        proc, doc = _run_entrypoint(generated, tmp_path, MONITORING_TELEGRAM_BOT_TOKEN="123:abc'x",
                                    MONITORING_TELEGRAM_CHAT_ID="-1001")
        assert proc.returncode == 0, proc.stderr
        (cp,) = doc["contactPoints"]
        (recv,) = cp["receivers"]
        assert recv["type"] == "telegram"
        assert recv["settings"] == {"bottoken": "123:abc'x", "chatid": "-1001"}
        assert doc["policies"][0]["receiver"] == cp["name"]
        assert {"orgId": 1, "uid": "stapel-webhook"} in doc["deleteContactPoints"]
        assert doc["deleteRules"] == [{"orgId": 1, "uid": "stapel-delivery-unconfigured"}]

    def test_webhook_and_both(self, generated, tmp_path):
        _, doc = _run_entrypoint(generated, tmp_path, MONITORING_WEBHOOK_URL="http://hook:9/x")
        (recv,) = doc["contactPoints"][0]["receivers"]
        assert recv["type"] == "webhook" and recv["settings"]["url"] == "http://hook:9/x"
        _, doc = _run_entrypoint(generated, tmp_path / "both", MONITORING_WEBHOOK_URL="http://h/x",
                                 MONITORING_TELEGRAM_BOT_TOKEN="t", MONITORING_TELEGRAM_CHAT_ID="c")
        assert {r["type"] for r in doc["contactPoints"][0]["receivers"]} == {"telegram", "webhook"}
        assert "deleteContactPoints" not in doc

    def test_half_a_telegram_pair_is_refused(self, generated, tmp_path):
        proc, _ = _run_entrypoint(generated, tmp_path, MONITORING_TELEGRAM_BOT_TOKEN="t")
        assert proc.returncode == 1
        assert "BOTH" in proc.stderr

    def test_grafana_runs_the_entrypoint_with_the_delivery_env(self, overlay):
        g = overlay["services"]["grafana"]
        assert g["entrypoint"] == ["/bin/sh", "/stapel/grafana-entrypoint.sh"]
        for name in ("MONITORING_TELEGRAM_BOT_TOKEN", "MONITORING_TELEGRAM_CHAT_ID",
                     "MONITORING_WEBHOOK_URL"):
            assert g["environment"][name] == "${%s:-}" % name

    def test_test_alert_command(self, generated):
        make = (generated / "Makefile").read_text()
        assert "monitoring-test-alert:" in make
        script = generated / "scripts" / "monitoring-test-alert.sh"
        assert subprocess.run(["sh", "-n", str(script)]).returncode == 0
        assert "/api/v1/provisioning/alert-rules" in script.read_text()


# ─── 5. Backups and logs ─────────────────────────────────────────────────────

class TestBackupSignal:
    def test_backup_script_writes_the_freshness_metric(self, generated, tmp_path):
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        # A docker that knows two answers: the database list and a dump.
        (bin_dir / "docker").write_text(
            '#!/bin/sh\ncase "$*" in\n'
            '  *"SELECT datname"*) printf "stapel_main\\nstapel_app\\n" ;;\n'
            '  *pg_dump*) printf "PGDMP-fake-dump" ;;\n'
            '  *) echo "unexpected docker $*" >&2; exit 9 ;;\nesac\n')
        (bin_dir / "docker").chmod(0o755)
        textfile = tmp_path / "textfile"
        backups = tmp_path / "backups"
        proc = subprocess.run(
            ["sh", "deploy/backup-db.sh", ".env"], cwd=generated, capture_output=True, text=True,
            env={**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
                 "BACKUP_DIR": str(backups), "NODE_EXPORTER_TEXTFILE_DIR": str(textfile)},
        )
        assert proc.returncode == 0, proc.stderr
        assert len(list(backups.glob("*.dump"))) == 2
        metric = (textfile / "stapel_backup.prom").read_text()
        ts = re.search(r"^stapel_backup_last_success_timestamp_seconds\{[^}]*\} (\d+)$", metric, re.M)
        assert ts and abs(int(ts.group(1)) - time.time()) < 120
        assert re.search(r"^stapel_backup_last_size_bytes\{[^}]*\} 30$", metric, re.M)
        assert not list(textfile.glob("*.prom.*")), "temp file left behind"

    def test_node_exporter_reads_the_same_directory(self, overlay):
        node = overlay["services"]["node-exporter"]
        assert "--collector.textfile.directory=/textfile" in node["command"]
        assert any(v.startswith("${NODE_EXPORTER_TEXTFILE_DIR:-/var/lib/node_exporter/textfile}:/textfile")
                   for v in node["volumes"])


def _compose_files(project):
    return sorted(p for p in project.glob("*.yml")
                  if "services" in (yaml.safe_load(p.read_text()) or {}))


def _assert_rotated(project):
    for path in _compose_files(project):
        doc = yaml.safe_load(path.read_text())
        for name, svc in doc["services"].items():
            if "extends" in svc:
                continue  # inherits the extended service's logging
            log = svc.get("logging")
            assert log, f"{path.name}: {name} has no logging block"
            assert log["driver"] == "json-file"
            assert log["options"] == {"max-size": "10m", "max-file": "5"}, (path.name, name)


class TestLogRotation:
    def test_every_service_in_every_compose_file_rotates(self, generated):
        _assert_rotated(generated)

    def test_also_microservices_with_celery_workers(self, tmp_path):
        proj = _create(tmp_path, "microservices", "micro")
        scaffold_service(slug="orders", title="Orders", prefix="svc-", project_root=proj, celery=True)
        _assert_rotated(proj)
        svc = yaml.safe_load((proj / "svc-orders.yml").read_text())["services"]
        assert {"svc-orders", "svc-orders-celery", "svc-orders-celery-beat"} <= set(svc)


# ─── 6. Dashboards and the metrics they read ─────────────────────────────────

_PROMQL_WORDS = {
    "by", "without", "on", "ignoring", "group_left", "group_right", "and", "or",
    "unless", "offset", "bool", "le", "inf", "nan",
}


def metric_names(expr: str) -> set[str]:
    """Metric names in a PromQL expression: identifiers outside label matchers
    and range selectors that are not functions, keywords or grouping labels."""
    expr = re.sub(r'"[^"]*"', '""', expr)
    expr = re.sub(r"\{[^}]*\}", "", expr)
    expr = re.sub(r"\[[^\]]*\]", "", expr)
    expr = re.sub(r"\b(by|without|on|ignoring)\s*\([^)]*\)", "", expr)
    names = set()
    for m in re.finditer(r"[A-Za-z_:][A-Za-z0-9_:]*", expr):
        word = m.group(0)
        rest = expr[m.end():].lstrip()
        if rest.startswith("(") or word.lower() in _PROMQL_WORDS:
            continue
        names.add(word)
    return names


SCRAPED = set().union(*mt.SCRAPED_METRICS.values())


def test_metric_name_extraction():
    assert metric_names('100 * sum by (job) (rate(a_total{status=~"5.."}[5m])) / b and c >= 10') \
        == {"a_total", "b", "c"}
    assert metric_names("histogram_quantile(0.95, sum by (job, le) (rate(x_bucket[5m])))") \
        == {"x_bucket"}


@pytest.fixture(scope="module")
def boards(generated):
    out = {}
    for path in sorted((generated / "service-configs" / "grafana" / "dashboards").glob("*.json")):
        out[path.stem] = json.loads(path.read_text())
    return out


class TestDashboards:
    def test_three_dashboards_provisioned(self, boards, generated):
        assert set(boards) == {"host", "containers", "service"}
        provider = yaml.safe_load((generated / "service-configs" / "grafana" / "provisioning"
                                   / "dashboards" / "stapel.yaml").read_text())
        assert provider["providers"][0]["options"]["path"] == "/var/lib/grafana-dashboards"
        overlay = yaml.safe_load((generated / "docker-compose.monitoring.yml").read_text())
        assert any(v.startswith("./service-configs/grafana/dashboards:/var/lib/grafana-dashboards")
                   for v in overlay["services"]["grafana"]["volumes"])

    def test_dashboards_are_well_formed(self, boards):
        uids = set()
        for name, b in boards.items():
            assert b["uid"] not in uids
            uids.add(b["uid"])
            ids = [p["id"] for p in b["panels"]]
            assert len(ids) == len(set(ids)), name
            for p in b["panels"]:
                assert p["datasource"]["uid"] == "prometheus", (name, p["title"])
                assert p["targets"], (name, p["title"])

    def test_dashboards_read_only_scraped_metrics(self, boards):
        for name, b in boards.items():
            for p in b["panels"]:
                for t in p["targets"]:
                    unknown = metric_names(t["expr"]) - SCRAPED
                    assert not unknown, (name, p["title"], unknown)

    def test_alert_rules_read_only_scraped_metrics(self, rules):
        for uid, rule in rules.items():
            unknown = metric_names(rule["data"][0]["model"]["expr"]) - SCRAPED
            assert not unknown, (uid, unknown)

    def test_service_dashboard_covers_requests_errors_latency_queue_db(self, boards):
        text = json.dumps(boards["service"])
        for metric in ("stapel_http_requests_total", "stapel_http_request_duration_seconds_bucket",
                       "redis_key_size", "pg_stat_database_numbackends"):
            assert metric in text


# ─── 7. The service side: request metrics and error tracking ────────────────

class TestServiceSide:
    def test_request_metrics_are_recorded(self, generated):
        base = (generated / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert ('MIDDLEWARE = ["stapel_core.observability.middleware.TraceContextMiddleware", '
                '*COMMON_MIDDLEWARE]') in base
        reqs = (generated / "svc-app" / "requirements.txt").read_text()
        assert "prometheus-client>=" in reqs

    def test_metrics_aggregate_across_gunicorn_workers(self, generated):
        svc = yaml.safe_load((generated / "svc-app.yml").read_text())["services"]["svc-app"]
        assert svc["environment"]["PROMETHEUS_MULTIPROC_DIR"] == "/tmp/prometheus-multiproc"
        assert "/tmp/prometheus-multiproc" in svc["tmpfs"]
        env = (generated / ".env.example").read_text()
        assert "-c python:stapel_core.observability.gunicorn" in env

    def test_error_tracking_is_off_unless_a_dsn_is_set(self, generated):
        base = (generated / "svc-app" / "config" / "settings" / "base.py").read_text()
        assert 'SENTRY_DSN = os.getenv("SENTRY_DSN", "").strip()' in base
        assert "if SENTRY_DSN:\n    import sentry_sdk" in base
        assert "SentryErrorReporter" in base and "NoopErrorReporter" in base
        assert "sentry-sdk>=" in (generated / "svc-app" / "requirements.txt").read_text()
        assert re.search(r"^SENTRY_DSN=$", (generated / ".env.example").read_text(), re.M)

    def test_production_warns_when_error_tracking_is_off(self, generated):
        prod = (generated / "svc-app" / "config" / "settings" / "prod.py").read_text()
        assert 'id="project.W001"' in prod
        assert "if SENTRY_DSN:\n        return []" in prod

    def test_prometheus_is_not_redirected_and_metrics_are_not_public(self, generated):
        prod = (generated / "svc-app" / "config" / "settings" / "prod.py").read_text()
        assert 'r"^app/api/metrics/"' in prod
        nginx = (generated / "service-configs" / "nginx" / "nginx.conf").read_text()
        block = nginx.index("location ~ ^(/[^/]+)?/api/metrics/?$")
        assert nginx.index("return 404;", block) < nginx.index("}", block)


# ─── 8. Docs, 9. deploy keeps the overlay ────────────────────────────────────

class TestOperationsDoc:
    def test_monitoring_section(self, generated):
        doc = (generated / "docs" / "operations.md").read_text()
        assert "## Monitoring" in doc
        assert "ssh -N -L 3001:127.0.0.1:3001" in doc
        assert "make monitoring-test-alert" in doc
        assert "make monitoring-up" in doc
        assert "https://x.dev/app/api/health/" in doc
        assert "cannot report its own death" in doc
        assert "Off-host copy is the operator's step" in doc
        for name, (mem, _, _) in mt._LIMITS.items():
            assert f"| {name} | {mem} |" in doc

    def test_every_alert_has_a_first_action(self, generated, rules):
        doc = (generated / "docs" / "operations.md").read_text()
        for rule in rules.values():
            assert f"| {rule['title']} " in doc or rule["title"] in doc, rule["title"]
        assert "Alert Delivery Not Configured" in doc


class TestDeployKeepsTheOverlay:
    def test_deploy_includes_the_overlay_when_enabled(self, generated, tmp_path):
        text = (generated / "deploy" / "deploy.sh").read_text()
        assert "MONITORING_ENABLED" in text
        assert '$COMPOSE_FILES up -d --remove-orphans' in text
        # The snippet itself, against both env values.
        start = text.index('COMPOSE_FILES="-f docker-compose.yml"')
        end = text.index("fi\n", start) + 3
        for value, want in (("true", True), ("false", False)):
            env = tmp_path / f".env.{value}"
            env.write_text(f"MONITORING_ENABLED={value}\n")
            out = subprocess.run(
                ["sh", "-c", f'ENV_FILE="{env}"\n{text[start:end]}\necho "FILES $COMPOSE_FILES"'],
                cwd=generated, capture_output=True, text=True,
            ).stdout
            assert ("docker-compose.monitoring.yml" in out) is want, out


# ─── Containers (opt-in) ─────────────────────────────────────────────────────

docker_tests = pytest.mark.skipif(
    os.environ.get("STAPEL_DOCKER_TESTS") != "1" or shutil.which("docker") is None,
    reason="container checks run with STAPEL_DOCKER_TESTS=1 (CI job monitoring-overlay)",
)


@docker_tests
def test_promtool_accepts_the_scrape_config(generated):
    proc = subprocess.run(
        ["docker", "run", "--rm", "--entrypoint", "promtool",
         "-v", f"{generated / 'service-configs' / 'prometheus'}:/cfg:ro",
         mt.IMAGES["prometheus"], "check", "config", "/cfg/prometheus.yml"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


@docker_tests
def test_grafana_boots_the_provisioning(generated):
    """Grafana alone, with the generated provisioning, entrypoint and
    dashboards: every rule, the not-configured rule and the three dashboards
    load (a provisioning error stops Grafana from starting at all)."""
    name = f"stapel-mon-test-{os.getpid()}"
    g = generated / "service-configs" / "grafana"
    subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1::3000",
         "--entrypoint", "/bin/sh",
         "-e", "GF_SECURITY_ADMIN_PASSWORD=test-pw",
         "-v", f"{g / 'provisioning'}:/etc/grafana/provisioning-src:ro",
         "-v", f"{g / 'dashboards'}:/var/lib/grafana-dashboards:ro",
         "-v", f"{g / 'grafana-entrypoint.sh'}:/stapel/grafana-entrypoint.sh:ro",
         mt.IMAGES["grafana"], "/stapel/grafana-entrypoint.sh"],
        check=True, capture_output=True,
    )
    try:
        port = subprocess.run(["docker", "port", name, "3000"], capture_output=True, text=True,
                              check=True).stdout.strip().rsplit(":", 1)[1]
        auth = "Basic " + b64encode(b"admin:test-pw").decode()

        def get(path):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                         headers={"Authorization": auth})
            with urllib.request.urlopen(req, timeout=5) as r:
                return json.loads(r.read())

        deadline = time.time() + 120
        while True:
            try:
                rules = get("/api/v1/provisioning/alert-rules")
                boards = get("/api/search?type=dash-db")
                if len(rules) >= len(REQUIRED_RULES) + 1 and len(boards) >= 3:
                    break
            except Exception:
                pass
            if time.time() > deadline:
                logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
                pytest.fail("grafana did not load the provisioning:\n" + logs.stderr[-4000:])
            time.sleep(2)
        uids = {r["uid"] for r in rules}
        assert REQUIRED_RULES | {"stapel-delivery-unconfigured"} <= uids
        assert {b["uid"] for b in boards} >= {"stapel-host", "stapel-containers", "stapel-service"}
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
