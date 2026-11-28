"""Monitoring dashboard KPIs: fresh data only, thresholds, 'no response' is not 'down', switched-off ports are not faults, alert figures, and permissions.
Made-up demo assets and measurements in a rolled-back transaction (conftest.box); the existing demo assets and alerts are set aside inside it."""
import asyncio
import datetime as dt
import json
import types

import pytest

from portal.app import auth, mon, mon_dashboard as dash

NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
GB = 1024 ** 3


@pytest.fixture()
def clean(box):
    mon.set_mode("demo", "T")
    box.execute("UPDATE mon.asset SET lifecycle = 'RETIRED' WHERE is_demo")                 # the seeded demo assets must not count here (rolled back)
    box.execute("""UPDATE mon.alert x SET state = 'resolved', opened_at = opened_at - interval '60 days', firing_at = firing_at - interval '60 days',
                   acked_at = acked_at - interval '60 days', resolved_at = COALESCE(resolved_at, now()) - interval '60 days' FROM mon.asset a WHERE a.asset_id = x.asset_id AND a.is_demo""")
    for d in (NOW.date() - dt.timedelta(days=1), NOW.date()):
        box.execute("SELECT mon.ensure_sample_partitions(%s, 1)", (d,))
    return box


def _asset(box, host, typ="PHYSICAL_SERVER"):
    return box.execute("INSERT INTO mon.asset (hostname, asset_type, origin, is_demo) VALUES (%s,%s,'DEMO',TRUE) RETURNING asset_id", (host, typ)).fetchone()[0]


def _s(box, aid, metric, value, age_s=10, interval=60, quality="ok"):
    box.execute("INSERT INTO mon.sample (asset_id, metric, ts, value, unit, quality, source, interval_s) VALUES (%s,%s,%s,%s,'x',%s,'t',%s) ON CONFLICT DO NOTHING",
                (aid, metric, NOW - dt.timedelta(seconds=age_s), value, quality, interval))


def _kpis(section, data):
    return {k["id"]: k for k in data[section]["kpis"]}


def test_every_kpi_has_a_definition(clean):
    d = dash.build(True, NOW)
    for sec in ("coverage", "availability", "servers", "hyperv", "network", "alerts", "capacity", "health"):
        assert d[sec]["kpis"] and all(k["definition"] and k["label"] for k in d[sec]["kpis"]), sec


def test_only_fresh_values_count(clean):
    a, b = _asset(clean, "ZZD-FRESH"), _asset(clean, "ZZD-OLD")
    _s(clean, a, "cpu_utilisation", 97)
    _s(clean, b, "cpu_utilisation", 99, age_s=600)              # 10 minutes old on a 60 s check: not fresh
    k = _kpis("servers", dash.build(True, NOW))
    assert k["cpu_high"]["value"] == 1 and k["cpu_high"]["tone"] == "bad"


def test_no_response_is_not_counted_as_down_and_refusals_are_not_zero(clean):
    a, b, c = _asset(clean, "ZZD-UP"), _asset(clean, "ZZD-QUIET"), _asset(clean, "ZZD-DENIED")
    for x in (a, b):
        clean.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, options) VALUES (%s,'icmp_tcp',60,TRUE,'{}')", (x,))
    _s(clean, a, "reachability", 1)
    _s(clean, a, "reach_rtt", 1.5)
    _s(clean, b, "reachability", 0)
    _s(clean, c, "cpu_utilisation", None, quality="denied")
    d = dash.build(True, NOW)
    av = _kpis("availability", d)
    assert (av["answering"]["value"], av["no_response"]["value"], av["reach_unknown"]["value"]) == (1, 1, 0)
    assert "Not the same as down" in av["no_response"]["definition"] and av["availability_24h"]["value"] == "50.0%"
    sv = _kpis("servers", d)
    assert sv["cpu_high"]["value"] == 0 and sv["server_data_missing"]["value"] == 1


