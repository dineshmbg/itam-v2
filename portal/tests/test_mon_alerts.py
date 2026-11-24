"""Monitoring alerts: hysteresis and for-duration, de-duplication, reopen, flap suppression, maintenance, no-data, honest handling of missing data,
acknowledge/assign/note/resolve, append-only history, e-mail outbox (not ready / digest / retry / give up), permissions. Rolled back (conftest.box)."""
import datetime as dt

import pytest

from portal.app import auth, mon, mon_alerts, mailer

T0 = dt.datetime(2031, 5, 1, 12, 0, tzinfo=dt.timezone.utc)
BASE = {"alert": 0, "notif": 0}


@pytest.fixture(autouse=True)
def _only_what_this_test_makes(request):
    """Whatever alerts and notifications the dev database already holds must not matter: every query below only looks at rows created after this point."""
    if "box" in request.fixturenames:
        box = request.getfixturevalue("box")
        BASE["alert"] = box.execute("SELECT COALESCE(MAX(alert_id), 0) FROM mon.alert").fetchone()[0]
        BASE["notif"] = box.execute("SELECT COALESCE(MAX(notif_id), 0) FROM mon.notification").fetchone()[0]


def _N():
    return f"notif_id > {BASE['notif']}"
MIN = dt.timedelta(minutes=1)


def _asset(box, host="SRV-A", demo=False):
    return box.execute("INSERT INTO mon.asset (hostname, asset_type, origin, is_demo) VALUES (%s,'PHYSICAL_SERVER',%s,%s) RETURNING asset_id",
                       (host, "DEMO" if demo else "CONFIGURED", demo)).fetchone()[0]


def _sample(box, asset, ts, value, metric="cpu_utilisation", quality="ok", unit="%"):
    mon.ensure_sample_partitions(box, ts.date(), 1)
    box.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,%s,%s,%s,%s,%s,'test',3600)", (asset, metric, ts, value, unit, quality))


def _rule(**kw):
    f = dict(name="CPU high", metric="cpu_utilisation", condition="gt", threshold=90, clear_threshold=80, for_s=0, severity="warning", enabled=True, email=False)
    f.update(kw)
    return mon_alerts.save_rule(f, "T")


def _alerts(box, states=None):
    sql = f"SELECT alert_id, state, reopen_count, severity, message FROM mon.alert WHERE alert_id > {BASE['alert']} ORDER BY alert_id"
    return [r for r in box.execute(sql).fetchall() if states is None or r[1] in states]


def _kinds(box, alert_id):
    return [r[0] for r in box.execute("SELECT kind FROM mon.alert_event WHERE alert_id = %s ORDER BY event_id", (alert_id,)).fetchall()]


# ---------------------------------------------------------------- pure rules
@pytest.mark.parametrize("cond,v,thr,clr,expect", [
    ("gt", 95, 90, 80, (True, False)), ("gt", 85, 90, 80, (False, False)), ("gt", 80, 90, 80, (False, True)), ("gt", 90, 90, None, (False, True)),
    ("lt", 5, 10, 12, (True, False)), ("lt", 11, 10, 12, (False, False)), ("lt", 12, 10, 12, (False, True)),
    ("eq", 1, 1, None, (True, False)), ("eq", 0, 1, None, (False, True)),
])
def test_breach_and_clear_with_a_gap_between(cond, v, thr, clr, expect):
    assert mon_alerts.breach_clear(cond, v, thr, clr) == expect


def test_decide_state_machine():
    d = mon_alerts.decide
    assert d(None, False, True, None, T0, 0) is None and d(None, True, False, None, T0, 0) == "firing" and d(None, True, False, None, T0, 60) == "pending"
    assert d("pending", True, False, T0, T0 + 59 * dt.timedelta(seconds=1), 60) == "pending"
    assert d("pending", True, False, T0, T0 + 60 * dt.timedelta(seconds=1), 60) == "firing"
    assert d("pending", False, True, T0, T0, 60) == "resolved" and d("pending", False, False, T0, T0, 60) == "pending"
    assert d("firing", False, False, None, T0, 0) == "firing" and d("firing", False, True, None, T0, 0) == "resolved"
    assert d("acknowledged", False, True, None, T0, 0) == "resolved" and d("acknowledged", True, False, None, T0, 0) == "acknowledged"


