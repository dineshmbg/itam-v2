"""Monitoring health: the pulse an outside check asks, the alert engine's run record, the self-check page data, and the public pulse route.
Whatever collectors, rules or settings the dev database already holds must not matter (each test sets up what it needs; rolled back, conftest.box)."""
import datetime as dt

import pytest

from portal.app import mon, mon_alerts

NOW = dt.datetime(2032, 6, 1, 12, 0, tzinfo=dt.timezone.utc)
MIN = dt.timedelta(minutes=1)


@pytest.fixture()
def clean(box, monkeypatch):
    """No collectors, no enabled rules, no engine record, no outside check seen - then each test adds only what it is about."""
    box.execute("UPDATE mon.alert_rule SET enabled = FALSE")
    box.execute("DELETE FROM portal_setting WHERE key IN (%s, %s)", (mon.ENGINE_KEY, mon.PULSE_KEY))
    cols = []
    monkeypatch.setattr(mon, "collectors", lambda: cols)
    return cols


def _collector(cols, age_s):
    cols.append({"collector_id": "c1", "name": "c1", "freshness": "ok" if age_s <= 90 else "stale", "last_heartbeat_at": NOW - dt.timedelta(seconds=age_s)})


def _rule_on(box):
    mon_alerts.save_rule(dict(name="health test rule", metric="cpu_utilisation", condition="gt", threshold=90, severity="warning", enabled=True), "T")


# ---------------------------------------------------------------- the pulse
def test_a_fresh_install_is_alive_but_not_configured(box, clean):
    p = mon.pulse(NOW)
    assert p["ok"] is True and p["configured"] is False and p["problems"] == []


def test_a_silent_collector_is_a_problem(box, clean):
    _collector(clean, 600)
    p = mon.pulse(NOW)
    assert p["ok"] is False and p["configured"] is True and "No collector" in p["problems"][0]
    clean.clear()
    _collector(clean, 20)
    assert mon.pulse(NOW)["ok"] is True


def test_one_fresh_collector_among_dead_ones_is_enough(box, clean):
    _collector(clean, 600)
    _collector(clean, 10)
    assert mon.pulse(NOW)["ok"] is True


def test_the_alert_engine_must_have_run_recently_when_rules_are_on(box, clean):
    _rule_on(box)
    assert "never run" in mon.pulse(NOW)["problems"][0]
    mon.record_engine(True, 5, None, 40, NOW - 10 * MIN)
    assert "not run for 10 minutes" in mon.pulse(NOW)["problems"][0]
    mon.record_engine(True, 5, None, 40, NOW - MIN)
    assert mon.pulse(NOW)["ok"] is True
    mon.record_engine(False, 0, "OperationalError: boom", 40, NOW - MIN)
    assert "last run failed" in mon.pulse(NOW)["problems"][0]


def test_no_enabled_rules_means_the_engine_is_not_expected_to_run(box, clean):
    assert mon.pulse(NOW)["ok"] is True and mon.engine_state(NOW)["rules_enabled"] == 0


def test_the_pulse_names_nothing_about_the_estate(box, clean):
    _collector(clean, 600)
    assert set(mon.pulse(NOW)) == {"ok", "configured", "problems", "checked_at"}


# ---------------------------------------------------------------- the engine records itself
def test_tick_records_every_run_and_failures_too(box, clean, monkeypatch):
    monkeypatch.setattr(mon_alerts, "evaluate", lambda now=None: 3)
    monkeypatch.setattr(mon_alerts, "dispatch", lambda now=None: {})
    mon_alerts.tick()
    e = mon.engine_state()
    assert e["ok"] is True and e["evaluated"] == 3 and e["age_s"] < 30 and e["error"] is None

    def boom(now=None):
        raise RuntimeError("database fell over")
    monkeypatch.setattr(mon_alerts, "evaluate", boom)
    with pytest.raises(RuntimeError):
        mon_alerts.tick()                                   # the scheduler still sees (and logs) the failure
    e = mon.engine_state()
    assert e["ok"] is False and "database fell over" in e["error"]


# ---------------------------------------------------------------- the outside check was seen
def test_the_outside_check_is_remembered_at_most_once_a_minute(box, clean):
    assert mon.record_pulse_seen("10.1.2.3", NOW) is True
    assert mon.record_pulse_seen("10.1.2.3", NOW + 30 * dt.timedelta(seconds=1)) is False
    assert mon.record_pulse_seen("10.9.9.9", NOW + 61 * dt.timedelta(seconds=1)) is True
    assert mon._setting(mon.PULSE_KEY)["from"] == "10.9.9.9"


