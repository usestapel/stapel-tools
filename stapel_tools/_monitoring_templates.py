"""Monitoring the scaffold emits — the part that can say "wrong", not only
"absent".

Liveness rules answer "is it up". The failure this layer exists for is a
container that IS up, IS healthy, answers 200, and serves 500s because its
schema is behind its code. So the emitted rule set is four facts, not one:

  Container Down            reachability      (kept: an OOM kill does not
                                               crash-loop, and reachability
                                               is the only thing that sees it)
  Service Down              scrape liveness
  Container Restarting      crash loop, keyed on a MONOTONIC restart counter
                            rather than reachability - a reachability rule on
                            a container that restarts every minute crosses its
                            threshold in both directions and sends a fresh
                            notification per crossing, hundreds of messages
                            about one unchanged fact
  Schema Behind Code        correctness
  Schema Probe Cannot Answer  the OTHER fact - and it must not borrow the
                            sentence above it

noDataState
-----------
The default here is ``NoData``. "The metric source died" is not evidence of
health: with ``OK`` a board goes green the moment the exporter is killed, and
with ``Alerting`` the rule fires its own summary text for something it never
measured. Grafana's ``NoData`` raises a separate ``DatasourceNoData`` alert
with its own identity, which is the same discipline the two schema rules
follow - one fact, one sentence. A stand that is deliberately switched off is
then a ROUTING decision (a mute timing, a notification policy), not a reason
to teach every generated project that blindness looks like health.

One argued exception: ``Schema Behind Code`` keeps ``noDataState: OK``,
because its series is deliberately absent when the schema state could not be
determined - see the probe. There, absence is designed, and the gap it leaves
is closed by ``Schema Probe Cannot Answer``, whose series IS emitted
unconditionally. The same argument, and only it, gives ``OK`` to the rules
whose series is absent BY DESIGN when nothing is wrong: a request-ratio rule
filtered to "enough traffic", a queue key Redis deletes when the queue is
empty, a certificate the probe only reports when it got one. Each of those
has a sibling that does see the blindness (Service Down on the scrape, the
public-URL probe rule).

The one-VPS minimum
-------------------
Since the 0.93 overlay the layer also watches the box itself (node-exporter:
disk, inodes, memory, load), the data stores (postgres-exporter,
redis-exporter with the Celery queue keys), the request path (core's
``TraceContextMiddleware`` counters and latency histogram on every
``/api/metrics/``), the backups (a textfile metric ``deploy/backup-db.sh``
writes) and the certificate (blackbox probe of the public URL). It DELIVERS:
a contact point and policy rendered from env at Grafana start, and when no
channel is configured an always-firing "Alert Delivery Not Configured" rule
plus a log line - never silently undelivered. Nothing is published beyond
127.0.0.1.
"""

#: Every image the overlay runs, pinned by exact tag (workspace rule: base
#: images by dated or explicit tag, never a floating one). Bump here, run the
#: local end-to-end (docs/operations.md "Monitoring"), note it in CHANGELOG.
IMAGES = {
    "prometheus": "prom/prometheus:v3.17.0",
    "grafana": "grafana/grafana:13.3.3",
    # cAdvisor stays on the release the overlay shipped since 0.41: v0.55
    # registers its docker factory through containerd, unverified on the
    # hosts this runs on.
    "cadvisor": "gcr.io/cadvisor/cadvisor:v0.52.1",
    "node-exporter": "prom/node-exporter:v1.13.1",
    "postgres-exporter": "prometheuscommunity/postgres-exporter:v0.21.1",
    "redis-exporter": "oliver006/redis_exporter:v1.100.0",
    "blackbox-exporter": "prom/blackbox-exporter:v0.30.0",
}

#: The overlay's services, in start order: what `make monitoring-up` names so
#: it never (re)creates an application container.
MONITORING_SERVICES = list(IMAGES)

#: Metric names the overlay's scrape jobs produce, by source. The dashboards
#: and alert rules may reference these and nothing else (held by a test; the
#: local end-to-end in the CHANGELOG checked each one against a live stack).
SCRAPED_METRICS = {
    "node-exporter": {
        "node_cpu_seconds_total", "node_load1", "node_load5", "node_load15",
        "node_memory_MemAvailable_bytes", "node_memory_MemTotal_bytes",
        "node_memory_SwapTotal_bytes", "node_memory_SwapFree_bytes",
        "node_filesystem_avail_bytes", "node_filesystem_size_bytes",
        "node_filesystem_files_free", "node_filesystem_files",
        "node_disk_read_bytes_total", "node_disk_written_bytes_total",
        "node_network_receive_bytes_total", "node_network_transmit_bytes_total",
    },
    # deploy/backup-db.sh, through node-exporter's textfile collector.
    "backup-textfile": {
        "stapel_backup_last_success_timestamp_seconds", "stapel_backup_last_size_bytes",
    },
    "cadvisor": {
        "container_last_seen", "container_start_time_seconds",
        "container_cpu_usage_seconds_total", "container_memory_working_set_bytes",
        "container_network_receive_bytes_total", "container_network_transmit_bytes_total",
    },
    "postgres-exporter": {
        "pg_up", "pg_stat_database_numbackends", "pg_settings_max_connections",
        "pg_database_size_bytes",
    },
    "redis-exporter": {"redis_up", "redis_key_size", "redis_memory_used_bytes"},
    "blackbox-exporter": {"probe_success", "probe_ssl_earliest_cert_expiry"},
    # core's /api/metrics/ (stapel_core.django.monitoring.health + the
    # observability facade fed by TraceContextMiddleware) and the project's
    # schema probe.
    "service": {
        "stapel_http_requests_total", "stapel_http_request_duration_seconds_bucket",
        "stapel_schema_at_head", "stapel_schema_probe_ok",
    },
    "prometheus": {"up"},
}

PROMETHEUS_YML = """\
# Prometheus scrape config. `stapel-new-service` appends a job per service at
# the end of this file (and `stapel-remove-service` takes it out again).
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  # Container-level metrics (restart counters, last-seen) behind the
  # Container Down / Container Restarting rules.
  - job_name: 'cadvisor'
    static_configs:
      - targets: ['cadvisor:8080']

  # The host: disk, inodes, memory, CPU, load - and the textfile collector,
  # which carries deploy/backup-db.sh's freshness metric.
  - job_name: 'node'
    static_configs:
      - targets: ['node-exporter:9100']

  # Data store: PostgreSQL - up, connections vs max_connections, database sizes.
  - job_name: 'postgres'
    static_configs:
      - targets: ['postgres-exporter:9187']

  # Data store: Redis - up, memory, and the length of every service's default Celery
  # queue (REDIS_EXPORTER_CHECK_SINGLE_KEYS in docker-compose.monitoring.yml).
  - job_name: 'redis'
    static_configs:
      - targets: ['redis-exporter:9121']

  # The public URL, probed from inside the box: certificate expiry and "the
  # edge answers". NOT an uptime monitor - a dead host cannot report its own
  # death; see docs/operations.md "Monitoring" for the external probe.
  - job_name: 'public-url'
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets: ['{{PUBLIC_URL}}']
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter:9115

  # Stapel services: core's /api/metrics/ (request counters + latency
  # histogram, schema probe). One job per service, appended below.
"""


def render_prometheus_yml(public_url: str) -> str:
    """The scrape config with the project's public URL as the probe target."""
    url = (public_url or "http://localhost").rstrip("/") + "/"
    return PROMETHEUS_YML.replace("{{PUBLIC_URL}}", url)

