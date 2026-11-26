"""Monitoring foundation (Phase 1): schema safety rules, grants, live/demo separation, honest freshness, partitions, coverage matrix, routes. Rolled back (conftest.box)."""
import datetime as dt
import json

import psycopg
import pytest

from portal.app import auth, mon, mon_adapters, mon_collector


def _user(role="USER", name="U1"):
    return {"user_id": 0, "username": name, "role": role, "group": role}


def _asset(con, host="H1", typ="PHYSICAL_SERVER", origin="CONFIGURED"):
    return con.execute("INSERT INTO mon.asset (hostname, asset_type, origin, is_demo) VALUES (%s,%s,%s,%s) RETURNING asset_id", (host, typ, origin, origin == "DEMO")).fetchone()[0]


# ---------------------------------------------------------------- schema safety
def test_schema_can_be_applied_twice(box):
    for stmt in mon.DDL:
        box.execute(stmt)


def test_no_column_can_hold_a_secret_value(box):
    cols = {r[0] for r in box.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'mon' AND table_name = 'credential_ref'").fetchall()}
    assert cols == {"ref_name", "kind", "description", "created_by", "created_at"}


def test_credential_ref_names_are_restricted(box):
    for bad in ("x", "Has Space", "UPPER", "-lead"):
        with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
            box.execute("INSERT INTO mon.credential_ref (ref_name, kind, created_by) VALUES (%s,'OTHER','T')", (bad,))
    box.execute("INSERT INTO mon.credential_ref (ref_name, kind, created_by) VALUES ('snmp-pilot-juniper','SNMP_V2C_COMMUNITY','T')")


def test_targets_start_switched_off(box):
    a = _asset(box)
    box.execute("INSERT INTO mon.target (asset_id, adapter) VALUES (%s,'windows')", (a,))
    assert box.execute("SELECT enabled FROM mon.target WHERE asset_id = %s", (a,)).fetchone()[0] is False


def test_snmp_target_cannot_be_enabled_without_all_four_safeguards(box):
    a = _asset(box, "SW1", "NETWORK_DEVICE")
    full = {k: True for k in mon.SNMP_SAFEGUARDS}
    for missing in mon.SNMP_SAFEGUARDS:
        partial = {**full, missing: False}
        with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
            box.execute("INSERT INTO mon.target (asset_id, adapter, enabled, safeguards) VALUES (%s,'snmp',TRUE,%s::jsonb)", (a, json.dumps(partial)))
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.target (asset_id, adapter, enabled) VALUES (%s,'snmp',TRUE)", (a,))
    box.execute("INSERT INTO mon.target (asset_id, adapter, enabled, safeguards) VALUES (%s,'snmp',TRUE,%s::jsonb)", (a, json.dumps(full)))


def test_unknown_adapter_and_asset_type_rejected(box):
    a = _asset(box)
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.target (asset_id, adapter) VALUES (%s,'snmp_write')", (a,))
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('X','TOASTER','MANUAL')")


# ---------------------------------------------------------------- grants
def test_administrator_holds_everything_user_nothing(box):
    assert mon.effective_grants(_user("ADMIN", "A")) == set(mon.GRANTS)
    assert mon.effective_grants(_user()) == set()
    with pytest.raises(auth.AuthError) as e:
        mon.require(_user(), "view")
    assert e.value.status == 403


def test_grants_imply_view_but_not_more(box, monkeypatch):
    u = _user(name="MONU")
    for g, expect in (("ack", {"ack", "view"}), ("configure", {"configure", "view"}), ("audit", {"audit"}), ("admin", {"admin", "view", "ack", "configure", "scan", "export"})):
        box.execute("DELETE FROM mon.user_grant WHERE username = 'MONU'")
        box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('MONU',%s,'T')", (g,))
        assert mon.effective_grants(u) == expect
    box.execute("DELETE FROM mon.user_grant WHERE username = 'MONU'")
    box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('MONU','export','T')")
    assert mon.allowed(u, "view") and not mon.allowed(u, "audit") and not mon.allowed(u, "configure")


def test_set_grants_validates_and_replaces(box):
    who = (box.execute("SELECT username FROM portal_user WHERE active ORDER BY username LIMIT 1").fetchone() or [None])[0]
    if not who:
        pytest.skip("no portal user in this database")
    with pytest.raises(auth.AuthError):
        mon.set_grants(who, ["view", "root"], "T")
    with pytest.raises(auth.AuthError):
        mon.set_grants("NO_SUCH_USER_X", ["view"], "T")
    mon.set_grants(who, ["view", "ack"], "T")
    before, after = mon.set_grants(who, ["scan"], "T")
    assert before == ["ack", "view"] and after == ["scan"]
    assert box.execute("SELECT COUNT(*) FROM mon.user_grant WHERE username = %s", (who,)).fetchone()[0] == 1


# ---------------------------------------------------------------- live / demo
def test_demo_rows_are_flagged_and_never_mixed_with_live(box):
    live = _asset(box, "REAL-SRV-1")
    assert mon.mode() == "live"
    assert mon.status()["assets"]["total"] == box.execute("SELECT COUNT(*) FROM mon.asset WHERE NOT is_demo").fetchone()[0]
    mon.set_mode("demo", "T")
    mon.set_mode("demo", "T")                      # idempotent
    s = mon.status()
    assert s["mode"] == "demo" and s["assets"]["total"] == len(mon.DEMO_ASSETS) and s["assets"]["monitored"] == 5
    hosts = {r[0] for r in box.execute("SELECT hostname FROM mon.asset WHERE is_demo").fetchall()}
    assert hosts == {h for h, *_ in mon.DEMO_ASSETS} and all(h.startswith("DEMO-") for h in hosts)
    assert box.execute("SELECT is_demo FROM mon.asset WHERE asset_id = %s", (live,)).fetchone()[0] is False
    mon.set_mode("live", "T")
    assert mon.status()["mode"] == "live"
    with pytest.raises(auth.AuthError):
        mon.set_mode("both", "T")


def test_demo_flag_must_match_origin(box):
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.asset (hostname, asset_type, origin, is_demo) VALUES ('FAKE','HYPERVISOR','DEMO',FALSE)")
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.asset (hostname, asset_type, origin, is_demo) VALUES ('REAL','HYPERVISOR','MANUAL',TRUE)")


def test_monitored_count_counts_enabled_targets_only(box):
    a, b = _asset(box, "A"), _asset(box, "B")
    box.execute("INSERT INTO mon.target (asset_id, adapter, enabled) VALUES (%s,'windows',TRUE)", (a,))
    box.execute("INSERT INTO mon.target (asset_id, adapter, enabled) VALUES (%s,'windows',FALSE)", (b,))
    base = mon.status()["assets"]
    assert base["monitored"] >= 1
    box.execute("UPDATE mon.target SET enabled = TRUE WHERE asset_id = %s", (b,))
    assert mon.status()["assets"]["monitored"] == base["monitored"] + 1


# ---------------------------------------------------------------- honest freshness
def test_freshness_never_calls_silence_healthy():
    now = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.timezone.utc)
    assert mon.freshness(None, 30, now) == "unknown"
    assert mon.freshness(now - dt.timedelta(seconds=89), 30, now) == "ok"
    assert mon.freshness(now - dt.timedelta(seconds=91), 30, now) == "stale"