@pytest.mark.parametrize("minutes_ago,state", [(None, "never"), (5, "ok"), (20, "stale")])
def test_selfcheck_says_whether_the_silence_check_is_in_place(box, clean, minutes_ago, state):
    if minutes_ago is not None:
        mon.record_pulse_seen("10.1.2.3", NOW - minutes_ago * MIN)
    assert mon.selfcheck(NOW)["silence_check"]["state"] == state


# ---------------------------------------------------------------- self-check numbers
def test_selfcheck_counts_the_queue_the_targets_and_the_data(box, clean):
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('HC-1','PHYSICAL_SERVER','CONFIGURED') RETURNING asset_id").fetchone()[0]
    base = mon.selfcheck(NOW)
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, consecutive_failures, last_poll_at) VALUES (%s,'windows',60,TRUE,3,%s)", (a, NOW))
    b = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('HC-2','PHYSICAL_SERVER','CONFIGURED') RETURNING asset_id").fetchone()[0]
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled) VALUES (%s,'windows',60,TRUE)", (b,))
    s = mon.selfcheck(NOW)
    assert s["targets"]["enabled"] == base["targets"]["enabled"] + 2 and s["targets"]["failing"] == base["targets"]["failing"] + 1 and s["targets"]["never_polled"] == base["targets"]["never_polled"] + 1
    mon.ensure_sample_partitions(box, NOW.date(), 3)
    box.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,'cpu_utilisation',%s,1,'%%','ok','t',60)", (a, NOW - 10 * MIN))
    s2 = mon.selfcheck(NOW)
    assert s2["data"]["samples_last_hour"] == base["data"]["samples_last_hour"] + 1 and s2["data"]["partition_days_ahead"] >= 3 and s2["data"]["mon_schema_bytes"] > 0
    assert "kept" in s2["retention"] or "removed after" in s2["retention"]      # said plainly whether the clean-up is on


def test_selfcheck_queue_numbers(box, clean):
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('HC-3','PHYSICAL_SERVER','CONFIGURED') RETURNING asset_id").fetchone()[0]
    rid = mon_alerts.save_rule(dict(name="health q rule", metric="cpu_utilisation", condition="gt", threshold=90, severity="critical", enabled=False), "T")
    al = box.execute("INSERT INTO mon.alert (rule_id, asset_id, state, severity, opened_at, message) VALUES (%s,%s,'firing','critical',%s,'m') RETURNING alert_id", (rid, a, NOW)).fetchone()[0]
    base = mon.selfcheck(NOW)["queue"]
    for status, age in (("pending", 7), ("pending", 2), ("failed", 3), ("skipped", 1)):
        box.execute("INSERT INTO mon.notification (alert_id, channel, kind, severity, status, created_at) VALUES (%s,'email','firing','critical',%s,%s)", (al, status, NOW - age * MIN))
    q = mon.selfcheck(NOW)["queue"]
    assert q["email_pending"] == base["email_pending"] + 2 and q["email_failed_24h"] == base["email_failed_24h"] + 1 and q["email_skipped_24h"] == base["email_skipped_24h"] + 1
    assert q["oldest_pending_age_s"] >= 7 * 60


# ---------------------------------------------------------------- HTTP
def test_pulse_route_is_public_tiny_and_honest(box, clean, monkeypatch):
    from starlette.testclient import TestClient
    from portal.app.main import app
    c = TestClient(app)
    r = c.get("/api/mon/pulse")                                      # no sign-in
    assert r.status_code == 200 and r.json()["ok"] is True and set(r.json()) == {"ok", "configured", "problems", "checked_at"}
    assert mon._setting(mon.PULSE_KEY)["from"]                       # it noted that an outside check called
    _collector(clean, 600)
    bad = c.get("/api/mon/pulse")
    assert bad.status_code == 503 and bad.json()["ok"] is False and "No collector" in bad.json()["problems"][0]

    def down(now=None):
        raise RuntimeError("connection refused")
    monkeypatch.setattr(mon, "pulse", down)
    assert c.get("/api/mon/pulse").status_code == 503                # a database that cannot be reached is silence too


def test_selfcheck_route_needs_view(box, clean, monkeypatch):
    from starlette.testclient import TestClient
    from conftest import fake_user
    from portal.app.main import app
    c = TestClient(app)
    fake_user(monkeypatch, role="USER", username="HCNOGRANT")
    assert c.get("/api/mon/selfcheck").status_code == 403
    box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('HCNOGRANT','view','T')")
    r = c.get("/api/mon/selfcheck")
    assert r.status_code == 200 and {"collectors", "engine", "queue", "targets", "data", "silence_check", "retention"} <= set(r.json())
