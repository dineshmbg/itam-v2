"""Network scanner: probe options, port states, status rules, Layer-2 (MAC) honesty, the worker with real-probe logic on FAKE network functions,
partial results, time budget, device detail, exports (formula escaping) and the export permission.
Nothing here touches a network: probes are fakes, and the only real socket is a listener on this PC's own loopback address."""
import asyncio
import csv
import io
import json
import socket
import types

import pytest

from portal.app import auth, mon, mon_inventory, mon_netscan as ns, mon_scan as sc

NET = "10.77.8.0/24"


@pytest.fixture
def rng(box):
    box.execute("UPDATE mon.scan SET state = 'cancelled' WHERE state IN ('running','paused')")
    box.execute("UPDATE mon.scan_exclusion SET active = FALSE")
    box.execute("INSERT INTO portal_setting (key, value, updated_by) VALUES ('mon_mode', '{\"mode\": \"live\"}'::jsonb, 'T') ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value")
    sid = sc.add_subnet({"cidr": NET, "name": "lab"}, "T")
    sc.set_allowed(sid, True, "T")
    sc.set_active_allowed(sid, True, "T")
    return sid


def fake_probe(opts, up=(), refused=(), names=None, macs=None, icmp_ok=True):
    """A RealProbe whose network functions are fakes: `up` answers ICMP and has port 22 open; `refused` refuses every port."""
    def icmp(a):
        return ("reply", 0.5) if str(a) in up and icmp_ok else ("no_reply", None)

    def tcp(a, p):
        if str(a) in up:
            return ("open", 0.4) if p == 22 else ("closed", 0.3)
        if str(a) in refused:
            return "closed", 0.3
        return "filtered", None

    def dns(a):
        return ((names or {}).get(str(a)), "resolved") if str(a) in (names or {}) else (None, "not_resolved")
    return sc.RealProbe(opts, tcp_fn=tcp, icmp_fn=icmp, dns_fn=dns, nets=[__import__("ipaddress").ip_network(NET)], table=macs or {})


def _run(box, probe, **kw):
    return sc.work(box, probe=probe, sleep=lambda s: None, **kw)


# ---------------------------------------------------------------- options
def test_port_presets_and_custom_lists_are_validated():
    assert ns.clean_options({})["tcp_ports"] == ns.PRESETS["common"]
    assert ns.clean_options({"preset": "custom", "tcp_ports": "443, 22;22 80"})["tcp_ports"] == [22, 80, 443]
    for bad in ({"preset": "custom", "tcp_ports": "0"}, {"preset": "custom", "tcp_ports": "65536"}, {"preset": "custom", "tcp_ports": "ssh"}, {"preset": "custom", "tcp_ports": ""},
                {"preset": "custom", "tcp_ports": ",".join(map(str, range(1, 34)))}, {"preset": "all"}, {"preset": "none", "icmp": False}):
        with pytest.raises(ValueError):
            ns.clean_options(bad)


def test_a_full_port_scan_is_never_offered():
    assert all(len(v) <= ns.MAX_PORTS for v in ns.PRESETS.values()) and ns.MAX_PORTS < 100


# ---------------------------------------------------------------- one port, honestly
def test_open_and_closed_on_this_pcs_own_loopback_address():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    try:
        assert ns.tcp("127.0.0.1", port)[0] == "open"
    finally:
        srv.close()
    # nothing listens any more: refused, so the host IS there (Windows retries a refused connect for ~2 s; Linux, where the collector runs, answers at once)
    assert ns.tcp("127.0.0.1", port, timeout=5)[0] == "closed"


def test_a_timeout_is_filtered_never_closed():
    def silent(addr):
        raise socket.timeout()
    assert ns.tcp("10.0.0.1", 80, connect=silent) == ("filtered", None)
    assert ns.tcp("10.0.0.1", 80, connect=lambda a: 10060)[0] == "filtered"
    assert ns.tcp("10.0.0.1", 80, connect=lambda a: 10065)[0] == "unknown"      # host unreachable from here: no conclusion


@pytest.mark.parametrize("icmp,ports,want", [
    ("reply", [], "reachable"), ("no_reply", [{"state": "closed"}], "reachable"), ("no_reply", [{"state": "filtered"}], "no_response"),
    ("unsupported", [], "unknown"), ("unsupported", [{"state": "unknown"}], "unknown"), ("not_checked", [{"state": "filtered"}], "no_response")])
def test_status_rules(icmp, ports, want):
    assert ns.classify(icmp, ports) == want


# ---------------------------------------------------------------- Layer 2
ROUTE = """Iface	Destination	Gateway 	Flags	RefCnt	Use	Metric	Mask		MTU	Window	IRTT
eth0	00000000	0108A8C0	0003	0	0	0	00000000	0	0	0
eth0	0008A8C0	00000000	0001	0	0	0	00FFFFFF	0	0	0
"""
ARP = """IP address       HW type     Flags       HW address            Mask     Device
192.168.8.20     0x1         0x2         aa:bb:cc:dd:ee:20     *        eth0
192.168.8.21     0x1         0x0         00:00:00:00:00:00     *        eth0
192.168.8.1      0x1         0x2         aa:bb:cc:dd:ee:01     *        eth0
"""