def test_collector_heartbeat_records_success_and_keeps_errors_visible(box, monkeypatch):
    monkeypatch.setenv("MON_COLLECTOR_ID", "test-collector")
    started = dt.datetime.now(dt.timezone.utc)
    mon_collector.heartbeat(box, started)
    row = box.execute("SELECT last_heartbeat_at, last_success_at, last_error FROM mon.collector WHERE collector_id = 'test-collector'").fetchone()
    assert row[0] and row[1] and row[2] is None
    mon_collector.heartbeat(box, started, error=RuntimeError("boom"))
    row = box.execute("SELECT last_heartbeat_at, last_success_at, last_error, last_error_at FROM mon.collector WHERE collector_id = 'test-collector'").fetchone()
    assert row[2] == "boom" and row[3] and row[1] <= row[0]
    mon_collector.heartbeat(box, started)             # success again: the last error stays on record until replaced
    assert box.execute("SELECT last_error FROM mon.collector WHERE collector_id = 'test-collector'").fetchone()[0] == "boom"
    assert any(c["collector_id"] == "test-collector" and c["freshness"] == "ok" for c in mon.collectors())


# ---------------------------------------------------------------- telemetry partitions
def test_sample_partitions_are_created_and_route_rows(box):
    day = dt.date(2031, 3, 1)
    mon.ensure_sample_partitions(box, day, 2)
    mon.ensure_sample_partitions(box, day, 2)         # repeatable
    a = _asset(box)
    ins = "INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,'cpu_utilisation',%s,1.5,'%%','ok','test',60)"
    box.execute(ins, (a, dt.datetime(2031, 3, 2, 10, 0, tzinfo=dt.timezone.utc)))
    assert box.execute("SELECT COUNT(*) FROM mon.sample_20310302").fetchone()[0] == 1
    with pytest.raises(psycopg.Error), box.transaction():
        box.execute(ins, (a, dt.datetime(2031, 3, 9, 10, 0, tzinfo=dt.timezone.utc)))      # no partition yet: refused, not lost silently