def test_server_thresholds(clean):
    a = _asset(clean, "ZZD-SRV")
    clean.execute("INSERT INTO mon.asset_fact (asset_id, key, value, source, observed_at) VALUES (%s,'memory_total_bytes',%s,'t',%s)", (a, str(16 * GB), NOW))
    _s(clean, a, "memory_used", 15.5 * GB)
    _s(clean, a, "disk_free@C:", 4 * GB, interval=300)
    _s(clean, a, "disk_free@D:", 400 * GB, interval=300)
    _s(clean, a, "pending_reboot", 1, interval=3600)
    _s(clean, a, "uptime", 120 * 86400, interval=300)
    _s(clean, a, "service_state@W32Time", 0)
    _s(clean, a, "time_offset", 8000, interval=300)
    d = dash.build(True, NOW)
    k = _kpis("servers", d)
    assert [k[x]["value"] for x in ("memory_high", "disk_low", "pending_reboot", "uptime_long", "services_stopped", "clock_skew")] == [1, 1, 1, 1, 1, 1]
    least = next(l for l in d["servers"]["lists"] if l["title"] == "Least free disk")["rows"]
    assert least[0] == {"label": "ZZD-SRV C:", "n": 4.0}


def test_switched_off_ports_are_never_faults(clean):
    sw = _asset(clean, "ZZD-SW", "NETWORK_DEVICE")
    _s(clean, sw, "interface_state@ge-0/0/1", 1)
    _s(clean, sw, "interface_state@ge-0/0/2", 0)
    _s(clean, sw, "interface_state@ge-0/0/3", 2)
    _s(clean, sw, "interface_utilisation@ge-0/0/1", 91)
    _s(clean, sw, "interface_errors@ge-0/0/1", 3)
    _s(clean, sw, "device_power_fan_state@PSU 1", 0, interval=300)
    k = _kpis("network", dash.build(True, NOW))
    assert (k["ports_up"]["value"], k["ports_down"]["value"], k["ports_busy"]["value"], k["ports_errors"]["value"], k["hw_faults"]["value"]) == (1, 1, 1, 1, 1)
    assert k["ports_up"]["sub"] == "1 switched off" and "never counted" in k["ports_down"]["definition"]


def test_alert_figures(clean):
    a = _asset(clean, "ZZD-AL")
    rule = clean.execute("SELECT rule_id FROM mon.alert_rule ORDER BY rule_id LIMIT 1").fetchone()
    if rule is None:
        pytest.skip("no alert rule in this database")
    r = rule[0]
    clean.execute("""INSERT INTO mon.alert (rule_id, asset_id, metric_key, state, severity, opened_at, firing_at, message) VALUES
                     (%s,%s,'a','firing','critical',%s,%s,'m')""", (r, a, NOW - dt.timedelta(hours=1), NOW - dt.timedelta(hours=1)))
    clean.execute("""INSERT INTO mon.alert (rule_id, asset_id, metric_key, state, severity, opened_at, firing_at, acked_at, acked_by, message) VALUES
                     (%s,%s,'b','acknowledged','warning',%s,%s,%s,'T','m')""", (r, a, NOW - dt.timedelta(hours=2), NOW - dt.timedelta(hours=2), NOW - dt.timedelta(hours=2) + dt.timedelta(minutes=10)))
    k = _kpis("alerts", dash.build(True, NOW))
    assert (k["alerts_critical"]["value"], k["alerts_warning"]["value"], k["alerts_unacked"]["value"], k["alerts_new24"]["value"]) == (1, 1, 1, 2)
    assert k["mtta"]["value"] == "10 min" and k["alerts_unacked"]["sub"] == "oldest 60 min"


def test_live_mode_reports_register_coverage(clean):
    d = dash.build(False, NOW)
    k = _kpis("coverage", d)
    assert "register_coverage" in k and k["register_coverage"]["value"].endswith("%")
    assert "register_coverage" not in _kpis("coverage", dash.build(True, NOW))       # the demo network has no register


def test_route_needs_the_view_grant():
    from portal.app import routes_mon_dashboard as r
    req = types.SimpleNamespace(state=types.SimpleNamespace(user={"username": "NOBODY-HERE", "role": "USER", "state": "ok"}, body={}), path_params={}, query_params={}, client=None, headers={})
    with pytest.raises(auth.AuthError) as e:
        asyncio.run(r.dashboard(req))
    assert e.value.status == 403