# ---------------------------------------------------------------- rule validation
@pytest.mark.parametrize("bad", [
    dict(name="ab"), dict(condition="between"), dict(severity="panic"), dict(metric="not_a_metric"), dict(threshold=None), dict(threshold="lots"),
    dict(threshold=float("nan")), dict(clear_threshold=95), dict(for_s=-1), dict(for_s=10 ** 9), dict(runbook="javascript:alert(1)"), dict(runbook="file:///etc/passwd"),
])
def test_rule_validation_rejects_nonsense(box, bad):
    with pytest.raises(auth.AuthError) as e:
        _rule(**bad)
    assert e.value.status == 400


def test_starter_rules_are_valid_installed_switched_off_and_repeatable(box, monkeypatch):
    assert all(r["condition"] == "no_data" or r["metric"] in mon_alerts.METRICS for r in mon_alerts.STARTER_RULES)       # the shipped pack only names real measurements
    one = dict(name="ZZ starter test rule", metric="cpu_utilisation", condition="gt", threshold=90, clear_threshold=80, for_s=60, severity="warning", description="x")
    monkeypatch.setattr(mon_alerts, "STARTER_RULES", [one])          # a rule of this test's own, so the dev database's rules do not matter
    assert mon_alerts.install_starter_pack("T") == 1 and mon_alerts.install_starter_pack("T") == 0
    row = next(r for r in mon_alerts.rules() if r["name"] == one["name"])
    assert row["enabled"] is False and row["email"] is False


# ---------------------------------------------------------------- the engine
def test_for_duration_then_firing_then_dedup(box):
    a = _asset(box)
    _rule(for_s=300)
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    assert [x[1] for x in _alerts(box)] == ["pending"]
    _sample(box, a, T0 + 4 * MIN, 96)
    mon_alerts.evaluate(T0 + 4 * MIN)
    assert [x[1] for x in _alerts(box)] == ["pending"]
    _sample(box, a, T0 + 5 * MIN, 97)
    mon_alerts.evaluate(T0 + 5 * MIN)
    mon_alerts.evaluate(T0 + 5 * MIN)                      # a second pass must not create a second alert
    al = _alerts(box)
    assert [x[1] for x in al] == ["firing"] and "SRV-A: cpu_utilisation is 97 %" in al[0][4]
    ch = box.execute("SELECT channel, status FROM mon.notification WHERE alert_id = %s", (al[0][0],)).fetchall()
    assert ch == [("portal", "sent")]                      # the rule has e-mail off: only the portal is told


def test_hysteresis_keeps_a_firing_alert_until_it_is_really_better(box):
    a = _asset(box)
    _rule()
    for i, v in enumerate([95, 85, 82, 80]):
        _sample(box, a, T0 + i * MIN, v)
        mon_alerts.evaluate(T0 + i * MIN)
        assert _alerts(box)[0][1] == ("firing" if v > 80 else "resolved")


def test_cleared_before_firing_is_quiet(box):
    a = _asset(box)
    _rule(for_s=600)
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    _sample(box, a, T0 + MIN, 50)
    mon_alerts.evaluate(T0 + MIN)
    (aid, state, *_), = _alerts(box)
    assert state == "resolved" and _kinds(box, aid) == ["opened", "cleared_before_firing"]
    assert box.execute(f"SELECT COUNT(*) FROM mon.notification WHERE {_N()}").fetchone()[0] == 0


