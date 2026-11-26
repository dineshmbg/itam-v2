"""Retention: OFF by default, never removes recent days, needs the typed phrase, audits every removal, is refused without admin. Everything runs in the rolled-back
transaction (conftest.box) - the partitions created and 'removed' here never exist outside it, and no real data is touched."""
import asyncio
import datetime as dt
import types

import pytest

from portal.app import auth, mon, mon_retention as ret

TODAY = dt.date.today()


def _day(box, days_ago):
    d = TODAY - dt.timedelta(days=days_ago)
    box.execute("SELECT mon.ensure_sample_partitions(%s, 1)", (d,))
    return f"sample_{d:%Y%m%d}"


def _exists(box, name):
    return box.execute("SELECT to_regclass(%s)", (f"mon.{name}",)).fetchone()[0] is not None


def _policy(box, keep=30, on=True):
    box.execute("UPDATE mon.retention SET keep_days = %s, enabled = %s WHERE key = 'samples'", (keep, on))


def test_the_policy_row_exists_and_a_fresh_install_is_off(box):
    ddl = " ".join(ret.DDL)
    assert "enabled BOOLEAN NOT NULL DEFAULT FALSE" in ddl and "keep_days >= 30" in ddl


def test_switched_off_removes_nothing_even_for_ancient_data(box):
    old = _day(box, 900)
    _policy(box, 30, False)
    assert box.execute("SELECT mon.apply_retention()").fetchone()[0] == 0 and _exists(box, old)
    assert [r[0] for r in box.execute("SELECT partition_name FROM mon.retention_plan()").fetchall()].count(old) == 1      # the plan still SHOWS it


def test_switched_on_removes_only_whole_days_older_than_the_period_and_logs_each(box):
    old, edge, recent, today = _day(box, 60), _day(box, 31), _day(box, 29), _day(box, 0)
    box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('RET-1','STORAGE','CONFIGURED') ON CONFLICT DO NOTHING")
    aid = box.execute("SELECT asset_id FROM mon.asset WHERE hostname = 'RET-1' AND NOT is_demo").fetchone()[0]
    box.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,'m',%s,1,'x','ok','t',60)", (aid, dt.datetime.combine(TODAY - dt.timedelta(days=60), dt.time(12), dt.timezone.utc)))
    _policy(box, 30, True)
    n = box.execute("SELECT mon.apply_retention()").fetchone()[0]
    assert n >= 2 and not _exists(box, old) and not _exists(box, edge) and _exists(box, recent) and _exists(box, today)
    run = box.execute("SELECT row_count, keep_days FROM mon.retention_run WHERE partition_name = %s", (old,)).fetchone()
    assert run == (1, 30)                                         # the audit row records how much data went
    assert "Removed" in box.execute("SELECT last_run_note FROM mon.retention WHERE key = 'samples'").fetchone()[0]


def test_the_database_refuses_a_keep_period_under_30_days(box):
    with pytest.raises(Exception) as e:
        box.execute("UPDATE mon.retention SET keep_days = 7 WHERE key = 'samples'")
    assert "keep_days" in str(e.value) or "check" in str(e.value).lower()


def test_a_shorter_period_than_the_policy_cannot_be_forced_through_the_function(box):
    recent = _day(box, 10)
    _policy(box, 30, True)
    box.execute("SELECT mon.apply_retention()")
    assert _exists(box, recent)                                   # the function takes no arguments: nothing the caller says can shorten the policy


def test_set_policy_needs_the_phrase_to_switch_on_or_shorten(box):
    _policy(box, 400, False)
    with pytest.raises(auth.AuthError) as e:
        ret.set_policy({"keep_days": 400, "enabled": True}, "T")
    assert e.value.status == 400 and ret.CONFIRM in str(e.value)
    with pytest.raises(auth.AuthError):
        ret.set_policy({"keep_days": 400, "enabled": True, "confirm": "yes"}, "T")
    out = ret.set_policy({"keep_days": 400, "enabled": True, "confirm": ret.CONFIRM}, "T")
    assert out["after"] == {"keep_days": 400, "enabled": True}
    ret.set_policy({"keep_days": 500, "enabled": True}, "T")      # longer keeps MORE data: no phrase needed
    with pytest.raises(auth.AuthError):
        ret.set_policy({"keep_days": 100, "enabled": True}, "T")  # shorter removes more: phrase needed
    assert ret.set_policy({"keep_days": 100, "enabled": False}, "T")["after"]["enabled"] is False      # switching OFF is always free


@pytest.mark.parametrize("v", ["abc", 29, 5000, None])
def test_bad_periods_are_a_400(box, v):
    with pytest.raises(auth.AuthError) as e:
        ret.set_policy({"keep_days": v, "enabled": False}, "T")
    assert e.value.status == 400


def test_status_shows_the_plan_and_what_is_stored(box):
    old = _day(box, 70)
    _policy(box, 30, False)
    s = ret.status()
    assert s["policy"]["enabled"] is False and s["stored"]["days"] >= 1 and any(p["partition_name"] == old for p in s["plan"]) and s["confirm_phrase"] == ret.CONFIRM


def test_self_monitor_says_whether_retention_is_on(box):
    _policy(box, 400, False)
    assert "kept" in mon.retention_note()
    _policy(box, 400, True)
    assert "removed after 400 days" in mon.retention_note()


def test_routes_need_view_and_admin():
    from portal.app import routes_mon_retention as r
    req = types.SimpleNamespace(state=types.SimpleNamespace(user={"username": "NOBODY-HERE", "role": "USER", "state": "ok"}, body={}), path_params={}, client=None, headers={})
    for fn in (r.overview, r.policy):
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(req))
        assert e.value.status == 403
