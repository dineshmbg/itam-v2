"""Monitoring subnet scanner: allowlist, exclusions, dry-run, one scan at a time, pause/cancel/resume, evidence scans, simulated probing, reconcile, compare.
Rolled back (conftest.box). Whatever the dev database already holds must not matter."""
import asyncio
import types

import pytest

from portal.app import auth, db, mon, mon_inventory, mon_scan as sc

NET = "10.77.5.0/24"


@pytest.fixture
def scan(box):
    """A clean slate inside the rolled-back transaction: no other scan active, no exclusions, live mode, one allowed range."""
    box.execute("UPDATE mon.scan SET state = 'cancelled' WHERE state IN ('running','paused')")
    box.execute("UPDATE mon.scan_exclusion SET active = FALSE")
    box.execute("INSERT INTO portal_setting (key, value, updated_by) VALUES ('mon_mode', '{\"mode\": \"live\"}'::jsonb, 'T') ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value")
    sid = sc.add_subnet({"cidr": NET, "name": "test range"}, "T")
    return sid


def _allow(sid, on=True, active=True):
    sc.set_allowed(sid, on, "T")
    sc.set_active_allowed(sid, on and active, "T")


def _plan(sid, **kw):
    return sc.plan({"subnet_id": sid, **kw})


class Spy:
    simulated = True

    def __init__(self, answers=()):
        self.seen, self.answers = [], set(answers)

    def probe(self, addr):
        self.seen.append(str(addr))
        return ("responded", 1.0) if str(addr) in self.answers else ("no_response", None)


def _run(box, probe=None, **kw):
    return sc.work(box, probe=probe, sleep=lambda s: None, **kw)


def _state(box, sid):
    return box.execute("SELECT state, note FROM mon.scan WHERE scan_id = %s", (sid,)).fetchone()


# ---------------------------------------------------------------- what may ever be listed
@pytest.mark.parametrize("cidr", ["8.8.8.0/24", "1.1.1.1/32", "127.0.0.0/24", "169.254.1.0/24", "224.0.0.0/24", "0.0.0.0/8", "fe80::/64", "10.0.0.5/24", "nonsense", "", "10.0.0.0/8", "10.0.0.0/21"])
def test_only_private_strict_ranges_of_sane_size_can_be_listed(scan, cidr):
    with pytest.raises(auth.AuthError) as e:
        sc.add_subnet({"cidr": cidr, "name": "x"}, "T")
    assert e.value.status in (400, 409)


def test_a_new_range_is_not_allowed_and_cannot_be_scanned(scan):
    assert db.one("SELECT scan_allowed FROM mon.subnet WHERE subnet_id = %s", [scan])["scan_allowed"] is False
    with pytest.raises(auth.AuthError) as e:
        _plan(scan)
    assert e.value.status == 403


def test_range_outside_the_allowed_one_is_refused(scan):
    _allow(scan)
    for bad in ("10.77.6.0/24", "10.77.0.0/16", "8.8.8.0/24"):
        with pytest.raises(auth.AuthError):
            _plan(scan, cidr=bad)
    assert _plan(scan, cidr="10.77.5.0/28")["addresses"] == 14


def test_duplicate_range_is_a_conflict(scan):
    with pytest.raises(auth.AuthError) as e:
        sc.add_subnet({"cidr": NET, "name": "again"}, "T")
    assert e.value.status == 409


# ---------------------------------------------------------------- dry-run
def test_dry_run_counts_exactly_and_touches_nothing(scan):
    _allow(scan)
    sc.add_exclusion({"cidr": "10.77.5.0/29", "reason": "printers"}, "T")
    sc.add_exclusion({"cidr": "10.77.5.200", "reason": "fragile"}, "T")
    before = db.one("SELECT COUNT(*) n FROM mon.scan")["n"]
    p = _plan(scan, method="active", rate_pps=10)
    assert (p["addresses"], p["excluded"], p["to_check"]) == (254, 7 + 1, 246)      # .1-.7 inside the /29 host range, plus .200
    assert p["estimated_seconds"] == 25 and p["sends_traffic"] is True
    assert db.one("SELECT COUNT(*) n FROM mon.scan")["n"] == before
    assert _plan(scan, method="evidence")["sends_traffic"] is False


@pytest.mark.parametrize("b", [{"rate_pps": 0}, {"rate_pps": 51}, {"rate_pps": "fast"}, {"method": "stealth"}])
def test_dry_run_rejects_bad_settings(scan, b):
    _allow(scan)
    with pytest.raises(auth.AuthError):
        _plan(scan, **b)