@pytest.mark.parametrize("quality,value", [("denied", None), ("unsupported", None), ("failed", None), ("ok", None)])
def test_missing_or_refused_data_neither_raises_nor_clears(box, quality, value):
    a = _asset(box)
    _rule()
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    _sample(box, a, T0 + MIN, value, quality=quality)
    mon_alerts.evaluate(T0 + MIN)
    assert _alerts(box)[0][1] == "firing"                  # a refused reading is not 'all clear'


def test_stale_data_neither_raises_nor_clears(box):
    a = _asset(box)
    _rule()
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    mon_alerts.evaluate(T0 + dt.timedelta(hours=5))        # newest sample is 5 h old (interval 1 h): stale
    assert _alerts(box)[0][1] == "firing"
    b = _asset(box, "SRV-B")
    _sample(box, b, T0 - dt.timedelta(hours=5), 99)
    mon_alerts.evaluate(T0)
    assert len(_alerts(box)) == 1                          # an old high reading does not open a new alert


def test_reopen_within_window_but_new_alert_after_it(box):
    a = _asset(box)
    _rule()
    for i, v in enumerate([95, 50, 95]):
        _sample(box, a, T0 + i * MIN, v)
        mon_alerts.evaluate(T0 + i * MIN)
    (aid, state, reopened, *_), = _alerts(box)
    assert state == "firing" and reopened == 1 and _kinds(box, aid) == ["opened", "firing", "resolved", "reopened"]
    later = T0 + 40 * MIN
    _sample(box, a, later, 50); mon_alerts.evaluate(later)
    later2 = T0 + 80 * MIN
    _sample(box, a, later2, 95); mon_alerts.evaluate(later2)
    assert [x[1] for x in _alerts(box)] == ["resolved", "firing"]


def test_flapping_alerts_stay_visible_but_stop_e_mailing(box):
    a = _asset(box)
    _rule(severity="critical", email=True)
    for i, v in enumerate([95, 50] * 4):
        _sample(box, a, T0 + i * 30 * dt.timedelta(seconds=1), v)
        mon_alerts.evaluate(T0 + i * 30 * dt.timedelta(seconds=1))
    st = [r[0] for r in box.execute(f"SELECT status FROM mon.notification WHERE {_N()} AND channel = 'email' ORDER BY notif_id").fetchall()]
    assert st[:3] == ["pending"] * 3 and st[3] == "skipped"
    assert "Flapping" in box.execute(f"SELECT detail FROM mon.notification WHERE {_N()} AND channel = 'email' AND status = 'skipped'").fetchone()[0]


def test_maintenance_window_silences_e_mail_not_the_alert(box):
    a = _asset(box)
    _rule(severity="critical", email=True)
    mon_alerts.add_window("Patching", a, T0 - MIN, T0 + 60 * MIN, "monthly patch", "T")
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    (aid, state, *_), = _alerts(box)
    assert state == "firing" and "suppressed_maintenance" in _kinds(box, aid)
    assert box.execute(f"SELECT status, detail FROM mon.notification WHERE {_N()} AND channel = 'email'").fetchone() == ("skipped", "Asset is in a maintenance window.")
    with pytest.raises(auth.AuthError):
        mon_alerts.add_window("x", a, T0, T0 - MIN, "", "T")


def test_ending_a_window_early_keeps_the_record(box):
    a = _asset(box)
    wid = mon_alerts.add_window("Patching", a, T0 - MIN, T0 + 60 * MIN, "", "T")
    mon_alerts.end_window(wid, T0)
    assert box.execute("SELECT ends_at FROM mon.maintenance_window WHERE window_id = %s", (wid,)).fetchone()[0] == T0
    with pytest.raises(auth.AuthError):
        mon_alerts.end_window(wid, T0 + MIN)


def test_demo_alerts_are_never_e_mailed(box):
    a = _asset(box, "DEMO-X", demo=True)
    _rule(severity="critical", email=True)
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    assert box.execute(f"SELECT status, detail FROM mon.notification WHERE {_N()} AND channel = 'email'").fetchone() == ("skipped", "Demo data is never e-mailed.")


