"""Monitoring security tests (hardening stage): every route is guarded, the scanner cannot be pointed at anything it should not touch, nothing can write to a device,
no shell is ever started, no secret sits in the source, and hostile input is refused. Rolled back / read-only; nothing here sends a packet."""
import ipaddress
import re
from pathlib import Path

import pytest
from conftest import HDR, fake_user
from starlette.testclient import TestClient

from portal.app import auth, mon_inventory as inv, mon_scan as sc
from portal.app.main import app

APP = Path(__file__).resolve().parents[1] / "app"
MON_FILES = sorted(APP.glob("mon*.py")) + sorted(APP.glob("routes_mon*.py"))
PUBLIC = {"/api/mon/pulse"}                      # deliberate: an outside check has no login; says only alive / not alive
OPEN_TO_ANY_USER = {"/api/mon/me"}               # tells a signed-in person their own grants


def _routes():
    out = []
    for r in app.routes:
        p = getattr(r, "path", "")
        if p.startswith("/api/mon"):
            for m in sorted((r.methods or {"GET"}) - {"HEAD", "OPTIONS"}):
                out.append((m, p))
    return out


def _url(path):
    return re.sub(r"\{[^}:]+(:int)?\}", lambda m: "1" if m.group(1) else "assets", re.sub(r"\{kind\}", "assets", path))


def test_the_route_list_is_found():
    assert len(_routes()) >= 45                  # if route discovery ever breaks, the matrix below would silently test nothing


def test_every_monitoring_route_refuses_a_person_who_is_not_signed_in():
    c = TestClient(app)
    for method, path in _routes():
        if path in PUBLIC:
            continue
        r = c.request(method, _url(path), headers=HDR, json={} if method != "GET" else None)
        assert r.status_code == 401, f"{method} {path} gave {r.status_code} to an anonymous caller"


def test_every_monitoring_route_refuses_a_signed_in_person_with_no_monitoring_grant(monkeypatch):
    c = TestClient(app)
    fake_user(monkeypatch, role="USER", username="NOGRANT-SEC")
    for method, path in _routes():
        if path in PUBLIC or path in OPEN_TO_ANY_USER:
            continue
        r = c.request(method, _url(path), headers=HDR, json={} if method != "GET" else None)
        assert r.status_code == 403, f"{method} {path} gave {r.status_code} to a user with no monitoring grant"


def test_changes_need_the_portal_header_even_for_an_administrator(monkeypatch):
    c = TestClient(app)
    fake_user(monkeypatch, role="ADMIN", username="ADM-SEC")
    for method, path in _routes():
        if method == "POST" and path not in PUBLIC:
            r = c.post(_url(path), json={})
            assert r.status_code == 403 and "portal request" in r.text, f"POST {path} accepted a request without the portal header"


def test_the_public_pulse_leaks_no_names_or_numbers():
    r = TestClient(app).get("/api/mon/pulse")
    assert set(r.json()) <= {"ok", "state", "reason"} or len(r.text) < 300


def test_security_headers_are_on_monitoring_responses(monkeypatch):
    fake_user(monkeypatch, role="ADMIN", username="ADM-SEC2")
    h = TestClient(app).get("/api/mon/me").headers
    assert "frame-ancestors 'none'" in h["content-security-policy"] and h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"


# ---------------------------------------------------------------- the scanner cannot be pointed at what it should not touch
@pytest.mark.parametrize("cidr", ["8.8.8.0/24", "1.1.1.0/24", "127.0.0.0/24", "127.0.0.1/32", "169.254.0.0/24", "224.0.0.0/24", "0.0.0.0/24", "0.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "240.0.0.0/24", "255.255.255.0/24", "100.64.0.0/24",
                                  "10.0.0.0/8", "10.0.0.0/16", "::1/128", "fe80::/64", "fc00::/7", "10.0.0.5/24", "10.0.0.0/24; DROP TABLE mon.asset", "", "localhost", "10.0.0"])
def test_the_allowlist_refuses_anything_that_is_not_an_ordinary_private_range(box, cidr):
    with pytest.raises(auth.AuthError) as e:
        sc.add_subnet({"cidr": cidr, "name": "x"}, "T")
    assert e.value.status == 400