# ---------------------------------------------------------------- one scan at a time, controls
def test_only_one_scan_active_and_controls_follow_the_state_machine(scan):
    _allow(scan)
    sid, _ = sc.launch({"subnet_id": scan, "method": "evidence"}, "T")
    with pytest.raises(auth.AuthError) as e:
        sc.launch({"subnet_id": scan, "method": "evidence"}, "T")
    assert e.value.status == 409
    assert sc.control(sid, "pause", "T")["state"] == "paused"
    with pytest.raises(auth.AuthError):
        sc.control(sid, "pause", "T")
    assert sc.control(sid, "resume", "T")["state"] == "running"
    assert sc.control(sid, "cancel", "T")["state"] == "cancelled"
    with pytest.raises(auth.AuthError):
        sc.control(sid, "resume", "T")
    sc.launch({"subnet_id": scan, "method": "evidence"}, "T")        # the slot is free again


# ---------------------------------------------------------------- the worker
def test_nothing_happens_when_no_scan_is_running(box, scan):
    assert _run(box) == 0


def test_active_scan_never_calls_the_probe_for_an_excluded_address(box, scan):
    _allow(scan)
    sid, _ = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/29", "method": "active"}, "T")
    sc.add_exclusion({"cidr": "10.77.5.3", "reason": "added after launch"}, "T")       # exclusions are re-checked per address, not just at launch
    spy = Spy({"10.77.5.2"})
    _run(box, spy)
    assert "10.77.5.3" not in spy.seen and len(spy.seen) == 5
    r = {x[0]: x[1] for x in box.execute("SELECT host(addr), state FROM mon.scan_result WHERE scan_id = %s", (sid,)).fetchall()}
    assert r["10.77.5.3"] == "excluded" and r["10.77.5.2"] == "responded"
    assert r["10.77.5.1"] == "no_response"                                            # never 'down'
    assert _state(box, sid)[0] == "done"


def test_allowlist_removal_stops_the_scan_before_anything_is_probed(box, scan):
    _allow(scan)
    sid, _ = sc.launch({"subnet_id": scan, "method": "active"}, "T")
    _allow(scan, False)
    spy = Spy()
    assert _run(box, spy) == 0 and spy.seen == []
    assert _state(box, sid)[0] == "failed" and "allowlist" in _state(box, sid)[1]


def test_active_probes_need_their_own_permission_at_launch_and_every_cycle(box, scan):
    _allow(scan, active=False)
    with pytest.raises(auth.AuthError) as e:
        _plan(scan, method="active")
    assert e.value.status == 403 and "Active probes are not allowed" in str(e.value)
    assert _plan(scan, method="evidence")["sends_traffic"] is False                 # evidence needs only the allowlist
    sc.set_active_allowed(scan, True, "T")
    sid, _ = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/29", "method": "active"}, "T")
    sc.set_active_allowed(scan, False, "T")                                         # switched off after launch: nothing is sent
    spy = Spy()
    assert _run(box, spy) == 0 and spy.seen == []
    st = _state(box, sid)
    assert st[0] == "failed" and "Nothing was sent" in st[1]
    assert box.execute("SELECT COUNT(*) FROM mon.scan_result WHERE scan_id = %s", (sid,)).fetchone()[0] == 0


def test_cancel_stops_mid_scan_and_pause_then_resume_continues_without_reprobing(box, scan):
    _allow(scan)
    sid, _ = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/28", "method": "active"}, "T")

    class Stopper(Spy):
        def probe(self, addr):
            if len(self.seen) == 3:
                box.execute("UPDATE mon.scan SET state = 'paused' WHERE scan_id = %s", (sid,))
            return super().probe(addr)

    first = Stopper()
    n = _run(box, first)
    assert 3 <= n <= sc.CHECK_EVERY and _state(box, sid)[0] == "paused"
    assert _run(box, Spy()) == 0                                           # paused: nothing moves
    sc.control(sid, "resume", "T")
    second = Spy()
    _run(box, second)
    assert not set(first.seen) & set(second.seen)                          # resumed where it stopped
    assert len(first.seen) + len(second.seen) == 14 and _state(box, sid)[0] == "done"


def test_evidence_scan_reads_address_tables_and_sends_nothing(box, scan):
    _allow(scan)
    a = mon_inventory.add_asset({"hostname": "ev-sw", "asset_type": "NETWORK_DEVICE", "mgmt_addr": "10.77.5.1"}, "T")
    box.execute("INSERT INTO mon.evidence (asset_id, kind, key, remote, detail, source, first_seen, last_seen) VALUES (%s,'arp','10.77.5.9|aa','10.77.5.9','{\"mac\": \"aa:bb\"}'::jsonb,'t',now(),now())", (a,))
    sid, p = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/28", "method": "evidence"}, "T")
    assert p["sends_traffic"] is False
    _run(box)
    r = {x["addr"]: x for x in sc.results(sid)}
    assert r["10.77.5.9"]["state"] == "seen" and r["10.77.5.9"]["mac"] == "AA:BB" and "ARP table reported" in r["10.77.5.9"]["mac_source"] and r["10.77.5.9"]["hostname"] is None
    assert r["10.77.5.2"]["state"] == "not_seen"
    assert [x["addr"] for x in sc.results(sid, unmanaged=True)] == ["10.77.5.9"]       # seen but not in the inventory


