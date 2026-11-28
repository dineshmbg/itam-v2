"""Monitoring: the SNMP adapter - read-only guard, safeguards, strict parser, rates from counters, evidence, simulated polling. SYNTHETIC data only.
Rolled back (conftest.box); whatever the dev database already holds must not matter."""
import datetime as dt
import json

import psycopg
import pytest
from conftest import quiet_live_targets

from portal.app import mon, mon_alerts, mon_collector, mon_snmp, mon_transport
from portal.app.mon_windows import ParseError

NOW = dt.datetime(2033, 3, 1, 12, 0, tzinfo=dt.timezone.utc)
MIN = dt.timedelta(minutes=1)
FULL = {k: True for k in mon.SNMP_SAFEGUARDS}


def _doc(now=NOW, in_octets=0, out_octets=0, in_errors=0, speed=1000, uptime=86400, **over):
    d = {"schema": 1, "collected_at": now.isoformat(), "counter_bits": 64, "system": {"name": "sw1", "descr": "Test switch", "vendor": "juniper", "uptime_s": uptime},
         "interfaces": [{"name": "ge-0/0/0", "admin": "up", "oper": "up", "speed_mbps": speed, "in_octets": in_octets, "out_octets": out_octets, "in_errors": in_errors, "out_errors": 0},
                        {"name": "ge-0/0/1", "admin": "down", "oper": "down", "speed_mbps": speed, "in_octets": 0, "out_octets": 0, "in_errors": 0, "out_errors": 0},
                        {"name": "ge-0/0/2", "admin": "up", "oper": "down", "speed_mbps": None, "in_octets": 0, "out_octets": 0, "in_errors": 0, "out_errors": 0}],
         "health": {"cpu_pct": 20, "memory_pct": 40, "temperatures": [{"name": "RE", "celsius": 41}], "supplies": [{"name": "0", "ok": True}], "fans": [{"name": "0", "ok": False}]},
         "lldp": [], "cdp": {"error": "unsupported"}, "arp": [], "mac_table": []}
    d.update(over)
    return d


def _by(samples):
    return {(m, i): (v, q) for m, i, v, u, q in samples}


# ---------------------------------------------------------------- read-only and safeguards
@pytest.mark.parametrize("op", ["GET", "get", "GETNEXT", "GetBulk"])
def test_read_operations_are_allowed(op):
    mon_snmp.assert_read_only(op)


@pytest.mark.parametrize("op", ["SET", "set", " Set ", "SETREQUEST", "INFORM", "TRAP", "", None, "GET;SET"])
def test_anything_that_could_write_is_refused(op):
    with pytest.raises(PermissionError):
        mon_snmp.assert_read_only(op)


def test_no_transport_has_a_write_method():
    for cls in (mon_transport.SnmpTransport, mon_transport.SimTransport):
        assert not [n for n in dir(cls) if "set" in n.lower() and not n.startswith("__")]


def test_missing_safeguards_are_named():
    assert mon_snmp.missing_safeguards(FULL) == []
    assert mon_snmp.missing_safeguards({**FULL, "source_acl": False}) == ["source_acl"]
    assert mon_snmp.missing_safeguards({**FULL, "mgmt_isolated": "yes"}) == ["mgmt_isolated"]          # only a real True counts
    assert mon_snmp.missing_safeguards(None) == list(mon.SNMP_SAFEGUARDS)


def test_a_community_string_never_survives_in_an_error_message():
    for raw in ("timeout community=Sup3rSecret", "bad community string: public123 at 10.0.0.1", "Community: hunter2"):
        out = mon_snmp.scrub(raw)
        assert "Sup3rSecret" not in out and "public123" not in out and "hunter2" not in out and "[hidden]" in out


# ---------------------------------------------------------------- rates
def test_rate_from_two_readings_and_a_reset_gives_nothing():
    assert mon_snmp.rate(1000, 4000, 60) == 50
    assert mon_snmp.rate(5, 5, 60) == 0
    assert mon_snmp.rate(4000, 10, 60) is None                 # went down: the device restarted, not a giant number
    assert mon_snmp.rate(1, 2, 0) is None and mon_snmp.rate(None, 2, 60) is None


def _ps(doc, now, state=None, interval=60):
    return mon_snmp.process(doc, now, state, interval)


