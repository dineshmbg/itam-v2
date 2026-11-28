"""Reachability adapter (icmp_tcp): parsing, honesty rules, polling the demo assets, real targets failing honestly, inventory. Rolled back (conftest.box)."""
import datetime as dt
import json

import pytest
from conftest import quiet_live_targets

from portal.app import auth, db, mon, mon_adapters, mon_collector, mon_inventory as inv, mon_reach, mon_transport

NOW = dt.datetime(2026, 11, 25, 12, 0, tzinfo=dt.timezone.utc)


def _doc(icmp=None, tcp=()):
    d = {"schema": 1, "collected_at": NOW.isoformat(), "tcp": list(tcp)}
    if icmp is not None:
        d["icmp"] = icmp
    return d


def _by(samples):
    return {(m, i): (v, q) for m, i, v, _, q in samples}


def test_an_echo_reply_is_reachable_with_its_round_trip():
    _, s = mon_reach.parse(_doc({"state": "responded", "rtt_ms": 0.7}), NOW)
    assert _by(s) == {("reachability", ""): (1.0, "ok"), ("reach_rtt", ""): (0.7, "ok")}


def test_silence_is_no_response_not_a_value_for_rtt():
    f, s = mon_reach.parse(_doc({"state": "no_response"}), NOW)
    assert _by(s) == {("reachability", ""): (0.0, "ok")} and f == {"icmp": "no_response"}


def test_a_refused_connect_still_proves_the_host_answered():
    f, s = mon_reach.parse(_doc({"state": "no_response"}, [{"port": 3389, "state": "closed", "rtt_ms": 0.9}]), NOW)
    got = _by(s)
    assert got[("reachability", "")][0] == 1.0 and got[("tcp_port", "3389")][0] == 0.0 and got[("reach_rtt", "")][0] == 0.9
    assert f["tcp_3389"] == "closed"


def test_a_port_with_no_answer_keeps_its_own_state():
    f, s = mon_reach.parse(_doc(None, [{"port": 22, "state": "no_response"}]), NOW)
    assert _by(s)[("reachability", "")][0] == 0.0 and f["tcp_22"] == "no_response" and "reach_rtt" not in {m for m, *_ in s}


def test_nothing_asked_is_unsupported_never_zero():
    _, s = mon_reach.parse(_doc({"error": "unsupported"}), NOW)
    assert _by(s) == {("reachability", ""): (None, "unsupported")}


@pytest.mark.parametrize("bad", [{"schema": 2}, [], "x", _doc({"state": "maybe"}), _doc(None, [{"port": 0, "state": "open"}]), _doc(None, [{"port": 22, "state": "weird"}]),
                                  _doc({"state": "responded", "rtt_ms": -1}), _doc({"state": "responded", "rtt_ms": True}), _doc(None, [{"port": 22, "state": "open"}] * 11)])
def test_hostile_or_broken_documents_are_rejected(bad):
    with pytest.raises(mon_reach.ParseError):
        mon_reach.parse(bad, NOW)


@pytest.mark.parametrize("b,ok", [({"tcp_ports": "22, 443"}, [22, 443]), ({"tcp_ports": [443, 22, 22]}, [22, 443]), ({"icmp": True}, [])])
def test_options_are_cleaned(b, ok):
    assert mon_reach.clean_options(b)["tcp_ports"] == ok


@pytest.mark.parametrize("b", [{"tcp_ports": "abc"}, {"tcp_ports": "0"}, {"tcp_ports": "65536"}, {"tcp_ports": list(range(1, 12))}, {"icmp": False}])
def test_bad_options_are_refused(b):
    with pytest.raises(ValueError):
        mon_reach.clean_options(b)


def test_metrics_are_declared_simulated_never_available():
    rows = [r for r in mon_adapters.matrix() if r["adapter"] == "icmp_tcp"]
    assert {r["metric"] for r in rows} == {"reachability", "reach_rtt", "tcp_port"} and {r["status"] for r in rows} == {"simulated"}


# ---------------------------------------------------------------- polling
def _targets(box):
    mon.set_mode("demo", "T")
    mon.ensure_sample_partitions(box, NOW.date(), 1)
    quiet_live_targets(box)
    box.execute("UPDATE mon.target SET last_poll_at = NULL, last_ok_at = NULL, last_error = NULL, consecutive_failures = 0")
    return {t["hostname"]: t for t in mon_collector.due_targets(box) if t["adapter"] == "icmp_tcp"}


def _got(box, t):
    box.execute("DELETE FROM mon.sample WHERE asset_id = %s", (t["asset_id"],))
    assert mon_collector.poll_target(box, t, NOW) is True
    return {r[0]: r[1] for r in box.execute("SELECT metric, value FROM mon.sample WHERE asset_id = %s", (t["asset_id"],)).fetchall()}