def test_compare_with_the_previous_scan_says_appeared_and_no_longer_answering(box, scan):
    _allow(scan)
    a = mon_inventory.add_asset({"hostname": "ev-sw", "asset_type": "NETWORK_DEVICE", "mgmt_addr": "10.77.5.1"}, "T")
    ins = "INSERT INTO mon.evidence (asset_id, kind, key, remote, detail, source, first_seen, last_seen) VALUES (%s,'arp',%s,%s,'{}'::jsonb,'t',now(),now())"
    box.execute(ins, (a, "10.77.5.4|x", "10.77.5.4"))
    first, _ = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/28", "method": "evidence"}, "T")
    _run(box)
    box.execute("DELETE FROM mon.evidence WHERE asset_id = %s", (a,))
    box.execute(ins, (a, "10.77.5.6|x", "10.77.5.6"))
    second, _ = sc.launch({"subnet_id": scan, "cidr": "10.77.5.0/28", "method": "evidence"}, "T")
    _run(box)
    c = sc.detail(second)["compared_with"]
    assert c["scan_id"] == first and c["appeared"] == ["10.77.5.6"] and c["no_longer_answering"] == ["10.77.5.4"]


def test_demo_network_is_simulated_and_kept_apart_from_live(box, scan):
    mon.set_mode("demo", "T")
    demo = sc.subnets(True)
    assert [s["cidr"] for s in demo] == [sc.DEMO_CIDR] and demo[0]["scan_allowed"]
    sid, _ = sc.launch({"subnet_id": demo[0]["subnet_id"], "cidr": "192.0.2.0/26", "method": "active"}, "T")
    _run(box)
    r = {x["addr"]: x["state"] for x in sc.results(sid)}
    assert r["192.0.2.11"] == "responded" and r["192.0.2.50"] == "responded" and r["192.0.2.13"] == "no_response"
    rows = {x["addr"]: x for x in sc.results(sid)}
    assert rows["192.0.2.11"]["hostname"].endswith(".example") and rows["192.0.2.11"]["hostname_source"] == "simulated DNS"
    assert rows["192.0.2.13"]["hostname"] is None and rows["192.0.2.13"]["mac"] is None             # silence gets no invented details
    mon.set_mode("live", "T")
    with pytest.raises(auth.AuthError) as e:
        sc.detail(sid)
    assert e.value.status == 404
    assert sid not in [s["scan_id"] for s in sc.scans(False)]


def test_exclusions_are_switched_off_never_deleted(scan):
    eid = sc.add_exclusion({"cidr": "10.77.5.0/30", "reason": "x"}, "T")
    assert sc.set_exclusion_active(eid, False, "T")["active"] is False
    assert db.one("SELECT COUNT(*) n FROM mon.scan_exclusion WHERE exclusion_id = %s", [eid])["n"] == 1
    with pytest.raises(auth.AuthError):
        sc.add_exclusion({"cidr": "8.8.8.8", "reason": "public"}, "T")


# ---------------------------------------------------------------- permissions
def test_allowlist_needs_admin_and_launch_needs_scan(box, monkeypatch):
    from portal.app import routes_mon_scan as r
    user = {"username": "NOBODY-HERE", "role": "USER", "state": "ok"}
    req = types.SimpleNamespace(state=types.SimpleNamespace(user=user, body={}), path_params={"subnet_id": 1, "exclusion_id": 1, "scan_id": 1}, client=None, headers={})
    changing = (r.subnet_add, r.subnet_allow, r.exclusion_add, r.exclusion_toggle, r.scan_plan, r.scan_launch, r.scan_pause, r.scan_resume, r.scan_cancel, r.overview, r.scan_detail, r.scan_results)
    for fn in changing:
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(req))
        assert e.value.status == 403, fn.__name__
    monkeypatch.setattr(mon, "direct_grants", lambda u: {"scan", "configure"})         # scan (and so view) but not admin
    with pytest.raises(auth.AuthError):
        asyncio.run(r.subnet_allow(req))
    with pytest.raises(auth.AuthError):
        asyncio.run(r.exclusion_add(req))
