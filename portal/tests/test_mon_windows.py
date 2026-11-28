"""Monitoring Phase 2: the Windows adapter's read-only script, strict parser, simulator, polling and asset views. SYNTHETIC data only (no host is contacted).
Rolled back (conftest.box)."""
import datetime as dt

import pytest
from conftest import quiet_live_targets

from portal.app import auth, mon, mon_adapters, mon_collector, mon_transport, mon_windows

NOW = dt.datetime(2026, 11, 24, 12, 0, tzinfo=dt.timezone.utc)


def _asset(con, host, typ="PHYSICAL_SERVER"):
    return con.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES (%s,%s,'CONFIGURED') RETURNING asset_id", (host, typ)).fetchone()[0]


def _doc(**over):
    d = {"schema": 1, "collected_at": NOW.isoformat(), "os": {"caption": "Microsoft Windows Server 2019", "version": "10.0.17763", "last_boot": (NOW - dt.timedelta(days=2)).isoformat()},
         "cpu": {"load_pct": 12.5, "logical": 8}, "memory": {"total_bytes": 1000, "free_bytes": 400}, "disks": [{"mount": "C:", "size_bytes": 500, "free_bytes": 200}],
         "disk_latency_ms": 3.5, "services": [{"name": "W32Time", "state": "Running"}, {"name": "EventLog", "state": "Stopped"}], "pending_reboot": False}
    d.update(over)
    return d


def test_script_only_reads_and_names_are_validated():
    assert not mon_windows.CHANGING_VERB.search(mon_windows.SCRIPT)
    assert mon_windows.CHANGING_VERB.search("Restart-Service W32Time")          # the guard itself works
    assert "'W32Time','EventLog'" in mon_windows.script_for({"services": ["W32Time", "EventLog"]})
    for bad in (["x'; Stop-Service Spooler; '"], ["a b"], ["$(whoami)"], [""], ["x" * 65], ["ok"] * 26, "W32Time", [5]):
        with pytest.raises(mon_windows.ParseError):
            mon_windows.script_for({"services": bad})


def test_parse_turns_a_document_into_labelled_samples():
    facts, samples = mon_windows.parse(_doc(), NOW)
    by = {(m, i): (v, u, q) for m, i, v, u, q in samples}
    assert by[("cpu_utilisation", "")] == (12.5, "%", "ok")
    assert by[("memory_used", "")] == (600.0, "bytes", "ok")
    assert by[("disk_free", "C:")] == (200.0, "bytes", "ok")
    assert by[("service_state", "W32Time")][0] == 1.0 and by[("service_state", "EventLog")][0] == 0.0
    assert by[("uptime", "")][0] == 2 * 86400 and by[("pending_reboot", "")][0] == 0.0 and by[("time_offset", "")][0] == 0
    assert facts["os_name"].endswith("2019") and facts["cpu_logical"] == "8"


def test_a_refused_or_missing_metric_is_never_a_zero():
    doc = _doc(cpu={"error": "denied"}, disk_latency_ms={"error": "unsupported"})
    del doc["memory"]
    _, samples = mon_windows.parse(doc, NOW)
    by = {m: (v, q) for m, i, v, u, q in samples}
    assert by["cpu_utilisation"] == (None, "denied") and by["disk_latency"] == (None, "unsupported") and by["memory_used"] == (None, "unsupported")


@pytest.mark.parametrize("bad", [
    "not json", "[]", {"schema": 2, "os": {}}, _doc(cpu={"load_pct": "high"}), _doc(cpu={"load_pct": float("nan")}), _doc(cpu={"load_pct": True}),
    _doc(disks=[{"mount": "C:; rm -rf", "size_bytes": 1, "free_bytes": 1}]), _doc(services=[{"name": "bad name", "state": "Running"}]),
    _doc(pending_reboot="maybe"), _doc(os={"caption": "x", "last_boot": "yesterday"}),
])
def test_hostile_or_broken_documents_are_rejected(bad):
    with pytest.raises(mon_windows.ParseError):
        mon_windows.parse(bad, NOW)


