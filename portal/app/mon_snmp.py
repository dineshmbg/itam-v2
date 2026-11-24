"""SNMP adapter for Juniper / Cisco switches and routers (SNMPv2c): a read-only guard, a strict parser for a NORMALISED walk document, rates derived from
counters, and the neighbour / address-table evidence the topology and subnet pages will use.

What is and is not here:
  - There is NO write path. Only GET, GETNEXT and GETBULK exist (READ_ONLY_OPERATIONS); anything else is refused before it could be sent.
  - The real SNMP transport is NOT implemented (mon_transport.SnmpTransport fails honestly). The document layout below is what it must produce from
    IF-MIB (64-bit counters), ENTITY / vendor health MIBs, LLDP-MIB, CISCO-CDP-MIB, BRIDGE / Q-BRIDGE and ipNetToMedia. That OID-to-document step is the part
    that must be proven on a real device in the production stage; everything here is tested on SYNTHETIC documents only.
  - SNMPv2c is clear text. A target is only polled after four safeguards are confirmed (unique community, read-only view, collector-only source address,
    isolated management network); the database refuses to enable it otherwise, and the collector checks again before it sends anything.
  - Everything a device says about itself (names, descriptions, neighbours) is untrusted text: control characters are removed and lengths are limited.
"""
import datetime as dt
import ipaddress
import math
import re

from .mon import SNMP_SAFEGUARDS
from .mon_windows import ParseError, _num, _when

READ_ONLY_OPERATIONS = ("GET", "GETNEXT", "GETBULK")
IF_NAME = re.compile(r"^[A-Za-z0-9/:._-]{1,64}$")
MAC = re.compile(r"^[0-9a-fA-F]{2}([:-]?[0-9a-fA-F]{2}){5}$")
MAX_INTERFACES, MAX_NEIGHBOURS, MAX_ARP, MAX_MAC = 1024, 512, 5000, 5000
MAX_GAP_BEATS = 5                 # a gap longer than this many intervals: no rate (the counters may have been reset or the device unreachable)
HEALTH_UNIT = {"device_cpu_pct": "%", "device_memory_pct": "%"}


def assert_read_only(operation):
    """Called before any request is built. SET (or anything unknown) is refused, in any spelling."""
    if str(operation).strip().upper() not in READ_ONLY_OPERATIONS:
        raise PermissionError(f"SNMP operation {operation!r} is not allowed: this portal only reads.")


def missing_safeguards(safeguards):
    """Which of the four safeguards are not confirmed (empty list = all confirmed)."""
    sg = safeguards or {}
    return [k for k in SNMP_SAFEGUARDS if sg.get(k) is not True]


def scrub(text):
    """An error message must never carry a community string, whatever library produced it."""
    return re.sub(r"(?i)(community(?:\s+string)?\s*[=:]?\s*)(\S+)", r"\1[hidden]", str(text))


def clean(s, n=120):
    """Untrusted device text: printable characters only, bounded."""
    return "".join(ch for ch in str(s) if ch.isprintable())[:n].strip()


def script_for(options):
    """What the real transport has to read (a description, not a command): kept here so the contract is in one place."""
    return "snmp:ifmib-hc+entity+vendor-health+lldp+cdp+bridge+arp (read-only)"


def rate(prev, cur, dt_s):
    """Per-second rate from two counter readings, or None. A counter that went DOWN was reset (device restart): no rate this round, never a negative or a giant number."""
    if dt_s is None or dt_s <= 0 or prev is None or cur is None or cur < prev:
        return None
    return (cur - prev) / dt_s


def _mac(s):
    s = str(s)
    if not MAC.fullmatch(s):
        raise ParseError("Unexpected MAC address")
    h = re.sub(r"[^0-9a-fA-F]", "", s).lower()
    return ":".join(h[i:i + 2] for i in range(0, 12, 2))


def _ip(s):
    try:
        return str(ipaddress.ip_address(str(s)))
    except ValueError:
        raise ParseError("Unexpected IP address") from None


def _d(x):
    if not isinstance(x, dict):
        raise ParseError("Unexpected list entry")
    return x


def _list(doc, key, cap):
    v = doc.get(key)
    if v is None or (isinstance(v, dict) and "error" in v):
        return None, ("denied" if isinstance(v, dict) and v.get("error") == "denied" else "unsupported")
    if not isinstance(v, list) or len(v) > cap:
        raise ParseError(f"Unexpected {key} list")
    return v, "ok"


