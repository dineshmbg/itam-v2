"""Monitoring inventory from the ITAM asset register: which records are offered, adding them (checks created OFF), sites from location codes, the single
On/Off switch, differences from the register, and permissions. Made-up register records in a rolled-back transaction (conftest.box); the register is only read."""
import asyncio
import types

import pytest

from portal.app import auth, db, mon, mon_inventory as inv

ALL = {k: True for k in mon.SNMP_SAFEGUARDS}


def _reg(box, key, cls, typ, host, ip="10.250.0.1", loc="ZZ_TEST_LOC", make="CISCO", status="IN_USE", mgmt=None, current=1):
    box.execute("""INSERT INTO asset (asset_key, asset_class, asset_type, hostname, ip_address, mgmt_ip, location_code, make, model, asset_status, is_current)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'M-1',%s,%s)""", (key, cls, typ, host, ip, mgmt, loc, make, status, current))


def _offered(**kw):
    return {r["asset_key"]: r for r in inv.register_candidates(**kw)}


def test_only_servers_real_switches_and_routers_in_use_are_offered(box):
    _reg(box, "ZZT-SRV", "SERVER", "SERVER", "zzt-srv-1")
    _reg(box, "ZZT-VM", "SERVER", "VM SERVER", "zzt-vm-1")
    _reg(box, "ZZT-SW", "SWITCH", "L2 SWITCH", "zzt-sw-1")
    _reg(box, "ZZT-RT", "ROUTER", "ROUTER", "zzt-rt-1")
    _reg(box, "ZZT-SFP", "SWITCH", "SFP", "zzt-sfp-1")
    _reg(box, "ZZT-HUB", "SWITCH", "HUB", "zzt-hub-1")
    _reg(box, "ZZT-COMP", "SERVER", "SERVER COMPONENT", "zzt-comp-1")
    _reg(box, "ZZT-SPARE", "SERVER", "SERVER", "zzt-spare-1", status="NOT_IN_USE")
    _reg(box, "ZZT-OLD", "ROUTER", "ROUTER", "zzt-old-1", current=0)
    got = _offered(site="ZZ_TEST_LOC")
    assert set(got) == {"ZZT-SRV", "ZZT-VM", "ZZT-SW", "ZZT-RT"}
    assert got["ZZT-SRV"]["checks"] == ["Ping/TCP", "Windows"] and got["ZZT-SW"]["checks"] == ["Ping/TCP", "SNMP"]
    assert set(_offered(site="ZZ_TEST_LOC", kind="ROUTER")) == {"ZZT-RT"} and set(_offered(q="zzt-vm")) == {"ZZT-VM"}


def test_management_ip_wins_and_problems_are_explained(box):
    _reg(box, "ZZT-A", "ROUTER", "ROUTER", "zzt-a", ip="10.250.0.2", mgmt="10.250.9.2")
    _reg(box, "ZZT-B", "ROUTER", "ROUTER", "zzt-b", ip="not an ip")
    _reg(box, "ZZT-C", "ROUTER", "ROUTER", "bad name!", ip="10.250.0.4")
    got = _offered(site="ZZ_TEST_LOC")
    assert got["ZZT-A"]["address"] == "10.250.9.2" and got["ZZT-A"]["problem"] is None
    assert "IP address" in got["ZZT-B"]["problem"]
    assert got["ZZT-C"]["name"] == "ZZT-C" and got["ZZT-C"]["problem"] is None        # an unusable host name falls back to the register's asset key


def test_adding_links_the_record_makes_the_site_and_creates_checks_switched_off(box):
    _reg(box, "ZZT-SRV", "SERVER", "VM SERVER", "zzt-srv-1", loc="ZZ_TEST_SITE_A")
    _reg(box, "ZZT-DL", "SWITCH", "L2 SWITCH", "zzt-dlink-1", make="D-LINK")
    out = inv.add_from_register(["ZZT-SRV", "ZZT-DL", "ZZT-NOPE"], "T")
    assert [a["asset_key"] for a in out["added"]] == ["ZZT-SRV", "ZZT-DL"] and out["skipped"][0]["asset_key"] == "ZZT-NOPE"
    a = db.one("SELECT asset_type, origin, mgmt_addr, itam_asset_key, site_id FROM mon.asset WHERE itam_asset_key = 'ZZT-SRV'")
    assert (a["asset_type"], a["origin"], a["mgmt_addr"]) == ("VIRTUAL_MACHINE", "CONFIGURED", "10.250.0.1")
    assert db.one("SELECT location_code FROM mon.site WHERE site_id = %s", [a["site_id"]])["location_code"] == "ZZ_TEST_SITE_A"
    t = {r["adapter"]: r["enabled"] for r in db.query("SELECT adapter, enabled FROM mon.target t JOIN mon.asset m USING (asset_id) WHERE m.itam_asset_key = 'ZZT-SRV'")}
    assert t == {"icmp_tcp": False, "windows": False}
    dl = {r["adapter"] for r in db.query("SELECT adapter FROM mon.target t JOIN mon.asset m USING (asset_id) WHERE m.itam_asset_key = 'ZZT-DL'")}
    assert dl == {"icmp_tcp"}                                                          # an unmanaged make gets ping/TCP only, no SNMP
    again = inv.add_from_register(["ZZT-SRV"], "T")
    assert again["added"] == [] and again["skipped"][0]["why"] == "already in monitoring"
    assert next(x for x in inv.locations() if x["location_code"] == "ZZ_TEST_SITE_A") == {"location_code": "ZZ_TEST_SITE_A", "in_register": 1, "in_monitoring": 1, "monitoring_on": 0}