def test_no_data_rule_fires_when_polls_never_succeed_and_clears_when_they_do(box):
    a = _asset(box)
    box.execute("UPDATE mon.target SET enabled = FALSE")          # whatever targets the dev database holds must not matter (rolled back with the test)
    t = box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, last_poll_at) VALUES (%s,'windows',60,TRUE,%s) RETURNING target_id", (a, T0)).fetchone()[0]
    _rule(name="No data", metric="", condition="no_data", threshold=None, clear_threshold=None, for_s=300, severity="critical")
    mon_alerts.evaluate(T0)
    assert [x[1] for x in _alerts(box)] == ["firing"] and "last success: never" in _alerts(box)[0][4]
    box.execute("UPDATE mon.target SET last_ok_at = %s WHERE target_id = %s", (T0 + MIN, t))
    mon_alerts.evaluate(T0 + 2 * MIN)
    assert [x[1] for x in _alerts(box)] == ["resolved"]
    other = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('NEW','PHYSICAL_SERVER','CONFIGURED') RETURNING asset_id").fetchone()[0]
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled) VALUES (%s,'windows',60,TRUE)", (other,))
    mon_alerts.evaluate(T0 + 3 * MIN)
    assert len(_alerts(box)) == 1                          # a target that has never even been tried is not 'no data' yet


def test_disabled_rules_do_nothing(box):
    a = _asset(box)
    _rule(enabled=False)
    _sample(box, a, T0, 99)
    assert mon_alerts.evaluate(T0) == 0 and not _alerts(box)


# ---------------------------------------------------------------- people
def _firing(box):
    a = _asset(box)
    _rule(severity="critical")
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    return _alerts(box)[0][0]


def test_acknowledge_assign_note_resolve_and_the_history_is_append_only(box):
    aid = _firing(box)
    who = box.execute("SELECT username FROM portal_user WHERE active ORDER BY username LIMIT 1").fetchone()
    mon_alerts.acknowledge(aid, "ANN", "looking", T0 + MIN)
    with pytest.raises(auth.AuthError) as e:
        mon_alerts.acknowledge(aid, "ANN", None, T0 + MIN)
    assert e.value.status == 409
    if who:
        mon_alerts.assign(aid, "ANN", who[0].lower())
    with pytest.raises(auth.AuthError):
        mon_alerts.assign(aid, "ANN", "NO_SUCH_PERSON_X")
    for bad in ("", "x" * 501):
        with pytest.raises(auth.AuthError):
            mon_alerts.add_note(aid, "ANN", bad)
    mon_alerts.add_note(aid, "ANN", "rebooted the NIC")
    mon_alerts.resolve(aid, "ANN", "fixed", T0 + 2 * MIN)
    with pytest.raises(auth.AuthError):
        mon_alerts.resolve(aid, "ANN")
    kinds = _kinds(box, aid)
    assert kinds[:2] == ["opened", "firing"] and "acknowledged" in kinds and "note" in kinds and kinds[-1] == "resolved_manually"
    import psycopg
    with pytest.raises(psycopg.Error), box.transaction():
        box.execute("DELETE FROM mon.alert_event WHERE alert_id = %s", (aid,))
    with pytest.raises(psycopg.Error), box.transaction():
        box.execute("UPDATE mon.alert_event SET actor = 'X' WHERE alert_id = %s", (aid,))


def test_a_person_cannot_make_a_real_problem_go_away(box):
    a = _asset(box)
    _rule()
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    mon_alerts.resolve(_alerts(box)[0][0], "ANN", None, T0 + MIN)
    _sample(box, a, T0 + 2 * MIN, 96)
    mon_alerts.evaluate(T0 + 2 * MIN)
    assert _alerts(box)[0][1] == "firing" and _alerts(box)[0][2] == 1


# ---------------------------------------------------------------- e-mail
@pytest.fixture()
def smtp_on(monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": True})
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, **k: sent.append((list(to), subject, text)))
    return sent