def test_every_demo_asset_has_a_reachability_target_and_tells_its_own_story(box):
    ts = _targets(box)
    assert set(ts) == set(mon_transport.REACH)
    assert _got(box, ts["DEMO-HV-01"])["reachability"] == 1.0
    db_ = _got(box, ts["DEMO-SRV-DB"])                       # drops echoes, answers TCP: reachable, and the port says why
    assert db_["reachability"] == 1.0 and db_["tcp_port@5986"] == 1.0
    old = _got(box, ts["DEMO-SRV-OLD"])                      # nothing answers: 0 = 'no response', and no round-trip invented
    assert old["reachability"] == 0.0 and "reach_rtt" not in old
    app = _got(box, ts["DEMO-VM-APP"])
    assert app["tcp_port@3389"] == 0.0 and app["reachability"] == 1.0
    assert box.execute("SELECT DISTINCT source FROM mon.sample WHERE metric = 'reachability' AND asset_id = %s", (ts["DEMO-HV-01"]["asset_id"],)).fetchall() == [("simulated",)]


def test_only_the_checks_asked_for_are_made(box):
    t = {**_targets(box)["DEMO-VM-APP"], "options": {"icmp": False, "tcp_ports": [5986]}}
    got = _got(box, t)
    assert "tcp_port@3389" not in got and got["tcp_port@5986"] == 1.0
    assert "reachability" in got and "reach_rtt" in got      # still answered, by TCP alone


def test_a_real_target_fails_honestly_and_sends_nothing(box):
    quiet_live_targets(box)      # only this test's own target may be due
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin, mgmt_addr) VALUES ('REAL-RCH','PHYSICAL_SERVER','CONFIGURED','10.0.0.9') RETURNING asset_id").fetchone()[0]
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled, options) VALUES (%s,'icmp_tcp',60,TRUE,'{\"icmp\": true, \"tcp_ports\": [22]}')", (a,))
    t = next(x for x in mon_collector.due_targets(box) if x["asset_id"] == a)
    assert mon_collector.poll_target(box, t, NOW) is False
    assert "not implemented" in box.execute("SELECT last_error FROM mon.target WHERE asset_id = %s", (a,)).fetchone()[0]
    assert box.execute("SELECT COUNT(*) FROM mon.sample WHERE asset_id = %s", (a,)).fetchone()[0] == 0


# ---------------------------------------------------------------- inventory
def _asset(box, atype="STORAGE"):
    return inv.add_asset({"hostname": "rch-1", "asset_type": atype, "mgmt_addr": "10.0.0.7"}, "T")


def test_any_asset_kind_can_be_checked_and_saves_switched_off_with_its_ports(box):
    tid = inv.save_target(_asset(box), {"adapter": "icmp_tcp", "interval_s": 60, "tcp_ports": "443, 22"}, "T")
    t = db.one("SELECT enabled, options, credential_ref FROM mon.target WHERE target_id = %s", [tid])
    assert t["enabled"] is False and t["options"] == {"icmp": True, "tcp_ports": [22, 443]} and t["credential_ref"] is None
    assert any(x["options"]["tcp_ports"] == [22, 443] for a in inv.inventory()["assets"] for x in a["targets"] if a["hostname"] == "RCH-1")          # stored in upper case (monitoring names follow the register rule)


def test_reachability_takes_no_credential_and_needs_no_safeguards_to_switch_on(box):
    aid = _asset(box)
    inv.add_credential({"ref_name": "rch-any-cred", "kind": "SNMP_V2C_COMMUNITY"}, "T")
    with pytest.raises(auth.AuthError):
        inv.save_target(aid, {"adapter": "icmp_tcp", "interval_s": 60, "credential_ref": "rch-any-cred"}, "T")
    tid = inv.save_target(aid, {"adapter": "icmp_tcp", "interval_s": 60, "tcp_ports": "22"}, "T")
    assert inv.set_enabled(tid, True, "T")["enabled"] is True


@pytest.mark.parametrize("b", [{"tcp_ports": "99999"}, {"tcp_ports": "x"}, {"icmp": False}])
def test_bad_ports_are_a_400(box, b):
    with pytest.raises(auth.AuthError) as e:
        inv.save_target(_asset(box), {"adapter": "icmp_tcp", "interval_s": 60, **b}, "T")
    assert e.value.status == 400


def test_re_saving_replaces_the_ports(box):
    aid = _asset(box)
    tid = inv.save_target(aid, {"adapter": "icmp_tcp", "interval_s": 60, "tcp_ports": "22"}, "T")
    inv.save_target(aid, {"adapter": "icmp_tcp", "interval_s": 120, "tcp_ports": "443"}, "T")
    assert db.one("SELECT options FROM mon.target WHERE target_id = %s", [tid])["options"]["tcp_ports"] == [443]