GRAFANA_DATASOURCE_YAML = """\
apiVersion: 1

datasources:
  # uid is pinned: the alert rules reference `datasourceUid: prometheus`.
  - uid: prometheus
    name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false
"""

# Container selection is by compose LABEL, not by a list of names. A selector
# that does not name a container is silent about it forever, which reads
# exactly like healthy - and a hand-maintained name list acquires that gap the
# first time someone adds a service.
_CONTAINER_SELECTOR = (
    'container_label_com_docker_compose_project!="", '
    'container_label_com_docker_compose_service!~"prometheus|grafana|cadvisor|frontend-build"'
)

GRAFANA_ALERT_RULES_YAML = """\
# Grafana unified-alerting rules, provisioned as files.
#
# Delivery is rendered at Grafana start from env (MONITORING_TELEGRAM_* /
# MONITORING_WEBHOOK_URL, see service-configs/grafana/grafana-entrypoint.sh).
# With neither set, an always-firing "Alert Delivery Not Configured" rule is
# provisioned instead - a rule that fires into nothing is a rule that did not
# fire, so that state is itself on the board and in the log.
#
# noDataState is `NoData` unless the series is absent BY DESIGN (each such rule
# says why next to it), deliberately. "The metric
# source died" is not evidence of health: with `OK` the board turns green the
# moment the exporter is killed, and with `Alerting` the rule announces its own
# summary for something it never measured. `NoData` raises Grafana's separate
# DatasourceNoData alert, which carries its own identity - blindness and
# breakage stay two facts with two sentences. A stand that is deliberately
# switched off is a routing decision (mute timing / notification policy), not a
# reason to make blindness look like health.
apiVersion: 1

groups:
  - orgId: 1
    name: Container Health
    folder: Alerts
    interval: 1m
    rules:

      - uid: stapel-container-down
        title: Container Down
        condition: threshold
        data:
          - refId: last_seen_age
            queryType: ''
            relativeTimeRange:
              from: 300
              to: 0
            datasourceUid: prometheus
            model:
              # Selected by compose label rather than by name - see the note
              # in the generator. The monitoring containers are excluded: a
              # dead Prometheus cannot alert on its own absence, and pretending
              # otherwise here would be worse than the honest gap.
              # frontend-build is excluded because it is a one-shot writer that
              # is SUPPOSED to be gone.
              expr: >
                (time() - container_last_seen{%(selector)s})
              refId: last_seen_age
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: 300
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: last_seen_age
              conditions:
                - type: query
                  evaluator:
                    type: gt
                    params: [120]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        noDataState: NoData
        execErrState: Error
        for: 2m
        annotations:
          summary: "Container <code>{{ $labels.name }}</code> has been unreachable for 2+ minutes"
        labels:
          severity: critical
        isPaused: false

      - uid: stapel-service-down
        title: Service Down
        condition: threshold
        data:
          - refId: service_up
            queryType: ''
            relativeTimeRange:
              from: 120
              to: 0
            datasourceUid: prometheus
            model:
              expr: up{job!="prometheus"}
              refId: service_up
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: 120
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: service_up
              conditions:
                - type: query
                  evaluator:
                    type: lt
                    params: [1]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        noDataState: NoData
        execErrState: Error
        for: 2m
        annotations:
          summary: "Service <code>{{ $labels.job }}</code> is not responding to Prometheus scrapes"
        labels:
          severity: critical
        isPaused: false

      # A crash loop is a different fact from "unreachable", and keying it on
      # reachability is what turns one unchanged situation into hundreds of
      # notifications: a container that comes back every minute crosses the
      # threshold in both directions, and every crossing is a fresh firing
      # after a resolve (repeat_interval only suppresses repeats of an ONGOING
      # alert, so no grouping setting can help).
      #
      # container_start_time_seconds steps up on each restart of the same
      # container - compose restarts in place, so the series is stable - and
      # changes() over 15m only falls back to zero once the loop has actually
      # stopped. Monotone while the fault lasts: one message, not two hundred.
      #
      # ADDITIVE. Container Down stays: a container killed by the OOM reaper
      # does not restart-loop, and reachability is the only thing that sees it.
      - uid: stapel-container-restarting
        title: Container Restarting
        condition: threshold
        data:
          - refId: restarts
            queryType: ''
            relativeTimeRange:
              from: 900
              to: 0
            datasourceUid: prometheus
            model:
              expr: >
                changes(container_start_time_seconds{%(selector)s}[15m])
              refId: restarts
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: 900
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: restarts
              conditions:
                - type: query
                  evaluator:
                    type: gt
                    params: [3]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        noDataState: NoData
        execErrState: Error
        for: 5m
        annotations:
          summary: "Container <code>{{ $labels.name }}</code> is restarting repeatedly (crash loop, 4+ restarts in 15 minutes)"
        labels:
          severity: critical
        isPaused: false

  # Liveness is not correctness. Every rule above asks whether something is up.
  # The container that causes the expensive kind of outage is up, healthy,
  # answering 200, and serving 500s because its schema is missing a migration
  # its code requires. No liveness rule can catch that, because none of them
  # ask.
  - orgId: 1
    name: Service Correctness
    folder: Alerts
    interval: 1m
    rules:

      - uid: stapel-schema-behind
        title: Schema Behind Code
        condition: threshold
        data:
          - refId: schema_ok
            queryType: ''
            relativeTimeRange:
              from: 300
              to: 0
            datasourceUid: prometheus
            model:
              # Emitted by config/schema_health.py ONLY when the schema state
              # was actually determined. An unreachable database makes the
              # series STOP rather than drop to zero, so a database restart
              # cannot make this rule say "unapplied migration". Undetermined
              # has its own rule below, with its own sentence.
              expr: stapel_schema_at_head{}
              refId: schema_ok
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: 300
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: schema_ok
              conditions:
                - type: query
                  evaluator:
                    type: lt
                    params: [1]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        # The one rule that keeps OK, and the only one that has earned it:
        # absence of THIS series means "the state could not be determined",
        # which is a real and blameless condition, deliberately expressed by
        # not emitting the metric. The gap that leaves - a rule that can never
        # fire because its subject never appears - is closed by Schema Probe
        # Cannot Answer below, whose series IS emitted unconditionally.
        noDataState: OK
        execErrState: Error
        # Longer than the container rules: a rolling migration legitimately
        # leaves a process behind head for a short window. Ten minutes is not
        # a rolling migration, it is a failed one.
        for: 10m
        annotations:
          summary: "Service <code>{{ $labels.service }}</code> is serving on a schema behind its code - unapplied migration"
        labels:
          severity: critical
        isPaused: false

      # A different fact, and it must not borrow the sentence above. "I cannot
      # tell you whether the schema is at head" is not "the schema is behind";
      # conflating the two is exactly why the probe has three states. Long fuse
      # on purpose: a database restart blinds every probe in the fleet for a
      # minute or two and that is not worth a page. Thirty minutes of not being
      # able to answer is a stuck probe, a broken migration graph, or a
      # database that never came back.
      - uid: stapel-schema-probe-blind
        title: Schema Probe Cannot Answer
        condition: threshold
        data:
          - refId: probe_ok
            queryType: ''
            relativeTimeRange:
              from: 1800
              to: 0
            datasourceUid: prometheus
            model:
              # Emitted on every scrape whatever the outcome, so unlike
              # schema_at_head this series going missing means the exporter
              # itself is gone.
              expr: stapel_schema_probe_ok{}
              refId: probe_ok
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: 1800
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: probe_ok
              conditions:
                - type: query
                  evaluator:
                    type: lt
                    params: [1]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        noDataState: NoData
        execErrState: Error
        for: 30m
        annotations:
          summary: "Service <code>{{ $labels.service }}</code> has been unable to determine its schema state for 30 minutes - drift would not be detected"
        labels:
          severity: warning
        isPaused: false
""" % {"selector": _CONTAINER_SELECTOR}


