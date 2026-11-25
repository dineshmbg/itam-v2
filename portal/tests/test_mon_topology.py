"""Topology map from evidence: confirmed vs one-sided links, unknown neighbours, stale, uplink vs access-port sightings, demo/live apart, permission. Rolled back (conftest.box)."""
import datetime as dt
import json

from portal.app import mon, mon_topology

NOW = dt.datetime(2026, 11, 25, 12, 0, tzinfo=dt.timezone.utc)


def _asset(box, host, typ, addr=None, demo=False):
    return box.execute("INSERT INTO mon.asset (hostname, asset_type, mgmt_addr, origin, is_demo) VALUES (%s,%s,%s,%s,%s) RETURNING asset_id",
                       (host, typ, addr, "DEMO" if demo else "CONFIGURED", demo)).fetchone()[0]


def _ev(box, a, kind, key, local_if, remote, detail, seen=NOW):
    box.execute("INSERT INTO mon.evidence (asset_id, kind, key, local_if, remote, detail, source, first_seen, last_seen) VALUES (%s,%s,%s,%s,%s,%s::jsonb,'t',%s,%s)",
                (a, kind, key, local_if, remote, json.dumps(detail), seen, seen))


def _build(box, monkeypatch, demo=False, now=NOW):
    from portal.app import db
    monkeypatch.setattr(db, "query", lambda sql, params=None: [dict(zip([d.name for d in c.description], r)) for c in [box.execute(sql, params)] for r in c.fetchall()])
    return mon_topology.build(demo, now)


def _link(t, a, b):
    return next(l for l in t["links"] if {l["from"], l["to"]} == {a, b})


def test_both_ends_reporting_is_confirmed_one_end_is_not(box, monkeypatch):
    s1, s2, s3 = (_asset(box, h, "NETWORK_DEVICE") for h in ("TOPO-S1", "TOPO-S2", "TOPO-S3"))
    _ev(box, s1, "lldp", "k1", "ge-0/0/1", "TOPO-S2", {"port_id": "ge-0/0/9"})
    _ev(box, s2, "lldp", "k2", "ge-0/0/9", "topo-s1", {"port_id": "ge-0/0/1"})       # name match is case-insensitive
    _ev(box, s1, "cdp", "k3", "ge-0/0/2", "TOPO-S3", {"port_id": "x"})                 # S3 says nothing back
    t = _build(box, monkeypatch)
    assert _link(t, f"a{s1}", f"a{s2}")["confirmed"] is True and len(t["links"]) >= 2
    one = _link(t, f"a{s1}", f"a{s3}")
    assert one["confirmed"] is False and one["via"] == ["cdp"]


def test_a_neighbour_that_is_not_in_the_inventory_is_shown_as_such(box, monkeypatch):
    s = _asset(box, "TOPO-S4", "NETWORK_DEVICE")
    _ev(box, s, "lldp", "k", "xe-0/1/0", "MYSTERY-SW", {"port_id": "p"})
    t = _build(box, monkeypatch)
    n = next(n for n in t["nodes"] if n["label"] == "MYSTERY-SW")
    assert n["managed"] is False and _link(t, f"a{s}", n["id"])["confirmed"] is False
    assert t["summary"]["unmanaged_neighbours"] >= 1


def test_old_evidence_is_labelled_stale_not_removed(box, monkeypatch):
    s = _asset(box, "TOPO-S5", "NETWORK_DEVICE")
    _ev(box, s, "lldp", "k", "p", "TOPO-OLD", {}, seen=NOW - dt.timedelta(hours=5))
    t = _build(box, monkeypatch)
    assert next(l for l in t["links"] if l["from"] == f"a{s}")["stale"] is True


def test_mac_on_an_uplink_is_not_placed_on_the_port_and_inventory_is_matched_by_address(box, monkeypatch):
    s = _asset(box, "TOPO-S6", "NETWORK_DEVICE")
    srv = _asset(box, "TOPO-SRV", "PHYSICAL_SERVER", "10.9.9.9")
    _ev(box, s, "lldp", "k", "xe-1", "TOPO-OTHER", {})
    _ev(box, s, "mac", "m1|1", "xe-1", "02:00:00:00:00:01", {"vlan": 1})
    _ev(box, s, "mac", "m2|10", "ge-1", "02:00:00:00:00:02", {"vlan": 10})
    _ev(box, s, "mac", "m3|10", "ge-2", "02:00:00:00:00:03", {"vlan": 10})
    _ev(box, s, "arp", "a1", "ge-1", "10.9.9.9", {"mac": "02:00:00:00:00:02"})
    t = _build(box, monkeypatch)
    ep = {e["mac"]: e for e in t["endpoints"] if e["switch"] == "TOPO-S6"}
    assert ep["02:00:00:00:00:01"]["placement"] == "via uplink"
    assert ep["02:00:00:00:00:02"]["placement"] == "access port" and ep["02:00:00:00:00:02"]["name"] == "TOPO-SRV" and ep["02:00:00:00:00:02"]["in_inventory"]
    assert ep["02:00:00:00:00:03"]["in_inventory"] is False and ep["02:00:00:00:00:03"]["ip"] is None      # unknown device: no invented name or address


def test_demo_and_live_are_kept_apart_and_retired_assets_left_out(box, monkeypatch):
    d = _asset(box, "TOPO-DEMO-SW", "NETWORK_DEVICE", demo=True)
    r = _asset(box, "TOPO-RETIRED", "NETWORK_DEVICE")
    box.execute("UPDATE mon.asset SET lifecycle = 'RETIRED' WHERE asset_id = %s", (r,))
    live = {n["label"] for n in _build(box, monkeypatch, demo=False)["nodes"]}
    demo = {n["label"] for n in _build(box, monkeypatch, demo=True)["nodes"]}
    assert "TOPO-DEMO-SW" in demo and "TOPO-DEMO-SW" not in live and "TOPO-RETIRED" not in live | demo


def test_the_route_needs_the_view_grant():
    import asyncio
    import types

    import pytest

    from portal.app import auth, routes_mon_topology as r
    req = types.SimpleNamespace(state=types.SimpleNamespace(user={"username": "NOBODY-HERE", "role": "USER", "state": "ok"}, body={}), path_params={}, client=None, headers={})
    with pytest.raises(auth.AuthError) as e:
        asyncio.run(r.topology(req))
    assert e.value.status == 403