def test_mac_only_on_the_collectors_own_network_never_the_gateways():
    nets, table = ns.on_link_networks(ROUTE), ns.neighbour_table(ARP)
    assert [str(n) for n in nets] == ["192.168.8.0/24"] and "192.168.8.21" not in table          # incomplete entries are not evidence
    assert ns.mac_for("192.168.8.20", nets, table) == ("AA:BB:CC:DD:EE:20", "collector ARP table")
    mac, why = ns.mac_for("10.20.0.5", nets, table)                                                # routed: the table would only hold the gateway
    assert mac is None and "routed" in why
    assert ns.mac_for("192.168.8.30", nets, table)[0] is None
    assert ns.mac_for("192.168.8.20", nets, None)[1].startswith("unavailable")


# ---------------------------------------------------------------- the worker with the real probe logic on fake functions
def test_active_scan_stores_ports_names_macs_and_never_invents_silent_devices(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/29", "method": "active", "preset": "custom", "tcp_ports": "22,80"}, "T")
    assert p["ports"] == [{"port": 22, "service": "ssh"}, {"port": 80, "service": "http"}]
    probe = fake_probe(p["options"], up={"10.77.8.2"}, refused={"10.77.8.3"}, names={"10.77.8.2": "lab-sw.example"}, macs={"10.77.8.2": "AA:00:00:00:00:02"})
    _run(box, probe, collector="test-collector")
    res = sc.query(sid)
    r = {x["addr"]: x for x in res["rows"]}
    assert r["10.77.8.2"]["status"] == "reachable" and r["10.77.8.2"]["open_ports"] == [22] and r["10.77.8.2"]["hostname"] == "lab-sw.example"
    assert r["10.77.8.2"]["mac"] == "AA:00:00:00:00:02" and r["10.77.8.2"]["mac_source"] == "collector ARP table"
    assert r["10.77.8.3"]["status"] == "reachable" and r["10.77.8.3"]["open_ports"] == [] and r["10.77.8.3"]["hostname_source"] == "not_resolved"
    assert r["10.77.8.4"]["status"] == "no_response" and r["10.77.8.4"]["hostname"] is None and r["10.77.8.4"]["mac"] is None
    assert all(x["vlan"] is None and x["connection"] == "unknown" and "no switch" in x["vlan_source"] for x in res["rows"])
    assert [x["addr"] for x in sc.query(sid, devices_only=True)["rows"]] == ["10.77.8.2", "10.77.8.3"]      # silent new addresses are only counted
    assert res["counts"] == {"reachable": 2, "no_response": 4}
    d = sc.detail(sid)
    assert d["state"] == "done" and d["collector_id"] == "test-collector" and d["started_at"] is not None
    states = {x["port"]: x["state"] for x in sc.device(sid, "10.77.8.4")["ports"]}
    assert states == {22: "filtered", 80: "filtered"}                                                       # filtered, not closed


def test_unreachable_needs_a_device_known_before_and_a_working_run(box, rng):
    opts = ns.clean_options({"preset": "custom", "tcp_ports": "22"})
    first, _ = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(opts, up={"10.77.8.1"}))
    second, _ = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(opts, up=set()))
    r = {x["addr"]: x["status"] for x in sc.query(second)["rows"]}
    assert r == {"10.77.8.1": "unreachable", "10.77.8.2": "no_response"}
    box.execute("UPDATE mon.scan SET state = 'failed' WHERE scan_id = %s", (second,))                   # a failed run proves nothing
    assert {x["addr"]: x["status"] for x in sc.query(second)["rows"]}["10.77.8.1"] == "unknown"