# ─── The one-VPS rule groups ────────────────────────────────────────────────
# Same two-stage shape as the rules above (a Prometheus query, then a
# threshold expression over it), generated so every rule states its window,
# its `for:` and its noDataState in one place.

_FS = 'fstype!~"tmpfs|overlay|squashfs|nsfs|ramfs|fuse.lxcfs"'
# Prometheus' own scrapes of /api/metrics/ and the container healthcheck are
# requests too; left in, a silent service looks like a busy, healthy one.
_NOISE = 'route!~".*(api/metrics|api/health).*"'


def _threshold_rule(*, uid, title, ref, expr, op, value, window, for_, summary,
                    severity, no_data="NoData", comment=""):
    head = "".join(f"      # {ln}\n" if ln else "      #\n" for ln in comment.splitlines())
    return f"""{head}      - uid: {uid}
        title: {title}
        condition: threshold
        data:
          - refId: {ref}
            queryType: ''
            relativeTimeRange:
              from: {window}
              to: 0
            datasourceUid: prometheus
            model:
              expr: >
                {expr}
              refId: {ref}
              instant: true
          - refId: threshold
            queryType: ''
            relativeTimeRange:
              from: {window}
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: threshold
              expression: {ref}
              conditions:
                - type: query
                  evaluator:
                    type: {op}
                    params: [{value}]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [threshold]
        noDataState: {no_data}
        execErrState: Error
        for: {for_}
        annotations:
          summary: "{summary}"
        labels:
          severity: {severity}
        isPaused: false

"""


def _group(name, comment, rules):
    head = "".join(f"  # {ln}\n" if ln else "  #\n" for ln in comment.splitlines())
    return (f"\n{head}  - orgId: 1\n    name: {name}\n    folder: Alerts\n"
            f"    interval: 1m\n    rules:\n\n" + "".join(rules))


_HOST_GROUP = _group("Host Resources", (
    "The box itself (node-exporter). On one VPS a full disk or exhausted memory\n"
    "takes every service down at once, and no service-level rule says why."
), [
    _threshold_rule(
        uid="stapel-disk-warning", title="Disk Filling Up", ref="disk_used_pct",
        expr=f"100 * (1 - node_filesystem_avail_bytes{{{_FS}}} / node_filesystem_size_bytes{{{_FS}}})",
        op="gt", value=85, window=600, for_="10m", severity="warning",
        summary="Filesystem <code>{{ $labels.mountpoint }}</code> is more than 85% full",
        comment="Two thresholds, two facts: 85 % is a week of warning, 95 % is tonight."),
    _threshold_rule(
        uid="stapel-disk-critical", title="Disk Almost Full", ref="disk_used_pct",
        expr=f"100 * (1 - node_filesystem_avail_bytes{{{_FS}}} / node_filesystem_size_bytes{{{_FS}}})",
        op="gt", value=95, window=300, for_="5m", severity="critical",
        summary="Filesystem <code>{{ $labels.mountpoint }}</code> is more than 95% full - writes (database, uploads, logs) are about to fail"),
    _threshold_rule(
        uid="stapel-inodes", title="Inodes Running Out", ref="inodes_used_pct",
        expr=f"100 * (1 - node_filesystem_files_free{{{_FS}}} / node_filesystem_files{{{_FS}}})",
        op="gt", value=90, window=600, for_="10m", severity="warning",
        summary="Filesystem <code>{{ $labels.mountpoint }}</code> has used more than 90% of its inodes",
        comment="Many small files (thumbnails, sessions, docker layers) exhaust inodes\nwhile df still shows free bytes."),
    _threshold_rule(
        uid="stapel-memory-low", title="Memory Low", ref="mem_available_pct",
        expr="100 * node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes",
        op="lt", value=10, window=600, for_="10m", severity="critical",
        summary="Less than 10% of host memory is available - the OOM killer picks a container next"),
])

_DATA_GROUP = _group("Data Stores", (
    "PostgreSQL and Redis through their exporters. The exporters' own scrape\n"
    "liveness is Service Down; these rules are about the stores behind them."
), [
    _threshold_rule(
        uid="stapel-datastore-down", title="Data Store Down", ref="store_up",
        expr="pg_up or redis_up",
        op="lt", value=1, window=120, for_="2m", severity="critical",
        summary="<code>{{ $labels.job }}</code> is unreachable from its exporter"),
    _threshold_rule(
        uid="stapel-db-connections", title="Database Connections Near Max", ref="conn_pct",
        expr="100 * sum(pg_stat_database_numbackends) / max(pg_settings_max_connections)",
        op="gt", value=80, window=600, for_="10m", severity="warning",
        summary="PostgreSQL is using more than 80% of max_connections - new connections will be refused at 100%"),
    _threshold_rule(
        uid="stapel-queue-backlog", title="Task Queue Growing", ref="queue_growing",
        expr="(redis_key_size > 0) and (deriv(redis_key_size[10m]) > 0)",
        op="gt", value=50, window=600, for_="10m", severity="warning", no_data="OK",
        summary="Celery queue <code>{{ $labels.key }}</code> holds more than 50 tasks and has kept growing for 10 minutes - no worker, or workers too slow",
        comment=("noDataState OK, argued: Redis deletes an empty list, and the\n"
                 "expression is empty whenever the queue is not growing. A dead exporter\n"
                 "is Service Down on job redis.")),
])

_TRAFFIC_GROUP = _group("Service Traffic", (
    "Requests as core's TraceContextMiddleware counts them on every\n"
    "/api/metrics/ (stapel_http_requests_total, stapel_http_request_duration_seconds)."
), [
    _threshold_rule(
        uid="stapel-5xx-ratio", title="Server Errors", ref="error_pct",
        expr=(f"100 * sum by (job) (rate(stapel_http_requests_total{{status=~\"5..\",{_NOISE}}}[5m])) "
              f"/ sum by (job) (rate(stapel_http_requests_total{{{_NOISE}}}[5m])) "
              f"and sum by (job) (increase(stapel_http_requests_total{{{_NOISE}}}[5m])) >= 10"),
        op="gt", value=5, window=300, for_="5m", severity="critical", no_data="OK",
        summary="More than 5% of requests to <code>{{ $labels.job }}</code> answer 5xx",
        comment=("noDataState OK, argued: the expression is empty with no 5xx at all or\n"
                 "under 10 requests in 5 minutes (one error in two requests is not a\n"
                 "ratio). A service that stopped answering is Service Down.")),
    _threshold_rule(
        uid="stapel-latency-p95", title="Slow Responses", ref="p95_seconds",
        expr=(f"histogram_quantile(0.95, sum by (job, le) "
              f"(rate(stapel_http_request_duration_seconds_bucket{{{_NOISE}}}[5m])))"),
        op="gt", value=1, window=600, for_="10m", severity="warning", no_data="OK",
        summary="95th percentile latency of <code>{{ $labels.job }}</code> is above 1 second",
        comment="noDataState OK, argued: no traffic in the window means no quantile."),
])