def test_first_poll_has_state_but_no_rates_second_poll_has_both():
    t0, t1 = NOW, NOW + MIN
    f, s, e, st = _ps(_doc(t0, in_octets=0, out_octets=0), t0)
    assert ("interface_utilisation", "ge-0/0/0") not in _by(s) and st["c"]["ge-0/0/0"] == [0, 0, 0, 0]
    mbps = 300e6 / 8 * 60                                       # 300 Mbit/s for a minute, in bytes
    _, s2, _, _ = _ps(_doc(t1, in_octets=int(mbps), out_octets=int(mbps / 3), in_errors=120), t1, st)
    by = _by(s2)
    assert by[("interface_utilisation", "ge-0/0/0")][0] == pytest.approx(30.0, abs=0.01)        # the busier direction against a 1 Gb/s link
    assert by[("interface_errors", "ge-0/0/0")][0] == pytest.approx(2.0)


def test_a_restarted_device_or_a_long_gap_gives_no_rate_rather_than_a_wrong_one():
    _, _, _, st = _ps(_doc(NOW, in_octets=10 ** 12, uptime=864000), NOW)
    _, s, _, _ = _ps(_doc(NOW + MIN, in_octets=100, uptime=60), NOW + MIN, st)                  # uptime went back to a minute: it rebooted
    assert ("interface_utilisation", "ge-0/0/0") not in _by(s)
    _, s, _, _ = _ps(_doc(NOW + 30 * MIN, in_octets=10 ** 13, uptime=864000 + 1800), NOW + 30 * MIN, st)     # half an hour since the last poll (interval 60 s)
    assert ("interface_utilisation", "ge-0/0/0") not in _by(s)


def test_unknown_speed_and_32_bit_counters_give_no_utilisation():
    _, _, _, st = _ps(_doc(NOW, speed=None), NOW)
    _, s, _, _ = _ps(_doc(NOW + MIN, in_octets=10 ** 9, speed=None), NOW + MIN, st)
    assert ("interface_utilisation", "ge-0/0/0") not in _by(s) and ("interface_errors", "ge-0/0/0") in _by(s)
    d = _doc(counter_bits=32)
    _, s, _, st32 = _ps(d, NOW)
    assert _by(s)[("interface_utilisation", "")] == (None, "unsupported") and st32["c"] == {}      # 32-bit counters are not trusted at all


# ---------------------------------------------------------------- what the samples mean
def test_interface_state_separates_down_from_switched_off():
    _, s, _, _ = _ps(_doc(), NOW)
    by = _by(s)
    assert by[("interface_state", "ge-0/0/0")][0] == 1.0 and by[("interface_state", "ge-0/0/2")][0] == 0.0 and by[("interface_state", "ge-0/0/1")][0] == 2.0


def test_health_and_unsupported_sections_are_labelled_not_zero():
    _, s, _, _ = _ps(_doc(), NOW)
    by = _by(s)
    assert by[("device_cpu_pct", "")][0] == 20 and by[("device_temperature", "RE")][0] == 41 and by[("device_power_fan_state", "psu:0")][0] == 1.0 and by[("device_power_fan_state", "fan:0")][0] == 0.0
    f, s, _, _ = _ps(_doc(health={"error": "unsupported"}), NOW)
    by = _by(s)
    assert by[("device_cpu_pct", "")] == (None, "unsupported") and by[("device_memory_pct", "")] == (None, "unsupported")
    f, _, ev, _ = _ps(_doc(lldp={"error": "denied"}), NOW)
    assert f["evidence_lldp"] == "denied" and f["evidence_cdp"] == "unsupported" and not ev


def test_evidence_is_normalised_and_bounded():
    d = _doc(lldp=[{"local_if": "ge-0/0/0", "chassis_id": "AA-BB-CC-00-11-22", "port_id": "eth0", "sys_name": "host-a"}],
             arp=[{"ip": "192.0.2.5", "mac": "AABBCC001122", "if": "ge-0/0/0"}], mac_table=[{"mac": "aa:bb:cc:00:11:22", "vlan": 10, "port": "ge-0/0/0"}])
    f, _, ev, _ = _ps(d, NOW)
    kinds = {e["kind"]: e for e in ev}
    assert kinds["arp"]["detail"]["mac"] == "aa:bb:cc:00:11:22" and kinds["mac"]["detail"]["vlan"] == 10 and kinds["lldp"]["remote"] == "host-a"
    assert f["evidence_arp"] == "ok" and len({e["key"] for e in ev}) == len(ev)


