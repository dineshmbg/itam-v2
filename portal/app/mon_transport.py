"""How a collection script reaches a host. Two kinds:

  SimTransport    - SYNTHETIC answers for the flagged demo assets only. Lets the whole portal be built and tested with no server involved.
  WinRMTransport  - the real thing (read-only, HTTPS, dedicated account). NOT implemented yet: it is built and validated in the production stage,
                    against one named host, with the owner's authorisation. Until then a real (non-demo) target fails honestly with that message.

`for_target` never gives a real asset the simulator, and never gives a demo asset the real transport.
"""
import datetime as dt
import json
import math


class TransportError(Exception):
    pass


class SnmpTransport:
    """The real SNMPv2c reader. NOT implemented. When it is, it may only issue GET / GETNEXT / GETBULK (mon_snmp.assert_read_only) and gets the community
    from a Podman secret named by the target's credential reference - never from the database, a URL or a log."""
    source = "snmp"

    def run(self, target, script, now):
        raise TransportError("The SNMP transport is not implemented yet (it is validated against a real device in the production stage).")


class ReachTransport:
    """The real ICMP / TCP-connect checker. NOT implemented: the first packet it sends must be to one named host, with the owner's authorisation."""
    source = "reach"

    def run(self, target, script, now):
        raise TransportError("The reachability transport is not implemented yet (it is validated against a real host in the production stage).")


class WinRMTransport:
    source = "winrm"

    def run(self, target, script, now):
        raise TransportError("The WinRM transport is not implemented yet (it is validated against a real host in the production stage).")


# hostname -> how the fake host behaves. Fictional names only (DEMO-...).
PROFILES = {
    "DEMO-HV-01": {"caption": "Microsoft Windows Server 2022 Standard", "version": "10.0.20348", "cpus": 32, "mem_gb": 256, "disks": {"C:": 480, "D:": 4000}, "base": 38, "boot_days": 41},
    "DEMO-VM-APP": {"caption": "Microsoft Windows Server 2019 Standard", "version": "10.0.17763", "cpus": 8, "mem_gb": 32, "disks": {"C:": 120, "E:": 500}, "base": 22, "boot_days": 9, "pending_reboot": True},
    # an older host that refuses some questions: shows 'permission denied' / 'unsupported' instead of zeros
    "DEMO-SRV-DB": {"caption": "Microsoft Windows Server 2016 Standard", "version": "10.0.14393", "cpus": 16, "mem_gb": 128, "disks": {"C:": 200, "F:": 2000}, "base": 55, "boot_days": 120, "cpu_denied": True, "no_latency": True},
    # always unreachable: shows a failing poll, back-off and 'no data', never a made-up value
    "DEMO-SRV-OLD": {"down": True},
}


# DEMO-HV-01's guests: (name, state, cpu %, memory GB, memory demand share, oldest checkpoint age in days or None, replication health or None)
HYPERV_VMS = {
    "DEMO-HV-01": [("DEMO-VM-APP", "Running", 24, 32, 0.62, None, "Normal"), ("DEMO-VM-TEST", "Off", 0, 8, 0, None, None),
                   ("DEMO-VM-OLD", "Running", 11, 16, 0.4, 45, "Warning")],
}


# DEMO host -> (ICMP rtt ms or None = no reply, {port: (state, rtt ms)}). DEMO-SRV-DB drops echoes yet answers TCP; DEMO-SRV-OLD says nothing at all.
REACH = {
    "DEMO-HV-01": (0.7, {5986: ("open", 1.1)}),
    "DEMO-VM-APP": (0.9, {5986: ("open", 1.3), 3389: ("closed", 0.9)}),
    "DEMO-SRV-DB": (None, {5986: ("open", 2.4)}),
    "DEMO-SRV-OLD": (None, {5986: ("no_response", None)}),
    "DEMO-SW-CORE": (0.5, {22: ("open", 0.8), 443: ("closed", 0.6)}),
}


def _reach(target, script, now):
    if target["hostname"] not in REACH:
        raise TransportError("No simulated reachability profile for this demo host.")
    rtt, ports = REACH[target["hostname"]]
    doc = {"schema": 1, "collected_at": now.isoformat(),
           "icmp": {"state": "responded", "rtt_ms": round(rtt + abs(_wave(target["hostname"], now, 6, 0.2)), 2)} if rtt is not None else {"state": "no_response"}}
    want = json.loads(script)         # only what the target asked for: a check nobody asked for is absent from the document
    if not want["icmp"]:
        del doc["icmp"]
    doc["tcp"] = [{"port": p, "state": s, **({"rtt_ms": r} if r is not None else {})} for p, (s, r) in ports.items() if p in want["tcp_ports"]]
    return json.dumps(doc)


def _wave(host, now, period_min, amp):
    """Deterministic ripple, so repeated polls differ but tests are repeatable."""
    seed = sum(map(ord, host))
    return amp * math.sin((now.timestamp() / 60 / period_min) + seed)