_EDGE_GROUP = _group("Backups And Edge", (
    "Signals from outside the request path: the nightly backup and the public\n"
    "URL as the in-box probe sees it."
), [
    _threshold_rule(
        uid="stapel-backup-stale", title="Backup Stale", ref="backup_age_seconds",
        expr="time() - stapel_backup_last_success_timestamp_seconds",
        op="gt", value=93600, window=600, for_="10m", severity="critical",
        summary="The last successful database backup is older than 26 hours",
        comment=("Written by deploy/backup-db.sh into node-exporter's textfile\n"
                 "directory. NoData (the metric was never written) is its own alert on\n"
                 "purpose: a host where no backup ever reported is the worst case,\n"
                 "not a quiet one.")),
    _threshold_rule(
        uid="stapel-cert-expiry", title="Certificate Expiring", ref="cert_days_left",
        expr="(probe_ssl_earliest_cert_expiry - time()) / 86400",
        op="lt", value=14, window=3600, for_="1h", severity="warning", no_data="OK",
        summary="The TLS certificate of <code>{{ $labels.instance }}</code> expires in less than 14 days - renewal is not running",
        comment=("noDataState OK, argued: the probe reports a certificate only when it\n"
                 "got one (plain-HTTP site, or the probe failing - which is the next\n"
                 "rule's fact).")),
    _threshold_rule(
        uid="stapel-public-probe", title="Public URL Failing", ref="probe_ok",
        expr="probe_success",
        op="lt", value=1, window=300, for_="5m", severity="warning",
        summary="The public URL <code>{{ $labels.instance }}</code> does not answer 2xx from inside the host (DNS, TLS, nginx)"),
])

GRAFANA_ALERT_RULES_YAML = (
    GRAFANA_ALERT_RULES_YAML.rstrip("\n") + "\n"
    + _HOST_GROUP + _DATA_GROUP + _TRAFFIC_GROUP + _EDGE_GROUP
)

GRAFANA_DASHBOARDS_PROVIDER_YAML = """\
# Dashboards as code: every JSON file in service-configs/grafana/dashboards/
# is loaded into the "Stapel" folder. Edit the JSON, not the UI - a UI edit is
# lost on the next restart (allowUiUpdates: false says so in the UI too).
apiVersion: 1

providers:
  - name: stapel
    orgId: 1
    folder: Stapel
    type: file
    disableDeletion: true
    allowUiUpdates: false
    updateIntervalSeconds: 60
    options:
      path: /var/lib/grafana-dashboards
"""

#: Alert delivery, rendered from env every time Grafana starts. A provisioned
#: contact point cannot be conditional, and one with an empty Telegram token
#: fails provisioning and takes Grafana down with it - so the files are written
#: here, into a copy of the read-only provisioning tree, and the state "no
#: channel configured" is provisioned as an alert of its own.
GRAFANA_ENTRYPOINT_SH = r"""#!/bin/sh
# service-configs/grafana/grafana-entrypoint.sh - renders alert DELIVERY from
# env, then runs Grafana. Generated by stapel-create-project.
#
#   MONITORING_TELEGRAM_BOT_TOKEN + MONITORING_TELEGRAM_CHAT_ID   Telegram
#   MONITORING_WEBHOOK_URL                                        any webhook
#
# Either, both, or neither. Neither: Grafana still starts, this script prints
# ALERTS ARE NOT DELIVERED on every start, and the always-firing rule "Alert
# Delivery Not Configured" sits on the alert list. Half a Telegram pair is a
# refusal: it is a typo, not a choice.
set -eu

# Overridable only so the generator's tests can run this outside the image.
SRC="${STAPEL_PROVISIONING_SRC:-/etc/grafana/provisioning-src}"
DST="${STAPEL_PROVISIONING_DST:-/tmp/stapel-provisioning}"
rm -rf "$DST"
mkdir -p "$DST"
cp -R "$SRC"/. "$DST"/
# Every directory Grafana reads, present even when empty (a missing one is an
# error line on every start).
mkdir -p "$DST/alerting" "$DST/dashboards" "$DST/datasources" "$DST/plugins"

tg_token="${MONITORING_TELEGRAM_BOT_TOKEN:-}"
tg_chat="${MONITORING_TELEGRAM_CHAT_ID:-}"
hook="${MONITORING_WEBHOOK_URL:-}"

if { [ -n "$tg_token" ] && [ -z "$tg_chat" ]; } || { [ -z "$tg_token" ] && [ -n "$tg_chat" ]; }; then
    echo "grafana-entrypoint: set BOTH MONITORING_TELEGRAM_BOT_TOKEN and MONITORING_TELEGRAM_CHAT_ID, or neither" >&2
    exit 1
fi

# YAML single-quoted scalar: the only escape is '' for '.
q() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/''/g")"; }

out="$DST/alerting/delivery.yaml"
if [ -n "$tg_token" ] || [ -n "$hook" ]; then
    {
        echo "apiVersion: 1"
        echo "contactPoints:"
        echo "  - orgId: 1"
        echo "    name: stapel-alerts"
        echo "    receivers:"
        if [ -n "$tg_token" ]; then
            echo "      - uid: stapel-telegram"
            echo "        type: telegram"
            echo "        settings:"
            echo "          bottoken: $(q "$tg_token")"
            echo "          chatid: $(q "$tg_chat")"
        fi
        if [ -n "$hook" ]; then
            echo "      - uid: stapel-webhook"
            echo "        type: webhook"
            echo "        settings:"
            echo "          url: $(q "$hook")"
            echo "          httpMethod: POST"
        fi
        echo "policies:"
        echo "  - orgId: 1"
        echo "    receiver: stapel-alerts"
        echo "    group_by: ['grafana_folder', 'alertname']"
        echo "    group_wait: 30s"
        echo "    group_interval: 5m"
        echo "    repeat_interval: 4h"
        # A channel switched off since the last start leaves its integration
        # in Grafana's database; remove it, and the not-configured rule.
        if [ -z "$tg_token" ] || [ -z "$hook" ]; then
            echo "deleteContactPoints:"
            if [ -z "$tg_token" ]; then echo "  - orgId: 1"; echo "    uid: stapel-telegram"; fi
            if [ -z "$hook" ]; then echo "  - orgId: 1"; echo "    uid: stapel-webhook"; fi
        fi
        echo "deleteRules:"
        echo "  - orgId: 1"
        echo "    uid: stapel-delivery-unconfigured"
    } > "$out"
    channels=""
    if [ -n "$tg_token" ]; then channels="telegram"; fi
    if [ -n "$hook" ]; then channels="${channels:+$channels+}webhook"; fi
    echo "grafana-entrypoint: alerts are delivered via $channels"
else
    cat > "$out" <<'EOF'
apiVersion: 1
resetPolicies:
  - 1
deleteContactPoints:
  - orgId: 1
    uid: stapel-telegram
  - orgId: 1
    uid: stapel-webhook
groups:
  - orgId: 1
    name: Monitoring Self-Check
    folder: Alerts
    interval: 1m
    rules:
      - uid: stapel-delivery-unconfigured
        title: Alert Delivery Not Configured
        condition: always
        data:
          - refId: one
            queryType: ''
            relativeTimeRange:
              from: 60
              to: 0
            datasourceUid: prometheus
            model:
              expr: vector(1)
              refId: one
              instant: true
          - refId: always
            queryType: ''
            relativeTimeRange:
              from: 60
              to: 0
            datasourceUid: __expr__
            model:
              type: threshold
              refId: always
              expression: one
              conditions:
                - type: query
                  evaluator:
                    type: gt
                    params: [0]
                  operator:
                    type: and
                  reducer:
                    type: last
                  query:
                    params: [always]
        noDataState: Alerting
        execErrState: Alerting
        for: 0s
        annotations:
          summary: "Alerts are NOT delivered anywhere: set MONITORING_TELEGRAM_BOT_TOKEN + MONITORING_TELEGRAM_CHAT_ID or MONITORING_WEBHOOK_URL in the env file and recreate grafana"
        labels:
          severity: critical
        isPaused: false
EOF
    echo "grafana-entrypoint: ALERTS ARE NOT DELIVERED - no MONITORING_TELEGRAM_* or MONITORING_WEBHOOK_URL set; firing rules are visible only in this Grafana" >&2
fi

export GF_PATHS_PROVISIONING="$DST"
exec "${STAPEL_GRAFANA_RUN:-/run.sh}" "$@"
"""

