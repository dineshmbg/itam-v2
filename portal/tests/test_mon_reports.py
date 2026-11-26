"""Audit viewer, capacity forecast, CSV exports. Rolled back (conftest.box); the forecast tests are pure."""
import asyncio
import datetime as dt
import json
import random
import types

import pytest

from portal.app import auth, db, mon, mon_reports as rep

NOW = dt.datetime(2026, 11, 25, 12, 0, tzinfo=dt.timezone.utc)
GB = 1024 ** 3


def _pts(days=14, per_day_drop_gb=2.0, start_gb=500, noise=0.0, hours=1):
    n = int(days * 24 / hours)
    return [(NOW - dt.timedelta(hours=(n - 1 - i) * hours), (start_gb - per_day_drop_gb * (i * hours / 24) + noise * ((-1) ** i)) * GB) for i in range(n)]


# ---------------------------------------------------------------- forecast
def test_a_steady_drain_gives_a_range_that_brackets_the_middle_estimate():
    f = rep.forecast(_pts(14, 2.0, 500), NOW)          # about 472 GB free at the end, losing 2 GB a day
    assert f["status"] == "ok" and f["days_mid"] == pytest.approx(236, rel=0.02) and f["days_soon"] <= f["days_mid"] <= (f["days_late"] or 1e9)
    assert "Straight-line" in f["method"] and f["horizon_days"] == 365


def test_not_enough_history_says_so_and_gives_no_number():
    for pts in (_pts(3, 2.0), _pts(14, 2.0, hours=12)[:10], []):
        f = rep.forecast(pts, NOW)
        assert f["status"] == "no_history" and "days_mid" not in f and "Needs at least 7 days" in f["why"]


def test_growing_or_flat_free_space_is_not_a_forecast():
    assert rep.forecast(_pts(14, -1.0), NOW)["status"] == "not_shrinking"
    assert rep.forecast([(t, 100 * GB) for t, _ in _pts(14)], NOW)["status"] == "not_shrinking"


def test_noise_with_no_trend_is_refused_not_extrapolated():
    random.seed(1)
    pts = [(t, (300 + random.uniform(-50, 50)) * GB) for t, _ in _pts(14)]
    assert rep.forecast(pts, NOW)["status"] == "no_trend"


def test_a_far_away_date_is_capped_at_the_horizon():
    f = rep.forecast(_pts(14, 0.05, 900), NOW)
    assert f["status"] == "ok" and f["days_mid"] == 365 and f["beyond_horizon"] is True


# ---------------------------------------------------------------- redaction and CSV safety
def test_secret_looking_keys_are_redacted_but_credential_names_are_kept():
    d = rep.redact({"password": "x", "snmp_community": "y", "api_token": "z", "credential_ref": "snmp-sw-1", "nested": {"secret_key": "k", "ok": 1}, "list": [{"hash": "h"}]})
    assert rep.redact({"community_unique": True, "password": None}) == {"community_unique": True, "password": None}      # flags and empty values are not secrets
    assert d == {"password": "[redacted]", "snmp_community": "[redacted]", "api_token": "[redacted]", "credential_ref": "snmp-sw-1", "nested": {"secret_key": "[redacted]", "ok": 1}, "list": [{"hash": "[redacted]"}]}


def test_cells_that_could_be_formulas_are_neutralised():
    r = rep._clean([{"a": "=1+1", "b": "+cmd", "c": "-x", "d": "@y", "e": "plain", "f": 5, "g": None}])[0]
    assert r["a"] == "'=1+1" and r["b"] == "'+cmd" and r["c"] == "'-x" and r["d"] == "'@y" and r["e"] == "plain" and r["f"] == 5 and r["g"] is None


# ---------------------------------------------------------------- database-backed
@pytest.fixture()
def box_db(box, monkeypatch):
    monkeypatch.setattr(db, "query", lambda sql, params=None: [dict(zip([d.name for d in c.description], r)) for c in [box.execute(sql, params)] for r in c.fetchall()])
    monkeypatch.setattr(db, "one", lambda sql, params=None: next(iter(db.query(sql, params)), None))
    return box


def _log(box, action, user="rep-user", detail=None, target="t"):
    box.execute("INSERT INTO portal_activity (username, ip, action, target, detail) VALUES (%s,'1.1.1.1',%s,%s,%s::jsonb)", (user, action, target, json.dumps(detail)))


def test_audit_shows_only_monitoring_actions_filters_and_redacts(box_db):
    _log(box_db, "MON_RULE_SAVE", detail={"name": "x", "password": "hunter2"}, target="rule-9")
    _log(box_db, "LOGIN", detail={"password": "nope"})
    _log(box_db, "MON_EXPORT", user="other")
    r = rep.audit(user="rep-user")
    assert [x["action"] for x in r["rows"]] == ["MON_RULE_SAVE"] and r["rows"][0]["detail"]["password"] == "[redacted]" and "hunter2" not in json.dumps(r["rows"], default=str)
    assert "LOGIN" not in r["actions"] and "MON_EXPORT" in r["actions"]
    assert rep.audit(q="rule-9")["rows"][0]["target"] == "rule-9" and rep.audit(action="MON_EXPORT", user="other")["total"] == 1


def test_capacity_lists_a_real_disk_with_its_forecast_status(box_db):
    a = box_db.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('CAP-1','PHYSICAL_SERVER','CONFIGURED') RETURNING asset_id").fetchone()[0]
    box_db.execute("SELECT mon.ensure_sample_partitions(%s, 1)", (NOW.date(),))
    box_db.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,'disk_free@C:',%s,%s,'bytes','ok','t',300)", (a, NOW - dt.timedelta(minutes=5), 80 * GB))
    v = next(x for x in rep.capacity(False, NOW)["volumes"] if x["hostname"] == "CAP-1")
    assert v["volume"] == "C:" and v["free_now"] == 80 * GB and v["forecast"]["status"] == "no_history"      # one point: no number invented


@pytest.mark.parametrize("kind", ["assets", "alerts", "capacity", "audit"])
def test_every_export_builds_with_headers(box_db, kind):
    t, n = rep.build(kind, False, 30, NOW)
    assert t["columns"] and n == len(t["rows"]) and rep.csv_for(t).startswith("﻿".encode("utf-8"))


def test_bad_export_kind_is_refused(box_db):
    with pytest.raises(ValueError):
        rep.build("everything", False)


def _req(kind="assets"):
    user = {"username": "NOBODY-HERE", "role": "USER", "state": "ok"}
    return types.SimpleNamespace(state=types.SimpleNamespace(user=user, body={}), path_params={"kind": kind}, query_params={}, client=None, headers={})


def test_routes_need_their_grants(box_db):
    from portal.app import routes_mon_reports as r
    for fn in (r.audit, r.capacity, r.export_csv):
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(_req()))
        assert e.value.status == 403, fn.__name__


def test_the_audit_export_needs_the_audit_grant_as_well_as_export(box_db, monkeypatch):
    from portal.app import routes_mon_reports as r
    monkeypatch.setattr(mon, "direct_grants", lambda u: {"export"})
    with pytest.raises(auth.AuthError) as e:
        asyncio.run(r.export_csv(_req("audit")))
    assert e.value.status == 403
