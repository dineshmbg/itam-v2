"""Infrastructure monitoring (Phase 1 foundation): the `mon` schema, who may do what, live-or-demo mode, and collector health.

Nothing here talks to a server or network device. Rules that are enforced in code, not just documented:
  - read-only by design: no function here can change a monitored system;
  - secrets are never stored: `credential_ref` holds a NAME only (the value lives in a Podman secret);
  - an SNMP target cannot be enabled until its four safeguards are confirmed (database CHECK);
  - demo rows are flagged and never mixed with live rows;
  - missing data is never shown as healthy: a collector with no recent heartbeat is Stale, one never heard from is Unknown.
Design: docs/monitoring-portal/05-architecture-design.md
"""
import datetime as dt
import json

from . import auth, db, mon_adapters

GRANTS = ("view", "ack", "configure", "scan", "admin", "export", "audit")
IMPLIES = {"admin": {"view", "ack", "configure", "scan", "export"}, "configure": {"view"}, "ack": {"view"}, "scan": {"view"}, "export": {"view"}}
ASSET_TYPES = ("PHYSICAL_SERVER", "VIRTUAL_MACHINE", "HYPERVISOR", "NETWORK_DEVICE", "STORAGE")
ADAPTER_NAMES = tuple(mon_adapters.ADAPTERS)
SNMP_SAFEGUARDS = ("community_unique", "readonly_view", "source_acl", "mgmt_isolated")
STALE_AFTER_BEATS = 3          # no heartbeat for this many intervals = Stale
MODE_KEY = "mon_mode"

_names = lambda xs: ", ".join(f"'{x}'" for x in xs)      # noqa: E731 - constants only, never user input