def test_cancelled_scan_keeps_partial_results_marked_partial(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/28", "method": "active", "preset": "none"}, "T")
    _run(box, fake_probe(p["options"], up={"10.77.8.1"}), max_addresses=5)
    sc.control(sid, "cancel", "T")
    assert _run(box, fake_probe(p["options"])) == 0
    d = sc.detail(sid)
    assert d["state"] == "cancelled" and d["partial"] is True and d["done_count"] == 5


def test_the_time_budget_hands_the_rest_to_the_next_cycle(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/28", "method": "active", "preset": "none"}, "T")
    ticks = iter(range(0, 10_000, 30))                                         # every reading of the clock is 30 s later
    n = _run(box, fake_probe(p["options"]), clock=lambda: next(ticks), budget_s=20)
    assert 0 < n < 14 and sc.detail(sid)["state"] == "running"
    _run(box, fake_probe(p["options"]))
    assert sc.detail(sid)["state"] == "done" and sc.detail(sid)["done_count"] == 14


def test_a_probe_that_crashes_on_one_address_records_unknown_and_carries_on(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "none"}, "T")

    class Flaky:
        def probe(self, a):
            if str(a) == "10.77.8.1":
                raise RuntimeError("boom")
            return ("responded", 1.0)
    _run(box, Flaky())
    r = {x["addr"]: x for x in sc.query(sid)["rows"]}
    assert r["10.77.8.1"]["status"] == "unknown" and r["10.77.8.1"]["detail"] == "RuntimeError" and r["10.77.8.2"]["status"] == "reachable"


def test_a_large_scope_needs_explicit_confirmation(rng):
    b = {"subnet_id": rng, "method": "active", "preset": "custom", "tcp_ports": ",".join(map(str, range(1000, 1020)))}
    assert sc.plan(b)["needs_confirmation"] is True
    with pytest.raises(auth.AuthError) as e:
        sc.launch(b, "T")
    assert e.value.status == 409
    assert sc.launch({**b, "confirmed": True}, "T")[0]


def test_filters_search_sort_and_paging_keep_counts_accurate(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/28", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(p["options"], up={"10.77.8.2", "10.77.8.9"}, names={"10.77.8.9": "printer-9.example"}))
    assert sc.query(sid, port=22)["total"] == 2 and sc.query(sid, q="printer")["total"] == 1
    assert [r["addr"] for r in sc.query(sid, within="10.77.8.8/29", statuses=["reachable"])["rows"]] == ["10.77.8.9"]
    page = sc.query(sid, limit=5, offset=5)
    assert page["total"] == 14 and len(page["rows"]) == 5 and sum(page["counts"].values()) == 14
    assert sc.query(sid, sort="status")["rows"][0]["status"] == "no_response"
    for bad in ({"statuses": ["down"]}, {"within": "nonsense"}, {"port": "ssh"}, {"sort": "evil"}):
        with pytest.raises(auth.AuthError):
            sc.query(sid, **bad)


def test_device_detail_keeps_earlier_observations_apart_and_only_proposes_matches(box, rng):
    a = mon_inventory.add_asset({"hostname": "lab-sw", "asset_type": "NETWORK_DEVICE", "mgmt_addr": "10.77.8.1"}, "T")
    opts = ns.clean_options({"preset": "custom", "tcp_ports": "22"})
    first, _ = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(opts, up={"10.77.8.1"}, macs={"10.77.8.1": "AA:00:00:00:00:01"}))
    second, _ = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(opts, up={"10.77.8.1"}, macs={"10.77.8.1": "AA:00:00:00:00:99"}))          # a different MAC: kept, not merged
    d = sc.device(second, "10.77.8.1")
    assert d["mac"] == "AA:00:00:00:00:99" and [h["mac"] for h in d["history"]] == ["AA:00:00:00:00:01"]
    assert d["probes"]["icmp"]["result"] == "reply" and d["ports"][0]["service"] == "ssh"
    assert any(m["source"] == "Monitoring inventory" and m["hostname"].upper() == "LAB-SW" for m in d["matches"])
    assert box.execute("SELECT hostname, mgmt_addr FROM mon.asset WHERE asset_id = %s", (a,)).fetchone() == ("LAB-SW", "10.77.8.1")   # nothing changed
    with pytest.raises(auth.AuthError):
        sc.device(second, "10.77.9.1")


# ---------------------------------------------------------------- export
def test_exports_escape_formulas_and_carry_the_scan_metadata(box, rng):
    sid, p = sc.launch({"subnet_id": rng, "cidr": "10.77.8.0/30", "method": "active", "preset": "custom", "tcp_ports": "22"}, "T")
    _run(box, fake_probe(p["options"], up={"10.77.8.1"}, names={"10.77.8.1": "=HYPERLINK(\"http://x\")"}))
    data, mime, name, meta = sc.export(sid, "csv", {"devices_only": True})
    text = data.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    assert name == f"network_scan_{sid}.csv" and ["Range", "10.77.8.0/30"] in rows
    host = rows[rows.index(next(r for r in rows if r and r[0] == "IP address")) + 1][2]
    assert host.startswith("'=")                                                    # never runs as a formula
    j = json.loads(sc.export(sid, "json", {})[0])
    assert j["scan"]["cidr"] == "10.77.8.0/30" and len(j["rows"]) == 2 and "password" not in json.dumps(j).lower()
    x = sc.export(sid, "xlsx", {})
    assert x[0][:2] == b"PK" and x[2].endswith(".xlsx")
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(x[0]))["Devices"]
    cells = [c.value for row in ws.iter_rows() for c in row]
    assert not any(isinstance(v, str) and v.startswith("=") for v in cells)
    with pytest.raises(auth.AuthError):
        sc.export(sid, "exe", {})


def test_export_and_active_permission_need_their_grants(monkeypatch):
    from portal.app import routes_mon_scan as r
    user = {"username": "NOBODY-HERE", "role": "USER", "state": "ok"}
    req = types.SimpleNamespace(state=types.SimpleNamespace(user=user, body={}), path_params={"subnet_id": 1, "scan_id": 1, "addr": "10.0.0.1"}, query_params={}, client=None, headers={})
    monkeypatch.setattr(mon, "direct_grants", lambda u: {"view", "scan"})                     # may look and scan, may not export or allow probes
    for fn in (r.scan_export, r.subnet_active):
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(req))
        assert e.value.status == 403, fn.__name__