def process(doc, now, state, interval_s):
    """-> (facts, samples, evidence, new_state).
    samples: [(metric, instance, value or None, unit, quality)]   evidence: [{kind, key, local_if, remote, detail}]
    state: {ts, uptime, c: {ifname: [in_octets, out_octets, in_errors, out_errors]}} from the previous poll, or None."""
    import json
    if isinstance(doc, (str, bytes)):
        try:
            doc = json.loads(doc)
        except ValueError:
            raise ParseError("The device returned no valid document") from None
    if not isinstance(doc, dict) or doc.get("schema") != 1 or not isinstance(doc.get("system"), dict):
        raise ParseError("Unexpected document layout")
    facts, out, ev = {}, [], []
    sysd = doc["system"]
    facts["snmp_sysname"], facts["snmp_descr"], facts["snmp_vendor"] = clean(sysd.get("name"), 80), clean(sysd.get("descr"), 200), clean(sysd.get("vendor"), 30)
    uptime = _num(sysd.get("uptime_s"), "uptime")
    out.append(("uptime", "", uptime, "seconds", "ok"))
    bits = doc.get("counter_bits")
    facts["snmp_counter_bits"] = str(bits)
    stamp = _when(doc.get("collected_at"), "collected_at") if doc.get("collected_at") else now
    prev = state or {}
    prev_ts = dt.datetime.fromisoformat(prev["ts"]) if prev.get("ts") else None
    gap = None if prev_ts is None else (stamp - prev_ts).total_seconds()
    usable_prev = bool(prev.get("c")) and gap is not None and 0 < gap <= MAX_GAP_BEATS * interval_s and uptime >= (prev.get("uptime") or 0)
    new_c = {}

    ifs, q = _list(doc, "interfaces", MAX_INTERFACES)
    if ifs is None:
        out.append(("interface_state", "", None, "state", q))
    else:
        facts["snmp_interfaces"] = str(len(ifs))
        for i in map(_d, ifs):
            name = str(i.get("name") or "")
            if not IF_NAME.fullmatch(name):
                raise ParseError("Unexpected interface name")
            admin_down = str(i.get("admin")) != "up"
            out.append(("interface_state", name, 2.0 if admin_down else 1.0 if str(i.get("oper")) == "up" else 0.0, "state", "ok"))
            if bits != 64:
                continue                                        # only 64-bit (HC) counters are trusted; 32-bit ones wrap in seconds on fast links
            cur = [int(_num(i.get(k), k)) for k in ("in_octets", "out_octets", "in_errors", "out_errors")]
            new_c[name] = cur
            p = prev.get("c", {}).get(name)
            if not usable_prev or p is None:
                continue
            r = [rate(a, b, gap) for a, b in zip(p, cur)]
            speed = i.get("speed_mbps")
            if r[0] is not None and r[1] is not None and isinstance(speed, (int, float)) and speed > 0 and not isinstance(speed, bool) and math.isfinite(speed):
                out.append(("interface_utilisation", name, max(r[0], r[1]) * 8 / (speed * 1e6) * 100, "%", "ok"))
            if r[2] is not None and r[3] is not None:
                out.append(("interface_errors", name, r[2] + r[3], "count/s", "ok"))
        if bits != 64:
            out.append(("interface_utilisation", "", None, "%", "unsupported"))

    h = doc.get("health")
    if not isinstance(h, dict) or "error" in h:
        for m, u in (("device_cpu_pct", "%"), ("device_memory_pct", "%")):
            out.append((m, "", None, u, "denied" if isinstance(h, dict) and h.get("error") == "denied" else "unsupported"))
    else:
        for key, m in (("cpu_pct", "device_cpu_pct"), ("memory_pct", "device_memory_pct")):
            if h.get(key) is not None:
                out.append((m, "", _num(h[key], key), "%", "ok"))
        for key, m, unit in (("temperatures", "device_temperature", "celsius"), ("supplies", "device_power_fan_state", "state"), ("fans", "device_power_fan_state", "state")):
            items = h.get(key) or []
            if not isinstance(items, list) or len(items) > 128:
                raise ParseError(f"Unexpected {key} list")
            for it in map(_d, items):
                nm = clean(it.get("name"), 40)
                if not nm or "@" in nm:
                    raise ParseError("Unexpected sensor name")
                inst = {"supplies": "psu:", "fans": "fan:"}.get(key, "") + nm
                out.append((m, inst, _num(it.get("celsius"), "temperature") if key == "temperatures" else (1.0 if it.get("ok") is True else 0.0), unit, "ok"))

    def evid(kind, doc_key, cap, fn):
        lst, status = _list(doc, doc_key, cap)
        facts[f"evidence_{kind}"] = status                       # says plainly when a device could not give this (unsupported / denied)
        for it in map(_d, lst or []):
            ev.append({"kind": kind, **fn(it)})
    evid("lldp", "lldp", MAX_NEIGHBOURS, lambda n: {"key": f"{clean(n.get('local_if'), 64)}|{clean(n.get('chassis_id'), 64)}|{clean(n.get('port_id'), 64)}", "local_if": clean(n.get("local_if"), 64),
                                                              "remote": clean(n.get("sys_name") or n.get("chassis_id"), 80), "detail": {"chassis_id": clean(n.get("chassis_id"), 64), "port_id": clean(n.get("port_id"), 64)}})
    evid("cdp", "cdp", MAX_NEIGHBOURS, lambda n: {"key": f"{clean(n.get('local_if'), 64)}|{clean(n.get('device_id'), 64)}|{clean(n.get('port_id'), 64)}", "local_if": clean(n.get("local_if"), 64),
                                                             "remote": clean(n.get("device_id"), 80), "detail": {"port_id": clean(n.get("port_id"), 64), "platform": clean(n.get("platform"), 60)}})
    evid("arp", "arp", MAX_ARP, lambda a: {"key": f"{_ip(a.get('ip'))}|{_mac(a.get('mac'))}", "local_if": clean(a.get("if"), 64), "remote": _ip(a.get("ip")), "detail": {"mac": _mac(a.get("mac"))}})
    evid("mac", "mac_table", MAX_MAC, lambda m: {"key": f"{_mac(m.get('mac'))}|{int(_num(m.get('vlan'), 'vlan'))}", "local_if": clean(m.get("port"), 64), "remote": _mac(m.get("mac")), "detail": {"vlan": int(_num(m.get("vlan"), "vlan"))}})
    for e in ev:
        if not e["key"].strip("|"):
            raise ParseError("Empty evidence entry")
    new_state = {"ts": stamp.isoformat(), "uptime": uptime, "c": new_c}
    return facts, out, ev, new_state