def test_sample_quality_is_restricted(box):
    mon.ensure_sample_partitions(box, dt.date(2031, 4, 1), 1)
    a = _asset(box)
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,'m','2031-04-01 01:00+00',0,'x','great','t',60)", (a,))


# ---------------------------------------------------------------- coverage matrix
def test_matrix_claims_nothing_is_available_yet():
    rows = mon_adapters.matrix()
    assert rows and all(r["status"] in ("planned", "simulated") for r in rows)
    assert all(r["unit"] and r["requires"] and r["method"] and r["delivered_in"] for r in rows)
    assert {r["adapter"] for r in rows} == set(mon_adapters.ADAPTERS) == set(mon.ADAPTER_NAMES)
    assert len({(r["adapter"], r["metric"]) for r in rows}) == len(rows)
    assert not any("SET" in r["method"].replace("never SET", "") for r in rows if r["adapter"] == "snmp")


# ---------------------------------------------------------------- HTTP
def test_routes_enforce_grants_and_audit_changes(box, monkeypatch):
    from starlette.testclient import TestClient
    from conftest import HDR, fake_user
    from portal.app.main import app
    c = TestClient(app)
    fake_user(monkeypatch, role="USER", username="NOGRANT")
    assert c.get("/api/mon/status").status_code == 403
    assert c.get("/api/mon/capabilities").status_code == 403
    assert c.get("/api/mon/grants").status_code == 403
    assert c.post("/api/mon/mode", json={"mode": "demo"}, headers=HDR).status_code == 403
    assert c.post("/api/mon/grants", json={"username": "X", "grants": ["admin"]}, headers=HDR).status_code == 403
    assert c.get("/api/mon/me").json()["grants"] == []
    box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('NOGRANT','view','T')")
    assert c.get("/api/mon/status").status_code == 200
    assert c.get("/api/mon/grants").status_code == 403           # view never lets a person hand out access

    fake_user(monkeypatch, role="ADMIN", username="ADM")
    r = c.get("/api/mon/capabilities").json()
    assert r["rows"] and all(x["status"] in ("planned", "simulated") for x in r["rows"])
    assert c.post("/api/mon/mode", json={"mode": "bogus"}, headers=HDR).status_code == 400
    assert c.post("/api/mon/mode", json={"mode": "demo"}, headers=HDR).json() == {"mode": "demo"}
    assert c.get("/api/mon/status").json()["mode"] == "demo"
    assert c.post("/api/mon/grants", json={"username": "NO_SUCH_USER_X", "grants": ["view"]}, headers=HDR).status_code == 404
    assert c.post("/api/mon/grants", json={"username": "ADM", "grants": "view"}, headers=HDR).status_code == 400
    assert box.execute("SELECT COUNT(*) FROM portal_activity WHERE action = 'MON_MODE_SET' AND username = 'ADM'").fetchone()[0] == 1
    c.post("/api/mon/mode", json={"mode": "live"}, headers=HDR)