def test_choosing_nothing_is_refused(box):
    with pytest.raises(auth.AuthError):
        inv.add_from_register([], "T")


def _added(box, key="ZZT-RT", cls="ROUTER", typ="ROUTER", host="zzt-rt-1", **kw):
    _reg(box, key, cls, typ, host, **kw)
    return inv.add_from_register([key], "T")["added"][0]["asset_id"]


def test_on_switches_on_what_is_ready_and_says_why_the_rest_is_not(box):
    aid = _added(box)
    out = inv.set_asset_monitoring(aid, True, "T")
    assert out["on"] == ["icmp_tcp"] and out["not_ready"][0]["adapter"] == "snmp" and "credential" in out["not_ready"][0]["why"]
    assert next(x for x in inv.locations() if x["location_code"] == "ZZ_TEST_LOC")["monitoring_on"] == 1
    off = inv.set_asset_monitoring(aid, False, "T")
    assert off["monitoring"] is False and db.one("SELECT bool_or(enabled) b FROM mon.target WHERE asset_id = %s", [aid])["b"] is False


def test_snmp_still_needs_its_credential_and_all_four_safeguards(box):
    aid = _added(box)
    inv.add_credential({"ref_name": "zzt-snmp", "kind": "SNMP_V2C_COMMUNITY"}, "T")
    tid = db.one("SELECT target_id FROM mon.target WHERE asset_id = %s AND adapter = 'snmp'", [aid])["target_id"]
    inv.save_target(aid, {"adapter": "snmp", "credential_ref": "zzt-snmp", "interval_s": 300}, "T")
    assert "safeguards" in inv.set_asset_monitoring(aid, True, "T")["not_ready"][0]["why"]
    inv.set_safeguards(tid, {**ALL, "confirm": True}, "T")
    assert sorted(inv.set_asset_monitoring(aid, True, "T")["on"]) == ["icmp_tcp", "snmp"]


def test_on_is_refused_with_the_reason_when_nothing_can_start(box):
    aid = _added(box)
    box.execute("UPDATE asset SET asset_status = 'NOT_IN_USE' WHERE asset_key = 'ZZT-RT'")
    with pytest.raises(auth.AuthError) as e:
        inv.set_asset_monitoring(aid, True, "T")
    assert "not in use" in str(e.value) and db.one("SELECT bool_or(enabled) b FROM mon.target WHERE asset_id = %s", [aid])["b"] is False


def test_bulk_turns_on_the_ready_ones_and_reports_the_rest(box):
    a1 = _added(box)
    a2 = _added(box, key="ZZT-RT2", host="zzt-rt-2")
    box.execute("UPDATE mon.asset SET lifecycle = 'RETIRED' WHERE asset_id = %s", (a2,))
    out = inv.set_many([a1, a2], True, "T")
    assert [d["asset_id"] for d in out["done"]] == [a1] and out["refused"][0]["asset_id"] == a2 and "retired" in out["refused"][0]["why"]


def test_differences_from_the_register_are_shown_and_can_be_taken_over(box):
    aid = _added(box)
    assert next(a for a in inv.inventory()["assets"] if a["asset_id"] == aid)["register"] is None
    box.execute("UPDATE asset SET ip_address = '10.250.0.99', location_code = 'ZZ_TEST_MOVED' WHERE asset_key = 'ZZT-RT'")
    reg = next(a for a in inv.inventory()["assets"] if a["asset_id"] == aid)["register"]
    assert reg == {"gone": False, "differs": ["address", "site"]}
    out = inv.sync_from_register(aid, "T")
    assert out["after"]["mgmt_addr"] == "10.250.0.99" and next(a for a in inv.inventory()["assets"] if a["asset_id"] == aid)["register"] is None


def test_a_record_gone_from_the_register_retires_monitoring_on_sync_and_deletes_nothing(box):
    aid = _added(box)
    inv.set_asset_monitoring(aid, True, "T")
    box.execute("UPDATE asset SET is_current = 0 WHERE asset_key = 'ZZT-RT'")
    assert next(a for a in inv.inventory()["assets"] if a["asset_id"] == aid)["register"]["gone"] is True
    assert inv.sync_from_register(aid, "T")["retired"] is True
    a = db.one("SELECT lifecycle FROM mon.asset WHERE asset_id = %s", [aid])
    assert a["lifecycle"] == "RETIRED" and db.one("SELECT bool_or(enabled) b FROM mon.target WHERE asset_id = %s", [aid])["b"] is False


def test_the_register_itself_is_never_changed(box):
    _reg(box, "ZZT-RT", "ROUTER", "ROUTER", "zzt-rt-1")
    before = db.one("SELECT * FROM asset WHERE asset_key = 'ZZT-RT'")
    aid = inv.add_from_register(["ZZT-RT"], "T")["added"][0]["asset_id"]
    inv.set_asset_monitoring(aid, True, "T")
    inv.sync_from_register(aid, "T")
    assert db.one("SELECT * FROM asset WHERE asset_key = 'ZZT-RT'") == before


def test_new_routes_need_the_configure_grant():
    from portal.app import routes_mon_inventory as r
    req = types.SimpleNamespace(state=types.SimpleNamespace(user={"username": "NOBODY-HERE", "role": "USER", "state": "ok"}, body={}), path_params={"asset_id": 1},
                                query_params={}, client=None, headers={})
    for fn in (r.register_list, r.register_add, r.asset_sync, r.asset_monitoring, r.many_monitoring):
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(req))
        assert e.value.status == 403, fn.__name__
