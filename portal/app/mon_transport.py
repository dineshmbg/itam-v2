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


def _wave(host, now, period_min, amp):
    """Deterministic ripple, so repeated polls differ but tests are repeatable."""
    seed = sum(map(ord, host))
    return amp * math.sin((now.timestamp() / 60 / period_min) + seed)


class SimTransport:
    source = "simulated"

    def run(self, target, script, now):
        if target.get("adapter") == "hyperv":
            return _hyperv(target, now)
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



def for_target(target):
    return SimTransport() if target["is_demo"] else WinRMTransport()