def _ready(box):
    mon_alerts.save_email_settings(True, ["ops@example.com"], 60, "T")
    mon_alerts.send_test("T", T0)
    assert mon_alerts.email_settings()["ready"]


def test_email_is_not_ready_until_set_up_and_a_test_succeeds(box, smtp_on):
    s = mon_alerts.email_settings()
    assert not s["ready"] and any("recipient" in n for n in s["needs"]) and any("test" in n.lower() for n in s["needs"])
    mon_alerts.save_email_settings(True, ["ops@example.com"], 60, "T")
    assert not mon_alerts.email_settings()["ready"]
    mon_alerts.send_test("T", T0)
    assert mon_alerts.email_settings()["ready"] and smtp_on[-1][1].endswith("test message")
    mon_alerts.save_email_settings(True, ["other@example.com"], 60, "T")      # new recipient: must be tested again
    assert not mon_alerts.email_settings()["ready"]
    for bad in (["not-an-address"], ["a@b.com, c@d.com"], ["x" * 70 + "@example.com"], ["a@b.com"] * 21):
        with pytest.raises(auth.AuthError):
            mon_alerts.save_email_settings(True, bad, 60, "T")


def test_failed_test_message_does_not_mark_it_verified(box, monkeypatch):
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": True})

    def boom(*a, **k):
        raise mailer.MailError("refused")
    monkeypatch.setattr(mailer, "send", boom)
    mon_alerts.save_email_settings(True, ["ops@example.com"], 60, "T")
    with pytest.raises(auth.AuthError) as e:
        mon_alerts.send_test("T", T0)
    assert e.value.status == 502 and not mon_alerts.email_settings()["verified_at"]


def test_queued_mail_is_skipped_with_the_reason_when_email_is_not_set_up(box, monkeypatch):
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": False})
    a = _asset(box)
    _rule(severity="critical", email=True)
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    assert mon_alerts.dispatch(T0) == {"sent": 0, "failed": 0, "skipped": 1}
    st, detail = box.execute(f"SELECT status, detail FROM mon.notification WHERE {_N()} AND channel = 'email'").fetchone()
    assert st == "skipped" and "not set up" in detail


def test_critical_goes_at_once_warnings_wait_for_the_digest(box, smtp_on):
    a, b = _asset(box, "A"), _asset(box, "B")
    _rule(name="crit", severity="critical", email=True, threshold=90)
    mon_alerts.save_rule(dict(name="warn", metric="time_offset", condition="gt", threshold=1000, severity="warning", enabled=True, email=True), "T")
    _sample(box, a, T0, 95)
    _sample(box, b, T0, 5000, metric="time_offset", unit="ms")
    mon_alerts.evaluate(T0)
    _ready(box)
    smtp_on.clear()
    assert mon_alerts.dispatch(T0 + MIN) == {"sent": 2, "failed": 0, "skipped": 0}
    assert len(smtp_on) == 2 and smtp_on[0][1].startswith("[CRITICAL]") and smtp_on[1][1] == "ITAM Portal monitoring: 1 warning(s)"
    smtp_on.clear()
    box.execute("UPDATE mon.alert_rule SET enabled = FALSE WHERE name = 'crit'")      # only a second warning is new from here on
    c = _asset(box, "C")
    _sample(box, c, T0 + 5 * MIN, 9000, metric="time_offset", unit="ms")
    mon_alerts.evaluate(T0 + 5 * MIN)
    assert mon_alerts.dispatch(T0 + 6 * MIN)["sent"] == 0 and not smtp_on      # digest not due yet (60 min)
    assert mon_alerts.dispatch(T0 + 70 * MIN)["sent"] == 1 and len(smtp_on) == 1