def test_old_windows_is_flagged_and_others_say_not_assessed():
    assert "Past standard support" in mon_windows.os_support("Microsoft Windows Server 2012 R2 Standard")
    assert mon_windows.os_support("Microsoft Windows Server 2022").startswith("Not assessed")


def test_real_assets_never_get_the_simulator_and_demo_never_the_real_transport():
    assert isinstance(mon_transport.for_target({"is_demo": True}), mon_transport.SimTransport)
    real = mon_transport.for_target({"is_demo": False})
    assert isinstance(real, mon_transport.WinRMTransport)
    with pytest.raises(mon_transport.TransportError, match="not implemented"):
        real.run({}, "", NOW)


def _demo_targets(box):
    mon.set_mode("demo", "T")
    mon.ensure_sample_partitions(box, NOW.date(), 1)
    # whatever polling history the dev database holds must not matter (rolled back with the test)
    quiet_live_targets(box)
    box.execute("UPDATE mon.target SET last_poll_at = NULL, last_ok_at = NULL, last_error = NULL, consecutive_failures = 0")
    return {t["hostname"]: t for t in mon_collector.due_targets(box) if t["adapter"] == "windows"}


def test_polling_stores_simulated_samples_and_provenance(box):
    ts = _demo_targets(box)
    assert set(ts) == {"DEMO-HV-01", "DEMO-VM-APP", "DEMO-SRV-DB", "DEMO-SRV-OLD"}
    hv = ts["DEMO-HV-01"]
    assert mon_collector.poll_target(box, hv, NOW) is True
    assert box.execute("SELECT DISTINCT source FROM mon.sample WHERE asset_id = %s", (hv["asset_id"],)).fetchall() == [("simulated",)]
    metrics = {r[0] for r in box.execute("SELECT metric FROM mon.sample WHERE asset_id = %s", (hv["asset_id"],)).fetchall()}
    assert {"cpu_utilisation", "memory_used", "disk_free@C:", "disk_free@D:", "service_state@W32Time", "uptime", "pending_reboot"} <= metrics
    assert box.execute("SELECT DISTINCT source FROM mon.asset_fact WHERE asset_id = %s", (hv["asset_id"],)).fetchall() == [("simulated",)]
    assert mon_collector.poll_target(box, hv, NOW) is True              # the same second again: no duplicate rows, no error
    recent = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)    # the detail view shows only the last day, so it needs a poll from today, not the fixed NOW
    mon.ensure_sample_partitions(box, recent.date(), 1)
    assert mon_collector.poll_target(box, hv, recent) is True
    d = mon.asset_detail(hv["asset_id"])
    assert d["metrics"] and all(m["source"] == "simulated" and m["freshness"] in ("ok", "stale") for m in d["metrics"])


def test_denied_metrics_are_stored_without_a_value(box):
    t = _demo_targets(box)["DEMO-SRV-DB"]
    assert mon_collector.poll_target(box, t, NOW)
    cpu = box.execute("SELECT value, quality FROM mon.sample WHERE asset_id = %s AND metric = 'cpu_utilisation'", (t["asset_id"],)).fetchone()
    lat = box.execute("SELECT value, quality FROM mon.sample WHERE asset_id = %s AND metric = 'disk_latency'", (t["asset_id"],)).fetchone()
    assert cpu == (None, "denied") and lat == (None, "unsupported")


def test_an_unreachable_host_fails_alone_backs_off_and_stores_nothing(box):
    ts = _demo_targets(box)
    bad = ts["DEMO-SRV-OLD"]
    box.execute("DELETE FROM mon.sample WHERE asset_id = %s", (bad["asset_id"],))      # the dev database may hold earlier reachability samples of this demo host (rolled back)
    assert mon_collector.poll_target(box, bad, NOW) is False
    assert mon_collector.poll_target(box, ts["DEMO-VM-APP"], NOW) is True       # the others are unaffected
    r = box.execute("SELECT last_error, consecutive_failures, last_ok_at FROM mon.target WHERE target_id = %s", (bad["target_id"],)).fetchone()
    assert "Timed out" in r[0] and r[1] == 1 and r[2] is None
    assert box.execute("SELECT COUNT(*) FROM mon.sample WHERE asset_id = %s AND metric NOT LIKE 'reach%%' AND metric NOT LIKE 'tcp_port%%'", (bad["asset_id"],)).fetchone()[0] == 0   # the reachability check is a different target and may have data
    row = next(a for a in mon.assets()["rows"] if a["hostname"] == "DEMO-SRV-OLD")
    assert row["data"] == "unknown" and row["consecutive_failures"] == 1         # never 'fresh' without data