def test_untrusted_device_text_is_cleaned():
    f, _, ev, _ = _ps(_doc(system={"name": "sw\x00\x1b[31m-evil\n", "descr": "x" * 5000, "vendor": "j", "uptime_s": 1},
                           lldp=[{"local_if": "ge-0/0/0", "chassis_id": "c", "port_id": "p", "sys_name": "<script>alert(1)</script>" + "y" * 500}]), NOW)
    assert "\x00" not in f["snmp_sysname"] and "\n" not in f["snmp_sysname"] and len(f["snmp_descr"]) == 200
    assert len(ev[0]["remote"]) == 80                                  # kept as inert text: the page writes it as text, never as HTML


@pytest.mark.parametrize("bad", [
    "garbage", [], {"schema": 2, "system": {}}, _doc(interfaces=[{"name": "ge@0", "admin": "up", "oper": "up"}]), _doc(interfaces=[{"name": "x; rm -rf /", "admin": "up", "oper": "up"}]),
    _doc(interfaces=["not a dict"]), _doc(interfaces=[{"name": "a"}] * 2000), _doc(arp=[{"ip": "999.1.1.1", "mac": "aa:bb:cc:00:11:22", "if": "a"}]),
    _doc(arp=[{"ip": "10.0.0.1", "mac": "zz", "if": "a"}]), _doc(mac_table=[{"mac": "aa:bb:cc:00:11:22", "vlan": "ten", "port": "a"}]),
    _doc(health={"cpu_pct": "high"}), _doc(health={"temperatures": [{"name": "a@b", "celsius": 1}]}), _doc(lldp=[{"local_if": "", "chassis_id": "", "port_id": ""}]),
])
def test_hostile_or_broken_documents_are_rejected(bad):
    with pytest.raises(ParseError):
        _ps(bad, NOW)


# ---------------------------------------------------------------- polling
def _sw(box):
    mon.set_mode("demo", "T")
    mon.ensure_sample_partitions(box, NOW.date(), 1)
    quiet_live_targets(box)
    box.execute("UPDATE mon.target SET last_poll_at = NULL, last_ok_at = NULL, last_error = NULL, consecutive_failures = 0, state = '{}'::jsonb")
    t = next(t for t in mon_collector.due_targets(box) if t["adapter"] == "snmp")
    for table in ("mon.evidence", "mon.sample", "mon.asset_fact"):          # the dev database may hold earlier polls of this demo switch; none of it may matter (rolled back)
        box.execute(f"DELETE FROM {table} WHERE asset_id = %s", (t["asset_id"],))
    return t


def test_the_demo_switch_is_polled_stores_state_and_evidence(box):
    t = _sw(box)
    assert t["hostname"] == "DEMO-SW-CORE" and mon_collector.poll_target(box, t, NOW) is True
    first = {r[0] for r in box.execute("SELECT metric FROM mon.sample WHERE asset_id = %s", (t["asset_id"],)).fetchall()}
    assert "interface_state@ge-0/0/3" in first and not any(m.startswith("interface_utilisation@") for m in first)       # no rate from a single reading
    t2 = {**t, "state": box.execute("SELECT state FROM mon.target WHERE target_id = %s", (t["target_id"],)).fetchone()[0]}
    assert t2["state"]["c"] and mon_collector.poll_target(box, t2, NOW + MIN) is True
    got = {r[0]: r[1] for r in box.execute("SELECT metric, value FROM mon.sample WHERE asset_id = %s AND ts = %s", (t["asset_id"], NOW + MIN)).fetchall()}
    assert got["interface_utilisation@ge-0/0/0"] == pytest.approx(30.0, abs=0.5) and got["interface_utilisation@ge-0/0/1"] == pytest.approx(60.0, abs=0.5)
    assert got["interface_errors@ge-0/0/2"] == pytest.approx(2.0, abs=0.1) and got["interface_state@ge-0/0/3"] == 0.0 and got["interface_state@ge-0/0/4"] == 2.0
    assert box.execute("SELECT DISTINCT source FROM mon.sample WHERE asset_id = %s", (t["asset_id"],)).fetchall() == [("simulated",)]
    ev = box.execute("SELECT kind, COUNT(*) FROM mon.evidence WHERE asset_id = %s GROUP BY kind ORDER BY kind", (t["asset_id"],)).fetchall()
    assert ev == [("arp", 3), ("lldp", 2), ("mac", 4)]                  # a second poll updates last_seen; it never duplicates
    firsts = box.execute("SELECT MIN(first_seen), MAX(last_seen) FROM mon.evidence WHERE asset_id = %s", (t["asset_id"],)).fetchone()
    assert firsts == (NOW, NOW + MIN)
    d = mon.asset_detail(t["asset_id"])
    assert d["evidence_counts"] == {"arp": 3, "lldp": 2, "mac": 4} and any(e["remote"] == "DEMO-HV-01" for e in d["evidence"])
    assert {f["key"]: f["value"] for f in d["facts"]}["evidence_cdp"] == "unsupported"