def test_failed_sends_retry_with_back_off_and_finally_give_up(box, monkeypatch):
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": True})
    ok = []
    monkeypatch.setattr(mailer, "send", lambda *a, **k: ok.append(1))
    a = _asset(box)
    _rule(severity="critical", email=True)
    _sample(box, a, T0, 95)
    mon_alerts.evaluate(T0)
    _ready(box)

    def boom(*a, **k):
        raise mailer.MailError("server down")
    monkeypatch.setattr(mailer, "send", boom)
    now = T0
    assert mon_alerts.dispatch(now)["failed"] == 1
    assert mon_alerts.dispatch(now) == {"sent": 0, "failed": 0, "skipped": 0}          # waiting out the back-off
    row = lambda: box.execute(f"SELECT status, attempts, detail FROM mon.notification WHERE {_N()} AND channel = 'email'").fetchone()
    assert row()[:2] == ("pending", 1)
    for _ in range(4):
        now += dt.timedelta(hours=2)
        mon_alerts.dispatch(now)
    status, attempts, detail = row()
    assert status == "failed" and attempts == mon_alerts.MAX_ATTEMPTS and "Gave up" in detail


# ---------------------------------------------------------------- HTTP
def test_routes_check_grants_and_log_changes(box, monkeypatch):
    from starlette.testclient import TestClient
    from conftest import HDR, fake_user
    from portal.app.main import app
    c = TestClient(app)
    aid = _firing(box)
    fake_user(monkeypatch, role="USER", username="NOBODY")
    for path in ("/api/mon/alerts", f"/api/mon/alerts/{aid}", "/api/mon/rules", "/api/mon/maintenance", "/api/mon/alert-email"):
        assert c.get(path).status_code == 403, path
    assert c.post(f"/api/mon/alerts/{aid}/ack", json={}, headers=HDR).status_code == 403
    box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('NOBODY','view','T')")
    assert c.get("/api/mon/alerts").status_code == 200 and c.get("/api/mon/rules").status_code == 200
    assert c.post(f"/api/mon/alerts/{aid}/ack", json={}, headers=HDR).status_code == 403          # view is not acknowledge
    assert c.get("/api/mon/alert-email").status_code == 403                                         # recipients need configure
    box.execute("INSERT INTO mon.user_grant (username, grant_name, granted_by) VALUES ('NOBODY','ack','T')")
    assert c.post(f"/api/mon/alerts/{aid}/ack", json={"note": "on it"}, headers=HDR).status_code == 200
    assert c.post(f"/api/mon/alerts/{aid}/ack", json={}, headers=HDR).status_code == 409
    assert c.post("/api/mon/rules", json={"name": "Nope", "metric": "cpu_utilisation", "condition": "gt", "threshold": 1, "severity": "warning"}, headers=HDR).status_code == 403
    assert c.get(f"/api/mon/alerts/{aid}").json()["events"][-1]["kind"] == "acknowledged"
    assert box.execute("SELECT COUNT(*) FROM portal_activity WHERE action = 'MON_ALERT_ACK' AND username = 'NOBODY'").fetchone()[0] == 1
    fake_user(monkeypatch, role="ADMIN", username="ADM")
    r = c.post("/api/mon/rules", json={"name": "Disk tiny", "metric": "disk_free", "condition": "lt", "threshold": 1000, "severity": "critical", "runbook": "https://wiki/disk"}, headers=HDR)
    assert r.status_code == 200 and c.post("/api/mon/rules", json={"name": "Bad", "metric": "x", "condition": "gt", "threshold": 1, "severity": "warning"}, headers=HDR).status_code == 400
    monkeypatch.setattr(mon_alerts, "STARTER_RULES", [dict(name="ZZ route starter rule", metric="", condition="no_data", for_s=60, severity="critical", description="x")])
    assert c.post("/api/mon/rules/starter", json={}, headers=HDR).json()["added"] == 1
    assert c.post("/api/mon/maintenance", json={"name": "Patch night", "starts_at": "2031-05-01T10:00:00Z", "ends_at": "bogus"}, headers=HDR).status_code == 400
    assert c.post("/api/mon/alert-email", json={"enabled": True, "to": ["nope"]}, headers=HDR).status_code == 400