# Every service in every generated compose file carries this (held by a test):
# docker's default json-file driver never rotates, and on one VPS the log of a
# chatty container is how the disk fills.
LOGGING_BLOCK = """\
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
"""

_LIMITS = {
    # service: (mem_limit, cpus, expected steady state on a pilot)
    # (measured after 5 minutes on a fresh project, 2026-12-17; see
    # docs/operations.md "Monitoring" -> Footprint)
    "prometheus": ("512m", "0.50", "60 MB measured fresh; grows with series x retention"),
    "grafana": ("512m", "0.50", "240 MB measured"),
    "cadvisor": ("256m", "0.30", "60-120 MB on a Linux host with the trimmed metric set"),
    "node-exporter": ("64m", "0.20", "18 MB measured"),
    "postgres-exporter": ("64m", "0.20", "14 MB measured"),
    "redis-exporter": ("64m", "0.20", "10 MB measured"),
    "blackbox-exporter": ("48m", "0.10", "10 MB measured"),
}


def _limits(name):
    mem, cpus, expected = _LIMITS[name]
    return (f"    # expected {expected}\n"
            f"    mem_limit: {mem}\n"
            f"    cpus: {cpus}\n")


MONITORING_COMPOSE_YML = """\
# Opt-in monitoring overlay: Prometheus + exporters + Grafana with
# provisioned alert rules, alert delivery and three dashboards.
#
#   make monitoring-up            (monolith), or
#   STAPEL_ENV_FILE=.env docker compose --env-file .env -f docker-compose.yml \\
#       -f docker-compose.monitoring.yml up -d {services}
#
# Keep it running across deploys: set MONITORING_ENABLED=true in the env file
# (deploy/deploy.sh then includes this file; without it `up --remove-orphans`
# removes these containers on the next deploy).
#
# ACCESS. Nothing here is reachable from outside the host. Grafana and
# Prometheus publish on 127.0.0.1 only; the exporters publish nothing. From
# your machine:
#
#   ssh -N -L 3001:127.0.0.1:3001 -L 9090:127.0.0.1:9090 <user>@<host>
#   open http://localhost:3001   (admin / GRAFANA_ADMIN_PASSWORD)
#
# The 127.0.0.1 prefix IS the guard: docker-published ports bypass ufw (they
# are DNATed before the INPUT chain), so "ufw allows 22/80/443" does not
# protect a port published on 0.0.0.0.
#
# REQUIRED in the env file: GRAFANA_ADMIN_PASSWORD (compose refuses to start
# without it) and POSTGRES_PASSWORD (postgres-exporter logs in with the
# project's own DB credentials). Optional: MONITORING_TELEGRAM_BOT_TOKEN +
# MONITORING_TELEGRAM_CHAT_ID and/or MONITORING_WEBHOOK_URL (alert delivery),
# GRAFANA_PORT, PROMETHEUS_PORT, NODE_EXPORTER_TEXTFILE_DIR.
#
# FOOTPRINT, sized for a 4 GB host: the limits below add up to ~1.5 GB and
# are ceilings, not reservations. Measured on a fresh project after five
# minutes: ~0.37 GB in total, plus cAdvisor's share on Linux (see
# docs/operations.md "Monitoring"). Prometheus keeps 15 days or 2 GB of
# samples, whichever is hit first.
services:

  prometheus:
    image: {prometheus}
    restart: unless-stopped
    ports:
      - "127.0.0.1:${{PROMETHEUS_PORT:-9090}}:9090"
    volumes:
      - ./service-configs/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.retention.time=15d'
      - '--storage.tsdb.retention.size=2GB'
{lim_prometheus}{logging}
  # Container-level metrics. The restart counter behind Container Restarting
  # comes from here, so losing cAdvisor loses BOTH container rules - which is
  # why their noDataState is NoData and not OK. Labels are trimmed to the two
  # compose labels the rules select on, and the per-CPU / per-process / TCP
  # families are off: cardinality is what makes cAdvisor heavy.
  cadvisor:
    image: {cadvisor}
    restart: unless-stopped
    privileged: true
    devices:
      - /dev/kmsg
    command:
      - '--docker_only=true'
      - '--housekeeping_interval=30s'
      - '--store_container_labels=false'
      - '--whitelisted_container_labels=com.docker.compose.project,com.docker.compose.service'
      - '--disable_metrics=advtcp,cpu_topology,cpuset,hugetlb,memory_numa,percpu,perf_event,process,referenced_memory,resctrl,sched,tcp,udp'
    volumes:
      - /:/rootfs:ro
      - /var/run:/var/run:ro
      - /sys:/sys:ro
      - /var/lib/docker/:/var/lib/docker:ro
{lim_cadvisor}{logging}
  # The host: disk, inodes, memory, CPU, load. The textfile directory is where
  # deploy/backup-db.sh writes stapel_backup_* - one host path both agree on
  # (NOT inside the project: release directories change on every deploy).
  node-exporter:
    image: {node_exporter}
    restart: unless-stopped
    pid: host
    command:
      - '--path.rootfs=/host'
      - '--collector.textfile.directory=/textfile'
      - '--collector.filesystem.mount-points-exclude=^/(dev|proc|sys|run|var/lib/docker/.+|var/lib/containers/.+)($$|/)'
    volumes:
      - /:/host:ro,rslave
      - ${{NODE_EXPORTER_TEXTFILE_DIR:-/var/lib/node_exporter/textfile}}:/textfile:ro
{lim_node_exporter}{logging}
  # PostgreSQL, with the project's own credentials (no new secret).
  postgres-exporter:
    image: {postgres_exporter}
    restart: unless-stopped
    environment:
      DATA_SOURCE_URI: "db:5432/postgres?sslmode=disable"
      DATA_SOURCE_USER: "${{POSTGRES_USER:-stapel}}"
      DATA_SOURCE_PASS: "${{POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in the env file}}"
{lim_postgres_exporter}{logging}
  # Redis, from the project's REDIS_URL. CHECK_SINGLE_KEYS is the Celery
  # queue depth: each service's default queue (CELERY_TASK_DEFAULT_QUEUE =
  # the service slug) is a Redis list of that name in the broker database.
  # stapel-new-service appends `db0=<slug>`; a broker on another Redis
  # database needs its own dbN= entry.
  redis-exporter:
    image: {redis_exporter}
    restart: unless-stopped
    environment:
      REDIS_ADDR: "${{REDIS_URL:-redis://redis:6379/0}}"
      REDIS_EXPORTER_CHECK_SINGLE_KEYS: ""
{lim_redis_exporter}{logging}
  # Probes the public URL (prometheus.yml job public-url): certificate expiry
  # and "the edge answers 2xx". The image's default http_2xx module is enough.
  blackbox-exporter:
    image: {blackbox_exporter}
    restart: unless-stopped
{lim_blackbox_exporter}{logging}
  grafana:
    image: {grafana}
    restart: unless-stopped
    depends_on:
      - prometheus
    ports:
      - "127.0.0.1:${{GRAFANA_PORT:-3001}}:3000"
    # Renders alert delivery from env, then execs the image's /run.sh.
    entrypoint: ["/bin/sh", "/stapel/grafana-entrypoint.sh"]
    environment:
      GF_SECURITY_ADMIN_USER: "admin"
      # Read on the FIRST start only (it seeds the database in grafana-data).
      # To change it later: docker compose ... exec grafana grafana cli admin
      # reset-admin-password '<new>'
      GF_SECURITY_ADMIN_PASSWORD: "${{GRAFANA_ADMIN_PASSWORD:?set GRAFANA_ADMIN_PASSWORD in the env file}}"
      GF_USERS_ALLOW_SIGN_UP: "false"
      GF_AUTH_ANONYMOUS_ENABLED: "false"
      GF_ANALYTICS_REPORTING_ENABLED: "false"
      GF_ANALYTICS_CHECK_FOR_UPDATES: "false"
      GF_SERVER_ROOT_URL: "http://localhost:${{GRAFANA_PORT:-3001}}/"
      MONITORING_TELEGRAM_BOT_TOKEN: "${{MONITORING_TELEGRAM_BOT_TOKEN:-}}"
      MONITORING_TELEGRAM_CHAT_ID: "${{MONITORING_TELEGRAM_CHAT_ID:-}}"
      MONITORING_WEBHOOK_URL: "${{MONITORING_WEBHOOK_URL:-}}"
    volumes:
      - ./service-configs/grafana/provisioning:/etc/grafana/provisioning-src:ro
      - ./service-configs/grafana/dashboards:/var/lib/grafana-dashboards:ro
      - ./service-configs/grafana/grafana-entrypoint.sh:/stapel/grafana-entrypoint.sh:ro
      - grafana-data:/var/lib/grafana
{lim_grafana}{logging}
volumes:
  prometheus-data:
  grafana-data:
""".format(
    services=" ".join(MONITORING_SERVICES),
    logging=LOGGING_BLOCK,
    **{k.replace("-", "_"): v for k, v in IMAGES.items()},
    **{f"lim_{k.replace('-', '_')}": _limits(k) for k in IMAGES},
)