def test_a_failing_target_waits_longer_each_time(box):
    bad = _demo_targets(box)["DEMO-SRV-OLD"]
    for _ in range(3):
        mon_collector.poll_target(box, bad, dt.datetime.now(dt.timezone.utc))
    assert "DEMO-SRV-OLD" not in {t["hostname"] for t in mon_collector.due_targets(box) if t["adapter"] == "windows"}      # 3 failures x 60 s x 2^3 = 8 minutes of waiting
    box.execute("UPDATE mon.target SET last_poll_at = now() - interval '30 minutes' WHERE target_id = %s", (bad["target_id"],))
    assert "DEMO-SRV-OLD" in {t["hostname"] for t in mon_collector.due_targets(box) if t["adapter"] == "windows"}


def test_a_real_target_fails_honestly_with_no_data(box):
    quiet_live_targets(box)      # only this test's own target may be due
    live = _asset(box, "REAL-WIN-1")
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled) VALUES (%s,'windows',60,TRUE)", (live,))
    t = next(x for x in mon_collector.due_targets(box) if x["asset_id"] == live)
    assert mon_collector.poll_target(box, t, NOW) is False
    assert box.execute("SELECT COUNT(*) FROM mon.sample WHERE asset_id = %s", (live,)).fetchone()[0] == 0
    assert "not implemented" in box.execute("SELECT last_error FROM mon.target WHERE asset_id = %s", (live,)).fetchone()[0]


def test_data_state_words():
    t = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
    assert mon.data_state(False, t, 60, t) == "unmonitored"
    assert mon.data_state(True, None, 60, t) == "unknown"
    assert mon.data_state(True, t - dt.timedelta(seconds=100), 60, t) == "fresh"
    assert mon.data_state(True, t - dt.timedelta(seconds=200), 60, t) == "stale"


def test_asset_views_do_not_mix_live_and_demo(box):
    live = _asset(box, "REAL-SRV-9")
    mon.set_mode("demo", "T")
    assert all(a["hostname"].startswith("DEMO-") for a in mon.assets()["rows"])
    with pytest.raises(auth.AuthError) as e:
        mon.asset_detail(live)
    assert e.value.status == 404
    mon.set_mode("live", "T")
    hosts = {a["hostname"] for o in range(0, mon.assets()["total"], 200) for a in mon.assets(limit=200, offset=o)["rows"]}      # every page: the live list can be long
    assert "REAL-SRV-9" in hosts and not any(h.startswith("DEMO-") for h in hosts)


def test_asset_routes_need_view_and_page(box, monkeypatch):
    from starlette.testclient import TestClient
    from conftest import fake_user
    from portal.app.main import app
    c = TestClient(app)
    fake_user(monkeypatch, role="USER", username="NOGRANT2")
    assert c.get("/api/mon/assets").status_code == 403 and c.get("/api/mon/assets/1").status_code == 403
    fake_user(monkeypatch, role="ADMIN", username="ADM")
    live = _asset(box, "REAL-SRV-8")
    r = c.get("/api/mon/assets?limit=1&offset=0").json()
    assert r["limit"] == 1 and len(r["rows"]) == 1 and r["total"] >= 1 and "not whether the asset is healthy" in r["note"]
    assert c.get(f"/api/mon/assets/{live}").json()["asset"]["hostname"] == "REAL-SRV-8"
    assert c.get("/api/mon/assets/999999999").status_code == 404
    assert c.get("/api/mon/assets?limit=100000").json()["limit"] == 200


def test_matrix_says_simulated_never_available():
    rows = mon_adapters.matrix()
    assert {r["status"] for r in rows} == {"planned", "simulated"}
    assert {(r["adapter"], r["metric"]) for r in rows if r["status"] == "simulated"} == mon_adapters.SIMULATED