class SimTransport:
    source = "simulated"

    def run(self, target, script, now):
        if target.get("adapter") == "hyperv":
            return _hyperv(target, now)
        if target.get("adapter") == "snmp":
            return _snmp(target, now)
        if target.get("adapter") == "icmp_tcp":
            return _reach(target, script, now)
        p = PROFILES.get(target["hostname"])
        if p is None:
            raise TransportError("No simulated profile for this demo host.")
        if p.get("down"):
            raise TransportError("Timed out connecting to the host (simulated).")
        gb = 1024 ** 3
        used_frac = min(0.95, max(0.05, 0.45 + _wave(target["hostname"], now, 90, 0.05)))
        doc = {
            "schema": 1, "collected_at": now.isoformat(),
            "os": {"caption": p["caption"], "version": p["version"], "last_boot": (now - dt.timedelta(days=p["boot_days"], hours=3)).isoformat()},
            "cpu": {"error": "denied"} if p.get("cpu_denied") else {"load_pct": round(max(1, min(99, p["base"] + _wave(target["hostname"], now, 7, 12))), 1), "logical": p["cpus"]},
            "memory": {"total_bytes": p["mem_gb"] * gb, "free_bytes": int(p["mem_gb"] * gb * (1 - used_frac))},
            "disks": [{"mount": m, "size_bytes": s * gb, "free_bytes": int(s * gb * (0.62 - i * 0.2 + _wave(target["hostname"], now, 600, 0.01)))} for i, (m, s) in enumerate(p["disks"].items())],
            "disk_latency_ms": {"error": "unsupported"} if p.get("no_latency") else round(abs(4 + _wave(target["hostname"], now, 11, 3)), 2),
            "services": [{"name": n, "state": "Running"} for n in (target.get("options") or {}).get("services", [])],
            "pending_reboot": bool(p.get("pending_reboot")),
        }
        return json.dumps(doc)


def _hyperv(target, now):
    if target["hostname"] not in HYPERV_VMS:
        raise TransportError("This simulated host is not a Hyper-V host.")
    day = dt.timedelta(days=1)
    vms = []
    for name, st, cpu, assigned_gb, demand_frac, ckpt_days, rep in HYPERV_VMS[target["hostname"]]:
        vm = {"name": name, "state": st, "cpu_assigned": 4, "cpu_used_pct": round(max(0, cpu + _wave(name, now, 9, 6)), 1),
              "memory_assigned_bytes": assigned_gb * 1024 ** 3, "memory_demand_bytes": int(assigned_gb * 1024 ** 3 * demand_frac),
              "oldest_checkpoint": (now - ckpt_days * day).isoformat() if ckpt_days else None, "replication": rep}
        vms.append(vm)
    return json.dumps({"schema": 1, "collected_at": now.isoformat(), "host": {"logical_processors": 32, "memory_total_bytes": 256 * 1024 ** 3}, "vms": vms})



# DEMO-SW-CORE: (port, admin, oper, speed Mb/s, in Mb/s, out Mb/s, input errors per second)
SWITCHES = {
    "DEMO-SW-CORE": [("ge-0/0/0", "up", "up", 1000, 300, 120, 0), ("ge-0/0/1", "up", "up", 1000, 50, 600, 0), ("ge-0/0/2", "up", "up", 1000, 10, 10, 2),
                     ("ge-0/0/3", "up", "down", 1000, 0, 0, 0), ("ge-0/0/4", "down", "down", 1000, 0, 0, 0), ("ge-0/0/5", "up", "up", 1000, 1, 1, 0),
                     ("xe-0/1/0", "up", "up", 10000, 2000, 1500, 0), ("ae0", "up", "up", 20000, 3000, 4000, 0)],
}


def _snmp(target, now):
    ports = SWITCHES.get(target["hostname"])
    if ports is None:
        raise TransportError("This simulated host is not a network device.")
    t = now.timestamp()
    ifs = [{"name": n, "admin": a, "oper": o, "speed_mbps": sp, "in_octets": int(i * 1e6 / 8 * t), "out_octets": int(u * 1e6 / 8 * t), "in_errors": int(e * t), "out_errors": 0}
           for n, a, o, sp, i, u, e in ports]
    mac = lambda n: "02:00:00:00:00:%02x" % n
    return json.dumps({
        "schema": 1, "collected_at": now.isoformat(), "counter_bits": 64,
        "system": {"name": target["hostname"].lower(), "descr": "Juniper Networks, Inc. (simulated switch)", "vendor": "juniper", "uptime_s": 87 * 86400 + 3600},
        "interfaces": ifs,
        "health": {"cpu_pct": round(14 + _wave(target["hostname"], now, 5, 6), 1), "memory_pct": 38.0, "temperatures": [{"name": "Routing Engine", "celsius": 41}, {"name": "PSU 0", "celsius": 36}],
                   "supplies": [{"name": "0", "ok": True}, {"name": "1", "ok": True}], "fans": [{"name": "Tray 0", "ok": True}]},
        "lldp": [{"local_if": "ge-0/0/0", "chassis_id": mac(11), "port_id": "ens1", "sys_name": "DEMO-HV-01"}, {"local_if": "xe-0/1/0", "chassis_id": mac(99), "port_id": "xe-0/1/1", "sys_name": "DEMO-SW-EDGE"}],
        "cdp": {"error": "unsupported"},
        "arp": [{"ip": "192.0.2.11", "mac": mac(11), "if": "ge-0/0/0"}, {"ip": "192.0.2.12", "mac": mac(12), "if": "ge-0/0/1"}, {"ip": "192.0.2.21", "mac": mac(21), "if": "ge-0/0/0"}],
        "mac_table": [{"mac": mac(11), "vlan": 10, "port": "ge-0/0/0"}, {"mac": mac(21), "vlan": 10, "port": "ge-0/0/0"}, {"mac": mac(12), "vlan": 20, "port": "ge-0/0/1"}, {"mac": mac(99), "vlan": 1, "port": "xe-0/1/0"}],
    })


def for_target(target):
    if target["is_demo"]:
        return SimTransport()
    return {"snmp": SnmpTransport, "icmp_tcp": ReachTransport}.get(target.get("adapter"), WinRMTransport)()