MONITORING_TEST_ALERT_SH = r"""#!/bin/sh
# scripts/monitoring-test-alert.sh [env-file] - prove that an alert reaches
# the configured channel (Telegram / webhook), through the same path a real
# one takes: a rule fires, the notification policy routes it, the contact
# point sends it. Generated by stapel-create-project.
#
#   make monitoring-test-alert           (monolith)
#   sh scripts/monitoring-test-alert.sh .env
#
# It creates a temporary always-firing rule "Monitoring Test Alert" through
# Grafana's provisioning API, waits until Grafana's Alertmanager holds it
# (about one evaluation interval), waits out the policy's group_wait, and
# deletes the rule again - expect the message, then a "resolved" one.
# Talks to Grafana on 127.0.0.1:$GRAFANA_PORT: run it ON the host, or through
# the ssh tunnel with GRAFANA_URL=http://localhost:3001.
set -eu

ENV_FILE="${1:-.env}"
val() {
    [ -f "$ENV_FILE" ] || return 0
    grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- \
        | sed -e 's/^["'"'"']//' -e 's/["'"'"']$//'
}
port="${GRAFANA_PORT:-$(val GRAFANA_PORT)}"
url="${GRAFANA_URL:-http://127.0.0.1:${port:-3001}}"
password="${GRAFANA_ADMIN_PASSWORD:-$(val GRAFANA_ADMIN_PASSWORD)}"
if [ -z "$password" ]; then
    echo "monitoring-test-alert: GRAFANA_ADMIN_PASSWORD is not set (env file $ENV_FILE)" >&2
    exit 2
fi
if [ -z "$(val MONITORING_WEBHOOK_URL)$(val MONITORING_TELEGRAM_BOT_TOKEN)" ]; then
    echo "monitoring-test-alert: no MONITORING_WEBHOOK_URL / MONITORING_TELEGRAM_* in $ENV_FILE - alerts are NOT delivered; the test alert will only show in Grafana" >&2
fi

api() { curl -sS -u "admin:$password" -H 'Content-Type: application/json' "$@"; }

folder=$(api "$url/api/folders" | tr '{' '\n' | grep '"title":"Alerts"' \
    | sed -n 's/.*"uid":"\([^"]*\)".*/\1/p' | head -n 1)
if [ -z "$folder" ]; then
    echo "monitoring-test-alert: no 'Alerts' folder at $url - is the overlay up (make monitoring-up)?" >&2
    exit 1
fi

uid=stapel-test-alert
cleanup() { api -o /dev/null -X DELETE "$url/api/v1/provisioning/alert-rules/$uid" || true; }
cleanup
trap cleanup EXIT INT TERM

now=$(date -u +%Y-%m-%dT%H:%M:%SZ)
rule='{"uid":"'"$uid"'","title":"Monitoring Test Alert","folderUID":"'"$folder"'",
 "ruleGroup":"Monitoring Test","orgID":1,"condition":"always","for":"0s",
 "noDataState":"Alerting","execErrState":"Alerting","labels":{"severity":"info"},
 "annotations":{"summary":"Test alert from scripts/monitoring-test-alert.sh ('"$now"') - delivery works. A resolved message follows."},
 "data":[
  {"refId":"one","datasourceUid":"prometheus","relativeTimeRange":{"from":60,"to":0},
   "model":{"refId":"one","expr":"vector(1)","instant":true}},
  {"refId":"always","datasourceUid":"__expr__","relativeTimeRange":{"from":60,"to":0},
   "model":{"refId":"always","type":"threshold","expression":"one",
            "conditions":[{"evaluator":{"type":"gt","params":[0]}}]}}]}'
code=$(api -o /dev/stderr -w '%{http_code}' -X POST -H 'X-Disable-Provenance: true' \
    --data "$rule" "$url/api/v1/provisioning/alert-rules")
case "$code" in
    2*) ;;
    *) echo "monitoring-test-alert: Grafana refused the test rule ($code)" >&2; exit 1 ;;
esac
echo
echo "monitoring-test-alert: test rule created, waiting for it to fire (up to 3 minutes)..."

i=0
until api "$url/api/alertmanager/grafana/api/v2/alerts" | grep -q '"alertname":"Monitoring Test Alert"'; do
    i=$((i + 1))
    if [ "$i" -gt 36 ]; then
        echo "monitoring-test-alert: the rule did not fire within 3 minutes" >&2
        exit 1
    fi
    sleep 5
done
echo "monitoring-test-alert: firing - handed to the notification policy; waiting out group_wait..."
sleep 45
echo "monitoring-test-alert: done - check the channel now; the rule is removed and a resolved message follows"
"""