DDL = [
    "CREATE SCHEMA IF NOT EXISTS mon",
    f"""CREATE TABLE IF NOT EXISTS mon.user_grant (
          username TEXT NOT NULL, grant_name TEXT NOT NULL CHECK (grant_name IN ({_names(GRANTS)})),
          granted_by TEXT NOT NULL, granted_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (username, grant_name))""",
    """CREATE TABLE IF NOT EXISTS mon.site (
          site_id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL, notes TEXT, is_demo BOOLEAN NOT NULL DEFAULT FALSE, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          UNIQUE (name, is_demo))""",
    f"""CREATE TABLE IF NOT EXISTS mon.asset (
          asset_id BIGSERIAL PRIMARY KEY, hostname TEXT NOT NULL, fqdn TEXT, asset_type TEXT NOT NULL CHECK (asset_type IN ({_names(ASSET_TYPES)})),
          site_id BIGINT REFERENCES mon.site (site_id), mgmt_addr TEXT, vendor TEXT, model TEXT, serial TEXT, os_name TEXT, os_version TEXT,
          lifecycle TEXT NOT NULL DEFAULT 'ACTIVE', origin TEXT NOT NULL CHECK (origin IN ('DISCOVERED','CONFIGURED','MANUAL','DEMO')),
          is_demo BOOLEAN NOT NULL DEFAULT FALSE, itam_asset_key TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          CHECK (is_demo = (origin = 'DEMO')), UNIQUE (hostname, is_demo))""",
    # a NAME only. There is deliberately no column that could hold a secret value.
    """CREATE TABLE IF NOT EXISTS mon.credential_ref (
          ref_name TEXT PRIMARY KEY CHECK (ref_name ~ '^[a-z0-9][a-z0-9_.-]{2,63}$'),
          kind TEXT NOT NULL CHECK (kind IN ('SNMP_V2C_COMMUNITY','WINRM_ACCOUNT','SMTP','OTHER')), description TEXT,
          created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    f"""CREATE TABLE IF NOT EXISTS mon.target (
          target_id BIGSERIAL PRIMARY KEY, asset_id BIGINT NOT NULL REFERENCES mon.asset (asset_id),
          adapter TEXT NOT NULL CHECK (adapter IN ({_names(ADAPTER_NAMES)})), interval_s INTEGER NOT NULL DEFAULT 300 CHECK (interval_s >= 10),
          enabled BOOLEAN NOT NULL DEFAULT FALSE,
          credential_ref TEXT REFERENCES mon.credential_ref (ref_name), safeguards JSONB NOT NULL DEFAULT '{{}}'::jsonb, notes TEXT,
          UNIQUE (asset_id, adapter))""",
    # named and re-applied on every setup, so it can never be silently missing: SNMP cannot be switched on until all four safeguards are confirmed
    "ALTER TABLE mon.target DROP CONSTRAINT IF EXISTS target_snmp_safeguards",
    f"""ALTER TABLE mon.target ADD CONSTRAINT target_snmp_safeguards
          CHECK (adapter <> 'snmp' OR NOT enabled OR safeguards @> '{json.dumps({k: True for k in SNMP_SAFEGUARDS})}'::jsonb)""",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS options JSONB NOT NULL DEFAULT '{}'::jsonb",
    # a site can be one of the asset register's location codes; an asset can be linked to its register record (at most one monitored asset per record)
    "ALTER TABLE mon.site ADD COLUMN IF NOT EXISTS location_code TEXT",
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_mon_site_location ON mon.site (location_code) WHERE location_code IS NOT NULL AND NOT is_demo",
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_mon_asset_itam ON mon.asset (itam_asset_key) WHERE itam_asset_key IS NOT NULL AND NOT is_demo",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS last_poll_at TIMESTAMPTZ",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS last_ok_at TIMESTAMPTZ",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS last_error TEXT",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS consecutive_failures INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE mon.target ADD COLUMN IF NOT EXISTS state JSONB NOT NULL DEFAULT '{}'::jsonb",       # what the adapter needs to remember between polls (counter readings)
    # what the network says about itself: neighbours and address tables. Never overwritten with guesses; staleness is read from last_seen.
    """CREATE TABLE IF NOT EXISTS mon.evidence (
          asset_id BIGINT NOT NULL REFERENCES mon.asset (asset_id), kind TEXT NOT NULL CHECK (kind IN ('lldp','cdp','arp','mac')), key TEXT NOT NULL,
          local_if TEXT, remote TEXT, detail JSONB NOT NULL DEFAULT '{}'::jsonb, source TEXT NOT NULL, first_seen TIMESTAMPTZ NOT NULL, last_seen TIMESTAMPTZ NOT NULL,
          PRIMARY KEY (asset_id, kind, key))""",
    # what a source told us about an asset, kept per source so sources never overwrite each other (provenance)
    """CREATE TABLE IF NOT EXISTS mon.asset_fact (
          asset_id BIGINT NOT NULL REFERENCES mon.asset (asset_id), key TEXT NOT NULL, value TEXT, source TEXT NOT NULL,
          observed_at TIMESTAMPTZ NOT NULL, PRIMARY KEY (asset_id, key, source))""",
    """CREATE TABLE IF NOT EXISTS mon.collector (
          collector_id TEXT PRIMARY KEY, name TEXT NOT NULL, version TEXT, host TEXT, started_at TIMESTAMPTZ,
          last_heartbeat_at TIMESTAMPTZ, last_success_at TIMESTAMPTZ, last_error TEXT, last_error_at TIMESTAMPTZ,
          interval_s INTEGER NOT NULL DEFAULT 30 CHECK (interval_s >= 5))""",
    # one row per (asset, metric, time); a partition per day so old data can be dropped cheaply (the collector creates the next days)
    """CREATE TABLE IF NOT EXISTS mon.sample (
          asset_id BIGINT NOT NULL, metric TEXT NOT NULL, ts TIMESTAMPTZ NOT NULL, value DOUBLE PRECISION, unit TEXT NOT NULL,
          quality TEXT NOT NULL CHECK (quality IN ('ok','partial','failed','unsupported','denied')), source TEXT NOT NULL, interval_s INTEGER NOT NULL,
          PRIMARY KEY (asset_id, metric, ts)) PARTITION BY RANGE (ts)""",
    # Made by the owner (SECURITY DEFINER) so the collector's own role can call it without being allowed to create anything itself.
    """CREATE OR REPLACE FUNCTION mon.ensure_sample_partitions(p_start date, p_days integer) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, mon AS $$
       DECLARE d date;
       BEGIN
         IF p_days < 1 OR p_days > 60 THEN RAISE EXCEPTION 'p_days must be between 1 and 60'; END IF;
         FOR i IN 0 .. p_days - 1 LOOP
           d := p_start + i;
           EXECUTE format('CREATE TABLE IF NOT EXISTS mon.%I PARTITION OF mon.sample FOR VALUES FROM (%L) TO (%L)', 'sample_' || to_char(d, 'YYYYMMDD'), d, d + 1);
         END LOOP;
       END $$""",
    "REVOKE ALL ON FUNCTION mon.ensure_sample_partitions(date, integer) FROM PUBLIC",
    """CREATE TABLE IF NOT EXISTS mon.kpi_registry (
          kpi_id TEXT PRIMARY KEY, label TEXT NOT NULL, definition TEXT NOT NULL, unit TEXT NOT NULL, time_window TEXT NOT NULL, aggregation TEXT NOT NULL, denominator TEXT NOT NULL)""",
    """INSERT INTO mon.kpi_registry VALUES
          ('assets_total','Assets in inventory','Assets recorded in the inventory for the current mode (live or demo). Retired assets are included.','count','right now','count','none'),
          ('assets_monitored','Assets with monitoring switched on','Assets that have at least one enabled monitoring target.','count','right now','count of distinct assets','assets_total')
          ON CONFLICT (kpi_id) DO NOTHING""",
]

DEMO_SITE = "DEMO SITE"
DEMO_ASSETS = [          # clearly fake: DEMO- host names, documentation-range addresses (RFC 5737), origin DEMO
    ("DEMO-HV-01", "HYPERVISOR", "192.0.2.11", "Windows Server 2022"), ("DEMO-VM-APP", "VIRTUAL_MACHINE", "192.0.2.21", "Windows Server 2019"),
    ("DEMO-SRV-DB", "PHYSICAL_SERVER", "192.0.2.12", "Windows Server 2016"), ("DEMO-SW-CORE", "NETWORK_DEVICE", "192.0.2.2", "Junos (example)"),
    ("DEMO-SRV-OLD", "PHYSICAL_SERVER", "192.0.2.13", "Windows Server 2012 R2"),
]
WINDOWS_TYPES = ("PHYSICAL_SERVER", "VIRTUAL_MACHINE", "HYPERVISOR")


# ---------------------------------------------------------------- who may do what
def direct_grants(user):
    return {r["grant_name"] for r in db.query("SELECT grant_name FROM mon.user_grant WHERE username = %s", [user["username"]])}


def effective_grants(user):
    if auth.is_full_admin(user):
        return set(GRANTS)
    got = direct_grants(user)
    for g in list(got):
        got |= IMPLIES.get(g, set())
    return got


def allowed(user, grant, have=None):
    if grant not in GRANTS:
        raise ValueError(f"unknown grant {grant!r}")
    return grant in (effective_grants(user) if have is None else have)


def require(user, grant):
    if not allowed(user, grant):
        raise auth.AuthError("You do not have access to this part of Monitoring.", 403)


def set_grants(username, grants, by):
    """Replace one person's grants. Returns (before, after)."""
    bad = sorted(set(grants) - set(GRANTS))
    if bad:
        raise auth.AuthError(f"Unknown access: {', '.join(bad)}.", 400)
    if not db.one("SELECT 1 FROM portal_user WHERE username = %s", [username]):
        raise auth.AuthError("No such user.", 404)
    before = sorted(r["grant_name"] for r in db.query("SELECT grant_name FROM mon.user_grant WHERE username = %s", [username]))
    after = sorted(set(grants))
    with db.write() as con:
        con.execute("DELETE FROM mon.user_grant WHERE username = %s", (username,))
        for g in after:
            con.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES (%s,%s,%s)", (username, g, by))
    return before, after


def grants_overview():
    """Every active person and what Monitoring access they have been given (for the administrator's page)."""
    people = db.query("SELECT username, display_name, role FROM portal_user WHERE active ORDER BY username")
    given = {}
    for r in db.query("SELECT username, grant_name FROM mon.user_grant ORDER BY grant_name"):
        given.setdefault(r["username"], []).append(r["grant_name"])
    return [{"username": p["username"], "display_name": p["display_name"], "role": p["role"], "grants": given.get(p["username"], [])} for p in people]


# ---------------------------------------------------------------- live or demo
def mode():
    r = db.one("SELECT value FROM portal_setting WHERE key = %s", [MODE_KEY])
    return "demo" if r and r["value"].get("mode") == "demo" else "live"


def set_mode(new, by):
    if new not in ("live", "demo"):
        raise auth.AuthError("Choose live or demo.", 400)
    old = mode()
    with db.write() as con:
        con.execute("INSERT INTO portal_setting (key, value, updated_by) VALUES (%s,%s::jsonb,%s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now(), updated_by = EXCLUDED.updated_by",
                    (MODE_KEY, json.dumps({"mode": new}), by))
        if new == "demo":
            seed_demo(con)
    return old, new


def seed_demo(con):
    """Four obviously fake assets, flagged is_demo. Safe to repeat. Never touches live rows."""
    con.execute("INSERT INTO mon.site (name, notes, is_demo) VALUES (%s,%s,TRUE) ON CONFLICT DO NOTHING", (DEMO_SITE, "Fictional - demo mode only"))
    sid = con.execute("SELECT site_id FROM mon.site WHERE name = %s AND is_demo", (DEMO_SITE,)).fetchone()[0]
    for host, typ, addr, os_name in DEMO_ASSETS:
        con.execute("INSERT INTO mon.asset (hostname, asset_type, site_id, mgmt_addr, os_name, origin, is_demo) VALUES (%s,%s,%s,%s,%s,'DEMO',TRUE) ON CONFLICT DO NOTHING",
                    (host, typ, sid, addr, os_name))
    # simulated polling for the demo Windows hosts (the collector gives demo assets the simulator and nothing else)
    con.execute("""INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, options)
                   SELECT asset_id, 'windows', 60, TRUE, '{"services": ["W32Time", "EventLog"]}'::jsonb FROM mon.asset
                   WHERE is_demo AND asset_type = ANY(%s) ON CONFLICT (asset_id, adapter) DO NOTHING""", (list(WINDOWS_TYPES),))
    con.execute("""INSERT INTO mon.target (asset_id, adapter, interval_s, enabled) SELECT asset_id, 'hyperv', 60, TRUE FROM mon.asset
                   WHERE is_demo AND asset_type = 'HYPERVISOR' ON CONFLICT (asset_id, adapter) DO NOTHING""")
    # the demo switch is "simulated-safe": its four safeguards are marked confirmed only because nothing real is ever contacted for a demo asset
    con.execute("""INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, safeguards) SELECT asset_id, 'snmp', 60, TRUE, %s::jsonb FROM mon.asset
                   WHERE is_demo AND asset_type = 'NETWORK_DEVICE' ON CONFLICT (asset_id, adapter) DO NOTHING""", (json.dumps({k: True for k in SNMP_SAFEGUARDS}),))
    from . import mon_transport
    for host, (_, ports) in mon_transport.REACH.items():       # reachability checks for every demo asset, on the ports its simulated profile has
        con.execute("""INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, options) SELECT asset_id, 'icmp_tcp', 60, TRUE, %s::jsonb FROM mon.asset
                       WHERE is_demo AND hostname = %s ON CONFLICT (asset_id, adapter) DO NOTHING""", (json.dumps({"icmp": True, "tcp_ports": sorted(ports)}), host))
    from . import mon_scan      # late import: mon_scan needs mon
    mon_scan.seed_demo(con)


# ---------------------------------------------------------------- collector health
def freshness(last_heartbeat, interval_s, now=None):
    """'unknown' = never heard from, 'stale' = silent for more than STALE_AFTER_BEATS intervals, else 'ok'. Never treats silence as healthy."""
    if last_heartbeat is None:
        return "unknown"
    now = now or dt.datetime.now(dt.timezone.utc)
    return "ok" if (now - last_heartbeat).total_seconds() <= STALE_AFTER_BEATS * interval_s else "stale"


def collectors():
    out = []
    for c in db.query("SELECT * FROM mon.collector ORDER BY name"):
        out.append({**c, "freshness": freshness(c["last_heartbeat_at"], c["interval_s"])})
    return out


def status():
    m = mode()
    demo = m == "demo"
    by_type = {r["asset_type"]: r["n"] for r in db.query("SELECT asset_type, COUNT(*) n FROM mon.asset WHERE is_demo = %s GROUP BY 1", [demo])}
    monitored = db.one("SELECT COUNT(DISTINCT t.asset_id) n FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE t.enabled AND a.is_demo = %s", [demo])["n"]
    cols = collectors()
    return {"mode": m, "assets": {"total": sum(by_type.values()), "by_type": by_type, "monitored": monitored},
            "collectors": cols, "collectors_ok": sum(1 for c in cols if c["freshness"] == "ok"),
            "kpis": db.query("SELECT * FROM mon.kpi_registry ORDER BY kpi_id")}


def capabilities():
    return mon_adapters.matrix()


# ---------------------------------------------------------------- telemetry partitions
def ensure_sample_partitions(con, start, days):
    """Create one table per day (start .. start+days-1) if missing. The collector calls this daily so tomorrow's samples always have somewhere to go."""
    con.execute("SELECT mon.ensure_sample_partitions(%s, %s)", (start, days))


# ---------------------------------------------------------------- assets and what we know about them
def metric_key(metric, instance=""):
    """One text column holds 'metric' or 'metric@instance' (e.g. disk_free@C:), so a volume or service is part of the series name, never free-form labels."""
    return f"{metric}@{instance}" if instance else metric


def data_state(enabled, last_sample_at, interval_s, now=None):
    """What we can honestly say about an asset's data: unmonitored / unknown (switched on, nothing received) / stale / fresh. This is freshness, NOT health."""
    if not enabled:
        return "unmonitored"
    if last_sample_at is None:
        return "unknown"
    return "fresh" if freshness(last_sample_at, interval_s, now) == "ok" else "stale"


def assets(limit=100, offset=0):
    limit, offset = max(1, min(int(limit), 200)), max(0, int(offset))
    demo = mode() == "demo"
    rows = db.query(
        """SELECT a.asset_id, a.hostname, a.asset_type, a.os_name, a.lifecycle, a.origin, t.enabled, t.interval_s, t.last_poll_at, t.last_ok_at, t.last_error, t.consecutive_failures,
                  (SELECT max(s.ts) FROM mon.sample s WHERE s.asset_id = a.asset_id AND s.ts > now() - interval '1 day') AS last_sample_at
           FROM mon.asset a LEFT JOIN LATERAL (SELECT * FROM mon.target x WHERE x.asset_id = a.asset_id ORDER BY x.enabled DESC, x.consecutive_failures DESC, x.interval_s, x.target_id LIMIT 1) t ON TRUE
           WHERE a.is_demo = %s ORDER BY a.hostname LIMIT %s OFFSET %s""", [demo, limit, offset])
    for r in rows:
        r["data"] = data_state(r["enabled"], r["last_sample_at"], r["interval_s"] or 60)
    return {"mode": "demo" if demo else "live", "total": db.one("SELECT COUNT(*) n FROM mon.asset WHERE is_demo = %s", [demo])["n"], "limit": limit, "offset": offset, "rows": rows,
            "note": "'Data' says whether numbers are arriving, not whether the asset is healthy. Problems are raised as alerts (see the Alerts page)."}


def asset_detail(asset_id):
    demo = mode() == "demo"
    a = db.one("SELECT * FROM mon.asset WHERE asset_id = %s AND is_demo = %s", [int(asset_id), demo])
    if not a:
        raise auth.AuthError("No such asset in this mode.", 404)
    metrics = db.query(
        """SELECT DISTINCT ON (metric) metric, ts, value, unit, quality, source, interval_s FROM mon.sample
           WHERE asset_id = %s AND ts > now() - interval '1 day' ORDER BY metric, ts DESC""", [a["asset_id"]])
    for m in metrics:
        name, _, inst = m["metric"].partition("@")
        m.update(name=name, instance=inst, freshness=freshness(m["ts"], m["interval_s"]))
    return {"mode": "demo" if demo else "live", "asset": a, "metrics": metrics,
            "facts": db.query("SELECT key, value, source, observed_at FROM mon.asset_fact WHERE asset_id = %s ORDER BY key, source", [a["asset_id"]]),
            "targets": db.query("SELECT adapter, enabled, interval_s, last_poll_at, last_ok_at, last_error, consecutive_failures FROM mon.target WHERE asset_id = %s ORDER BY adapter", [a["asset_id"]]),
            "evidence": db.query("SELECT kind, local_if, remote, detail, source, first_seen, last_seen FROM mon.evidence WHERE asset_id = %s ORDER BY kind, local_if, remote LIMIT 300", [a["asset_id"]]),
            "evidence_counts": {r["kind"]: r["n"] for r in db.query("SELECT kind, COUNT(*) n FROM mon.evidence WHERE asset_id = %s GROUP BY kind", [a["asset_id"]])}}


def retention_note():
    r = db.one("SELECT keep_days, enabled FROM mon.retention WHERE key = 'samples'")
    return (f"Old measurements are removed after {r['keep_days']} days (switched on)." if r and r["enabled"]
            else "Old measurements are kept: the clean-up is switched off, so the data table only grows. An administrator can switch it on under Monitoring > Data retention.")


# ---------------------------------------------------------------- is monitoring itself working?
ENGINE_KEY, PULSE_KEY = "mon_engine", "mon_pulse_seen"
ENGINE_STALE_S = 300             # the alert engine runs about every 30 s; silent for 5 minutes = a problem
SILENCE_CHECK_STALE_S = 900      # an outside check that has not called for 15 minutes is not doing its job


def _setting(key):
    r = db.one("SELECT value FROM portal_setting WHERE key = %s", [key])
    return r["value"] if r else {}


def _put_setting(key, value, by):
    with db.write() as con:
        con.execute("INSERT INTO portal_setting (key, value, updated_by) VALUES (%s,%s::jsonb,%s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now(), updated_by = EXCLUDED.updated_by",
                    (key, json.dumps(value, default=str), by))


def record_engine(ok, evaluated, error, duration_ms, now=None):
    """The alert engine writes this every time it runs (also when it fails), so 'it stopped running' can be told apart from 'nothing to report'."""
    _put_setting(ENGINE_KEY, {"last_tick_at": (now or dt.datetime.now(dt.timezone.utc)).isoformat(), "ok": bool(ok), "evaluated": int(evaluated), "error": error, "duration_ms": int(duration_ms)}, "engine")


def engine_state(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    s = _setting(ENGINE_KEY)
    at = dt.datetime.fromisoformat(s["last_tick_at"]) if s.get("last_tick_at") else None
    return {"last_tick_at": at, "age_s": None if at is None else (now - at).total_seconds(), "ok": s.get("ok"), "error": s.get("error"), "evaluated": s.get("evaluated"), "duration_ms": s.get("duration_ms"),
            "rules_enabled": db.one("SELECT COUNT(*) n FROM mon.alert_rule WHERE enabled")["n"]}


def pulse(now=None):
    """What an independent outside check asks: is monitoring alive? Deliberately tiny and free of names or numbers about the estate.
    Raises if the database is unreachable (the route turns that into 503, which is also 'silent')."""
    now = now or dt.datetime.now(dt.timezone.utc)
    problems = []
    cols = collectors()
    eng = engine_state(now)
    if cols and not any(c["freshness"] == "ok" for c in cols):
        problems.append("No collector has reported recently.")
    if eng["rules_enabled"]:
        if eng["last_tick_at"] is None:
            problems.append("The alert engine has never run.")
        elif eng["age_s"] > ENGINE_STALE_S:
            problems.append(f"The alert engine has not run for {int(eng['age_s'] // 60)} minutes.")
        elif eng["ok"] is False:
            problems.append("The alert engine's last run failed.")
    return {"ok": not problems, "configured": bool(cols) or bool(eng["rules_enabled"]), "problems": problems, "checked_at": now.isoformat()}


def record_pulse_seen(ip, now=None):
    """Remember that an outside check called (at most once a minute), so the page can say whether the 'portal went silent' check is really in place."""
    now = now or dt.datetime.now(dt.timezone.utc)
    last = _setting(PULSE_KEY)
    if last.get("at") and (now - dt.datetime.fromisoformat(last["at"])).total_seconds() < 60:
        return False
    _put_setting(PULSE_KEY, {"at": now.isoformat(), "from": str(ip or "")[:64]}, "pulse")
    return True


def selfcheck(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    one = lambda sql, p=None: db.one(sql, p)           # noqa: E731
    seen = _setting(PULSE_KEY)
    seen_at = dt.datetime.fromisoformat(seen["at"]) if seen.get("at") else None
    silence = "never" if seen_at is None else "ok" if (now - seen_at).total_seconds() <= SILENCE_CHECK_STALE_S else "stale"
    q = one("""SELECT COUNT(*) FILTER (WHERE status = 'pending') pending, EXTRACT(EPOCH FROM (%s - MIN(created_at) FILTER (WHERE status = 'pending'))) oldest,
                      COUNT(*) FILTER (WHERE status = 'failed' AND created_at > %s - interval '1 day') failed, COUNT(*) FILTER (WHERE status = 'skipped' AND created_at > %s - interval '1 day') skipped
               FROM mon.notification WHERE channel = 'email'""", [now, now, now])
    t = one("""SELECT COUNT(*) enabled, COUNT(*) FILTER (WHERE consecutive_failures > 0) failing, COUNT(*) FILTER (WHERE last_poll_at IS NULL) never,
                      EXTRACT(EPOCH FROM (%s - MIN(last_ok_at))) oldest_ok FROM mon.target WHERE enabled""", [now])
    return {"collectors": collectors(), "engine": engine_state(now),
            "queue": {"email_pending": q["pending"], "oldest_pending_age_s": q["oldest"], "email_failed_24h": q["failed"], "email_skipped_24h": q["skipped"]},
            "targets": {"enabled": t["enabled"], "failing": t["failing"], "never_polled": t["never"], "oldest_success_age_s": t["oldest_ok"]},
            "data": {"samples_last_hour": one("SELECT COUNT(*) n FROM mon.sample WHERE ts > %s - interval '1 hour'", [now])["n"],
                     "partition_days_ahead": one("""SELECT COUNT(*) n FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid WHERE i.inhparent = 'mon.sample'::regclass AND c.relname ~ '^sample_[0-9]{8}$'
                                                    AND to_date(substr(c.relname, 8), 'YYYYMMDD') >= (%s AT TIME ZONE 'UTC')::date""", [now])["n"],
                     "mon_schema_bytes": int(one("SELECT COALESCE(SUM(pg_total_relation_size(c.oid)), 0) b FROM pg_class c WHERE c.relnamespace = 'mon'::regnamespace AND c.relkind = 'r'")["b"])},
            "silence_check": {"state": silence, "last_seen_at": seen_at, "from": seen.get("from")},
            "retention": retention_note()}