def test_poll_refuses_to_send_anything_without_all_safeguards(box, monkeypatch):
    t = _sw(box)
    sent = []
    monkeypatch.setattr(mon_transport.SimTransport, "run", lambda self, *a, **k: sent.append(1))
    bad = {**t, "safeguards": {**FULL, "source_acl": False}}
    assert mon_collector.poll_target(box, bad, NOW) is False
    assert sent == []                                                  # nothing was asked of the device
    err = box.execute("SELECT last_error FROM mon.target WHERE target_id = %s", (t["target_id"],)).fetchone()[0]
    assert "safeguards not confirmed: source_acl" in err


def test_a_real_snmp_target_fails_honestly(box):
    quiet_live_targets(box)      # only this test's own target may be due
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('REAL-SW','NETWORK_DEVICE','CONFIGURED') RETURNING asset_id").fetchone()[0]
    box.execute("INSERT INTO mon.credential_ref (ref_name, kind, created_by) VALUES ('snmp-real-sw','SNMP_V2C_COMMUNITY','T') ON CONFLICT DO NOTHING")
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, credential_ref, safeguards) VALUES (%s,'snmp',60,TRUE,'snmp-real-sw',%s::jsonb)", (a, json.dumps(FULL)))
    t = next(x for x in mon_collector.due_targets(box) if x["asset_id"] == a)
    assert mon_collector.poll_target(box, t, NOW) is False
    assert "not implemented" in box.execute("SELECT last_error FROM mon.target WHERE asset_id = %s", (a,)).fetchone()[0]
    assert box.execute("SELECT COUNT(*) FROM mon.sample WHERE asset_id = %s", (a,)).fetchone()[0] == 0


def test_the_database_still_refuses_an_unsafeguarded_snmp_target(box):
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('REAL-SW2','NETWORK_DEVICE','CONFIGURED') RETURNING asset_id").fetchone()[0]
    with pytest.raises(psycopg.errors.CheckViolation), box.transaction():
        box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, safeguards) VALUES (%s,'snmp',60,TRUE,%s::jsonb)", (a, json.dumps({**FULL, "readonly_view": False})))


def test_interface_down_rule_fires_only_for_ports_that_are_switched_on(box):
    t = _sw(box)
    assert mon_collector.poll_target(box, t, NOW)
    box.execute("UPDATE mon.alert_rule SET enabled = FALSE")
    mon_alerts.save_rule(dict(name="port down test", metric="interface_state", condition="lt", threshold=1, clear_threshold=1, for_s=0, severity="warning", enabled=True), "T")
    base = box.execute("SELECT COALESCE(MAX(alert_id), 0) FROM mon.alert").fetchone()[0]
    mon_alerts.evaluate(NOW)
    msgs = [r[0] for r in box.execute("SELECT message FROM mon.alert WHERE alert_id > %s", (base,)).fetchall()]
    assert any("ge-0/0/3" in m for m in msgs) and not any("ge-0/0/4" in m for m in msgs)          # the administratively-off port is never an alert


def test_new_metrics_are_known_to_the_rules_and_the_matrix():
    assert {"interface_state", "interface_utilisation", "interface_errors", "device_cpu_pct", "device_temperature"} <= set(mon_alerts.METRICS)
    from portal.app import mon_adapters
    sim = {(r["adapter"], r["metric"]) for r in mon_adapters.matrix() if r["status"] == "simulated"}
    assert ("snmp", "interface_utilisation") in sim and all(r["status"] != "available" for r in mon_adapters.matrix())