BACKUP_DB_SH = r"""#!/bin/sh
# deploy/backup-db.sh [env-file] - dump every project database, keep
# BACKUP_KEEP_DAYS days, and write the freshness metric the monitoring
# overlay alerts on ("Backup Stale", 26 h). Generated by stapel-create-project.
#
# Nightly, from the host's cron (one line, /etc/cron.d/<project>-backup):
#   30 3 * * * root cd /path/to/project && sh deploy/backup-db.sh .env >> /var/log/<project>-backup.log 2>&1
#
# Env (from the environment or the env file):
#   BACKUP_DIR                  default /var/backups/<compose project>
#   BACKUP_KEEP_DAYS            default 14
#   NODE_EXPORTER_TEXTFILE_DIR  default /var/lib/node_exporter/textfile -
#                               the same path docker-compose.monitoring.yml
#                               mounts into node-exporter
#
# The dumps stay ON THIS HOST. A backup on the disk it protects survives a
# bad migration, not a lost disk or a lost VPS: copying BACKUP_DIR off the
# host (object storage, another machine) is the operator's step - see
# docs/operations.md "Monitoring" -> Backups. Restore:
#   docker compose ... exec -T db pg_restore -U "$POSTGRES_USER" -d <db> --clean < <file>.dump
set -eu

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$(dirname "$SCRIPT_DIR")"

ENV_FILE="${1:-.env}"
export STAPEL_ENV_FILE="$ENV_FILE"
val() {
    [ -f "$ENV_FILE" ] || return 0
    grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | cut -d= -f2- \
        | sed -e 's/^["'"'"']//' -e 's/["'"'"']$//'
}
project="$(basename "$(pwd -P)")"
BACKUP_DIR="${BACKUP_DIR:-$(val BACKUP_DIR)}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/$project}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-$(val BACKUP_KEEP_DAYS)}"
KEEP_DAYS="${KEEP_DAYS:-14}"
TEXTFILE_DIR="${NODE_EXPORTER_TEXTFILE_DIR:-$(val NODE_EXPORTER_TEXTFILE_DIR)}"
TEXTFILE_DIR="${TEXTFILE_DIR:-/var/lib/node_exporter/textfile}"

compose() { docker compose --env-file "$ENV_FILE" -f docker-compose.yml "$@"; }

stamp=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$BACKUP_DIR"
dbs=$(compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d postgres -Atc "SELECT datname FROM pg_database WHERE NOT datistemplate AND datname <> '"'"'postgres'"'"'"')
if [ -z "$dbs" ]; then
    echo "backup-db: no databases found - nothing dumped, metric NOT updated" >&2
    exit 1
fi

total=0
for db in $dbs; do
    out="$BACKUP_DIR/$db-$stamp.dump"
    # -Fc: compressed, and pg_restore can pick single tables out of it.
    compose exec -T db sh -c "pg_dump -U \"\$POSTGRES_USER\" -Fc '$db'" > "$out.partial"
    mv "$out.partial" "$out"
    size=$(wc -c < "$out" | tr -d ' ')
    total=$((total + size))
    echo "backup-db: $db -> $out ($size bytes)"
done

find "$BACKUP_DIR" -name '*.dump' -type f -mtime +"$KEEP_DAYS" -delete

# Only a run that dumped every database gets here (set -e). Written to a temp
# file and renamed: node-exporter must never read half a file.
mkdir -p "$TEXTFILE_DIR"
tmp="$TEXTFILE_DIR/stapel_backup.prom.$$"
{
    echo "# HELP stapel_backup_last_success_timestamp_seconds Unix time of the last backup run that dumped every database."
    echo "# TYPE stapel_backup_last_success_timestamp_seconds gauge"
    echo "stapel_backup_last_success_timestamp_seconds{project=\"$project\"} $(date -u +%s)"
    echo "# HELP stapel_backup_last_size_bytes Total size of the dumps written by that run."
    echo "# TYPE stapel_backup_last_size_bytes gauge"
    echo "stapel_backup_last_size_bytes{project=\"$project\"} $total"
} > "$tmp"
chmod 0644 "$tmp"
mv "$tmp" "$TEXTFILE_DIR/stapel_backup.prom"
echo "backup-db: done, $total bytes, metric written to $TEXTFILE_DIR/stapel_backup.prom"
"""

#: Make targets appended to the monolith's root Makefile.
MONITORING_MAKEFILE_BLOCK = """
# --- Monitoring overlay (docs/operations.md "Monitoring") -------------------
# Runs against the PROD compose file and env (.env), like deploy/deploy.sh.
# Names only the monitoring services, so it never recreates the application.
MONITORING_ENV ?= .env
MONITORING_COMPOSE ?= STAPEL_ENV_FILE=$(MONITORING_ENV) docker compose --env-file $(MONITORING_ENV) -f docker-compose.yml -f docker-compose.monitoring.yml
MONITORING_SERVICES ?= {services}

.PHONY: monitoring-up monitoring-down monitoring-ps monitoring-test-alert
monitoring-up:
\t$(MONITORING_COMPOSE) up -d $(MONITORING_SERVICES)

monitoring-down:
\t$(MONITORING_COMPOSE) rm --stop --force $(MONITORING_SERVICES)

monitoring-ps:
\t$(MONITORING_COMPOSE) ps $(MONITORING_SERVICES)

monitoring-test-alert:
\tsh scripts/monitoring-test-alert.sh $(MONITORING_ENV)
""".format(services=" ".join(MONITORING_SERVICES))

#: The monitoring block of the env template (.env.example).
MONITORING_ENV_BLOCK = """
# ─── Monitoring overlay (docker-compose.monitoring.yml) ─────────────────────
# See docs/operations.md "Monitoring". true = deploy/deploy.sh keeps the
# overlay up (without it a deploy removes the monitoring containers).
MONITORING_ENABLED=false
# Required by the overlay; compose refuses to start it while empty.
GRAFANA_ADMIN_PASSWORD=
# Published on 127.0.0.1 only - reach them through an ssh tunnel.
GRAFANA_PORT=3001
PROMETHEUS_PORT=9090
# Alert delivery: Telegram (both values) and/or any webhook. Neither = alerts
# show only inside Grafana, and the "Alert Delivery Not Configured" alert fires.
MONITORING_TELEGRAM_BOT_TOKEN=
MONITORING_TELEGRAM_CHAT_ID=
MONITORING_WEBHOOK_URL=
# Where deploy/backup-db.sh writes its freshness metric and node-exporter
# reads it (a HOST path, outside the release directories).
NODE_EXPORTER_TEXTFILE_DIR=/var/lib/node_exporter/textfile

# ─── Error tracking (optional) ──────────────────────────────────────────────
# Any Sentry-compatible DSN (Sentry, GlitchTip). Empty = off; production
# settings then warn (project.W001) that exceptions go only to the log.
SENTRY_DSN=
SENTRY_ENVIRONMENT=production
"""