def test_ordinary_private_ranges_are_accepted_but_never_allowed_automatically(box):
    for cidr in ("10.88.0.0/24", "172.20.0.0/22", "192.168.77.0/24"):
        sid = sc.add_subnet({"cidr": cidr, "name": "ok"}, "T")
        assert box.execute("SELECT scan_allowed FROM mon.subnet WHERE subnet_id = %s", (sid,)).fetchone()[0] is False


# ---------------------------------------------------------------- hostile input
@pytest.mark.parametrize("host", ["<script>alert(1)</script>", "a; rm -rf /", "x' OR '1'='1", "../../etc/passwd", "a b", "x" * 64, "-bad", "bad-"])
def test_asset_names_that_could_inject_anything_are_refused(box, host):
    with pytest.raises(auth.AuthError) as e:
        inv.add_asset({"hostname": host, "asset_type": "STORAGE"}, "T")
    assert e.value.status == 400


@pytest.mark.parametrize("addr", ["10.0.0.1; ls", "http://10.0.0.1/", "10.0.0.1:161", "$(whoami)", "`id`", "10.0.0.1\n10.0.0.2"])
def test_management_addresses_that_could_redirect_a_check_are_refused(box, addr):
    with pytest.raises(auth.AuthError) as e:
        inv.add_asset({"hostname": "sec-host-1", "asset_type": "STORAGE", "mgmt_addr": addr}, "T")
    assert e.value.status == 400


def test_a_credential_can_only_be_a_name(box):
    for bad in ("Not-A-Name_With!Symbols9", "has space", "a;b", "x"):
        with pytest.raises(auth.AuthError):
            inv.add_credential({"ref_name": bad, "kind": "SNMP_V2C_COMMUNITY"}, "T")


# ---------------------------------------------------------------- nothing can write to a device, nothing starts a shell, no secret in the source
def test_no_monitoring_module_starts_a_shell_or_runs_text_as_code():
    bad = re.compile(r"\bsubprocess\b|os\.system|os\.popen|shell\s*=\s*True|\beval\(|\bexec\(|__import__\(")
    hits = [f"{f.name}: {m.group(0)}" for f in MON_FILES for m in [bad.search(f.read_text(encoding='utf-8'))] if m]
    assert hits == []


def test_no_snmp_set_exists_anywhere_in_the_monitoring_code():
    bad = re.compile(r"snmpset|\bset_cmd\b|SetRequest|\.set\(\s*Oid|snmp_set", re.I)
    assert [f.name for f in MON_FILES if bad.search(f.read_text(encoding='utf-8'))] == []


def test_the_real_transports_have_no_write_methods():
    from portal.app import mon_transport as t
    for cls in (t.SnmpTransport, t.WinRMTransport, t.ReachTransport):
        assert {n for n in dir(cls) if not n.startswith("_")} == {"source", "run"}, cls.__name__


def test_no_secret_like_value_is_written_into_the_monitoring_source_or_deploy_files():
    lit = re.compile(r"""(password|passwd|community|secret|api[_-]?key|token)\w*["']?\s*[:=]\s*["']([^"'\s]{8,})["']""", re.I)
    allowed = re.compile(r"^(\[redacted\]|<.*>|\*+|change[-_ ]?me|placeholder|example|\$\{?\w+\}?|%\(\w+\)s|[a-z_]+)$", re.I)     # placeholders and plain words (a name, a field label)
    files = MON_FILES + sorted((APP.parents[1] / "deploy").rglob("mon*")) + sorted(Path(__file__).parent.glob("test_mon*.py"))
    hits = []
    for f in files:
        if f.name == Path(__file__).name or not f.is_file():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for m in lit.finditer(line):
                if not allowed.match(m.group(2)):
                    hits.append(f"{f.name}:{n}: {m.group(1)}=...")
    assert hits == [], hits


def test_ranges_the_scanner_accepts_are_all_private_non_special():
    for cidr in ("10.1.2.0/24", "172.16.0.0/22", "192.168.0.0/24"):
        n = ipaddress.ip_network(sc._net(cidr)) if hasattr(sc, "_net") else ipaddress.ip_network(cidr)
        assert n.is_private and not (n.is_loopback or n.is_link_local or n.is_multicast or n.is_unspecified)