_OPERATIONS_MD = """\
# Operations

Generated by stapel-create-project. The project owns this file from here on:
edit it, extend it, keep it true.

## Monitoring

`docker-compose.monitoring.yml` is an opt-in overlay over the production
compose file: Prometheus, Grafana, cAdvisor (containers), node-exporter
(host), postgres-exporter, redis-exporter (including the Celery queue
depth) and blackbox-exporter (the public URL and its certificate). Grafana
ships provisioned alert rules, three dashboards (Host, Containers, Service)
and alert delivery to Telegram and/or a webhook.

### Start and stop

Set in the env file (`.env` on the host; the generated one already has a
random `GRAFANA_ADMIN_PASSWORD`):

| Variable | Meaning |
|---|---|
| `GRAFANA_ADMIN_PASSWORD` | Required. Grafana `admin` password, read on the first start only. |
| `MONITORING_ENABLED=true` | `deploy/deploy.sh` keeps the overlay up. Without it, the next deploy's `up --remove-orphans` removes the monitoring containers. |
| `MONITORING_TELEGRAM_BOT_TOKEN` + `MONITORING_TELEGRAM_CHAT_ID` | Telegram delivery (both or neither). |
| `MONITORING_WEBHOOK_URL` | Generic webhook delivery (POST, Grafana's JSON payload). |
| `GRAFANA_PORT` / `PROMETHEUS_PORT` | Ports on 127.0.0.1 (default 3001 / 9090). |
| `NODE_EXPORTER_TEXTFILE_DIR` | Host directory for the backup metric (default `/var/lib/node_exporter/textfile`). |
| `SENTRY_DSN` | Optional error tracking, see below. |

{start_stop}

### Access: ssh tunnel, nothing public

Grafana and Prometheus publish on **127.0.0.1 only**; the exporters publish
nothing. Docker-published ports bypass ufw, so the 127.0.0.1 binding is the
guard, not the firewall. From your machine:

```sh
ssh -N -L 3001:127.0.0.1:3001 -L 9090:127.0.0.1:9090 <user>@<host>
```

Then open http://localhost:3001 (Grafana) and http://localhost:9090/targets
(Prometheus: every target should be `UP`).

**First login:** user `admin`, password `GRAFANA_ADMIN_PASSWORD`. Sign-up and
anonymous access are off. The password is read only when Grafana's database
is created; to change it later:
`<compose> exec grafana grafana cli admin reset-admin-password '<new>'`.

### Alert delivery and the test alert

At every start Grafana's entrypoint renders a contact point and notification
policy from the env. With no channel configured Grafana still starts, logs
`ALERTS ARE NOT DELIVERED`, and the alert **Alert Delivery Not Configured**
fires until you configure one. After changing the env, recreate Grafana
(`{recreate}`).

Fire a test notification through the real policy:

```sh
{test_alert}
```

It should arrive within a minute and resolve by itself after 5 minutes.

### What each alert means and the first action

| Alert | Fires when | First action |
|---|---|---|
| Container Down | a project container not seen for 2 min | `<compose> ps -a`, `<compose> logs --tail=200 <service>`; OOM kill: `docker inspect <container> --format '{{{{.State.OOMKilled}}}}'` |
| Container Restarting | more than 3 restarts in 15 min | logs of the service; a boot error (env, migration) loops |
| Service Down | a scrape target answers nothing for 2 min | is the container up? `curl` its `/api/health/` from the host |
| Schema Behind Code | a service serves on unapplied migrations for 10 min | `<compose> exec <svc> python manage.py migrate` |
| Schema Probe Cannot Answer | the schema state was unknown for 30 min | database reachable? migration graph broken? |
| Disk Filling Up / Disk Almost Full | a filesystem above 85 % (10 min) / 95 % (5 min) | `df -h`, `docker system df`, old backups in `BACKUP_DIR`, `stapel-disk doctor` |
| Inodes Running Out | inodes above 90 % | `df -i`; find directories with many small files |
| Memory Low | under 10 % memory available for 10 min | Containers dashboard: who grew? restart it, then find the leak |
| Data Store Down | postgres or redis unreachable from its exporter | `<compose> ps db redis`, their logs, disk space |
| Database Connections Near Max | over 80 % of `max_connections` for 10 min | idle connections from workers? `SELECT * FROM pg_stat_activity` |
| Task Queue Growing | a Celery queue above 50 and growing for 10 min | is the worker running? (`stapel-new-service --celery` adds one); its logs |
| Server Errors | over 5 % of requests answer 5xx for 5 min (10+ requests) | service logs; error tracker; the Service dashboard's route panel |
| Slow Responses | p95 latency above 1 s for 10 min | Slowest routes panel; database load; CPU on the Host dashboard |
| Backup Stale | the last successful backup is older than 26 h (or none ever reported) | run `sh deploy/backup-db.sh .env` by hand, read its output; check the cron line |
| Certificate Expiring | the public certificate expires within 14 days | renewal (certbot timer/cron) is not running: renew and fix it |
| Public URL Failing | the public URL does not answer 2xx from inside the host for 5 min | DNS, certificate, host nginx, the compose `nginx` container |
| Alert Delivery Not Configured | no Telegram/webhook in the env | set one, recreate Grafana |

A rule in state **NoData** is its own fact: the metric it reads disappeared
(an exporter died, or a backup never ran). It is never shown as healthy.

### Backups

`deploy/backup-db.sh [env-file]` dumps every database (`pg_dump -Fc`), keeps
`BACKUP_KEEP_DAYS` days (14) in `BACKUP_DIR` (`/var/backups/<project>`) and
writes `stapel_backup_last_success_timestamp_seconds` /
`stapel_backup_last_size_bytes` into `NODE_EXPORTER_TEXTFILE_DIR`. Schedule
it nightly:

```sh
echo '30 3 * * * root cd /path/to/project && sh deploy/backup-db.sh .env >> /var/log/backup-db.log 2>&1' \\
  | sudo tee /etc/cron.d/project-backup
```

**Off-host copy is the operator's step.** The dumps sit on the disk they
protect: they survive a bad migration, not a lost disk or VPS. Copy
`BACKUP_DIR` elsewhere (object storage, another machine) on its own schedule,
and rehearse a restore into a scratch database now and then.

### Logs

Every container logs through docker's json-file driver with rotation: at most
5 files of 10 MB per container (set in every compose file). Read them with
`<compose> logs --tail=200 -f <service>`. There is no log aggregation in the
overlay; with one VPS this is the pilot's answer.

### Error tracking

Set `SENTRY_DSN` (any Sentry-compatible DSN: Sentry, GlitchTip) and redeploy:
the services initialise `sentry_sdk` and route core's error-reporter seam to
it. Empty means off; production settings then print the system-check warning
`project.W001` so the gap stays visible.

### External uptime probe (required)

**The box cannot report its own death.** Prometheus, Grafana and the alert
delivery run on the host they watch: if the VPS, its network or docker dies,
nothing here fires. Register an external HTTP check (UptimeRobot, Better
Stack, Healthchecks.io, any second machine) against the public health URL:

    {health_url}

expecting HTTP 200, every 1-5 minutes, alerting to the same channel.

### Footprint

Limits (ceilings, not reservations), sized for a 4 GB host:

| Container | mem_limit | cpus |
|---|---|---|
{footprint}

Measured on a freshly generated project after five minutes (2026-12-17,
these images): Grafana 240 MB, Prometheus 60 MB, node-exporter 18 MB,
postgres-exporter 14 MB, redis-exporter 10 MB, blackbox-exporter 10 MB -
about 0.37 GB, plus cAdvisor (21 MB there, but that host gave it no
containers to watch; expect 60-120 MB on a Linux VPS). CPU stayed under 5 %
of one core per container. Prometheus grows with retention: it keeps 15 days
or 2 GB of samples, whichever comes first.
"""


def render_operations_md(public_url: str = "", has_make: bool = True, health_path: str = "") -> str:
    """docs/operations.md with the "Monitoring" section."""
    compose = ("STAPEL_ENV_FILE=.env docker compose --env-file .env "
               "-f docker-compose.yml -f docker-compose.monitoring.yml")
    services = " ".join(MONITORING_SERVICES)
    if has_make:
        start_stop = (
            "```sh\n"
            "make monitoring-up           # start (only the monitoring services)\n"
            "make monitoring-ps           # status\n"
            "make monitoring-down         # stop and remove them (volumes kept)\n"
            "```\n\n"
            f"`<compose>` below stands for `{compose}`."
        )
        test_alert = "make monitoring-test-alert"
        recreate = "make monitoring-up"
    else:
        start_stop = (
            "```sh\n"
            f"{compose} up -d {services}\n"
            f"{compose} rm --stop --force {services}\n"
            "```\n\n"
            f"`<compose>` below stands for `{compose}`."
        )
        test_alert = "sh scripts/monitoring-test-alert.sh .env"
        recreate = "<compose> up -d grafana"
    base = (public_url or "https://<your-domain>").rstrip("/")
    footprint = "\n".join(f"| {name} | {mem} | {cpus} |" for name, (mem, cpus, _) in _LIMITS.items())
    return _OPERATIONS_MD.format(
        start_stop=start_stop, test_alert=test_alert, recreate=recreate,
        health_url=base + (health_path or "/<service-prefix>/api/health/   (any service's)"),
        footprint=footprint,
    )
