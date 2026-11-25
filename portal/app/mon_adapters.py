"""What each monitoring adapter WILL be able to collect, declared in one place. The Monitoring > Coverage page is generated from this list, so it can
never claim more than the code declares.
A row is "simulated" once it is built and tested on SYNTHETIC data only, and becomes "available" only after it has been validated against a real host or
device (the production stage, docs/monitoring-portal/06-implementation-plan.md). Nothing is "available" yet."""

STATUSES = ("planned", "simulated", "available")

# adapter: (label, how it reads, permissions it needs, phase that delivers it)
ADAPTERS = {
    "windows": ("Windows Server", "WinRM over HTTPS, read-only CIM/PowerShell queries", "Dedicated read-only account (Performance Monitor Users, Remote Management Users, WMI read)", "P2"),
    "hyperv": ("Hyper-V", "WinRM over HTTPS, read-only Hyper-V queries", "Read-only Hyper-V role on each host", "P2"),
    "snmp": ("Juniper / Cisco (SNMPv2c)", "SNMP GET/GETBULK only - never SET. Clear text on the wire", "Unique community in a read-only view, polled only from the collector's address", "P4"),
    "icmp_tcp": ("Reachability", "ICMP echo and TCP connect", "None; the collector container must be allowed to send them", "P2"),
    "tls_dns_ntp": ("Certificates, DNS, time", "TLS handshake, DNS lookup, NTP offset", "None", "P3"),
}

# (adapter, metric, unit, default interval seconds, limits worth knowing)
CAPABILITIES = [
    ("windows", "cpu_utilisation", "%", 60, "Per-core detail not collected"),
    ("windows", "memory_used", "bytes", 60, ""),
    ("windows", "disk_free", "bytes", 300, "Per volume"),
    ("windows", "disk_latency", "ms", 60, "Needs performance counters; not on every 2012 host"),
    ("windows", "nic_throughput", "bits/s", 60, "Rate from two valid samples only"),
    ("windows", "service_state", "state", 60, "Only services you select"),
    ("windows", "uptime", "seconds", 300, ""),
    ("windows", "time_offset", "ms", 300, ""),
    ("windows", "pending_reboot", "bool", 3600, ""),
    ("hyperv", "vm_state", "state", 60, ""),
    ("hyperv", "vm_cpu_used_pct", "%", 300, "Running VMs only"),
    ("hyperv", "vm_memory_used_pct", "%", 300, "Running VMs only; memory demand as a share of memory assigned"),
    ("hyperv", "checkpoint_age", "days", 300, "Oldest checkpoint of each VM; a VM with none has no value (absent, not zero)"),
    ("hyperv", "replication_health", "state", 300, "Only where replication is configured; 1 = normal, 0.5 = warning, 0 = critical"),
    ("hyperv", "cluster_state", "state", 300, "Only on clustered hosts"),
    ("snmp", "interface_state", "state", 60, "1 = up, 0 = down while switched on, 2 = switched off by an administrator (never alert on 2)"),
    ("snmp", "interface_utilisation", "%", 60, "Busiest direction against link speed. Needs two polls and a known speed; 64-bit counters only; a counter reset skips one round"),
    ("snmp", "interface_errors", "count/s", 60, "Input plus output errors per second, derived from counters"),
    ("snmp", "uptime", "seconds", 300, ""),
    ("snmp", "device_cpu_pct", "%", 300, "Only where the vendor MIB exposes it"),
    ("snmp", "device_memory_pct", "%", 300, "Only where the vendor MIB exposes it"),
    ("snmp", "device_temperature", "celsius", 300, "Per sensor, only where exposed"),
    ("snmp", "device_power_fan_state", "state", 300, "Per power supply or fan: 1 = ok, 0 = fault; only where exposed"),
    ("snmp", "lldp_cdp_neighbours", "evidence", 600, "Used as topology evidence"),
    ("snmp", "arp_mac_tables", "evidence", 600, "Used as topology and subnet evidence"),
    ("icmp_tcp", "reachability", "state", 60, "1 = something answered, 0 = nothing answered ('No response', never 'Down' on its own). A refused TCP connect still counts as an answer"),
    ("icmp_tcp", "reach_rtt", "ms", 60, "Fastest answer among the checks that replied; absent when nothing replied"),
    ("icmp_tcp", "tcp_port", "state", 60, "Per port you choose: 1 = open, 0 = closed or no answer (the asset page shows which)"),
    ("tls_dns_ntp", "certificate_days_left", "days", 3600, ""),
]


# built and tested against synthetic documents; none has touched a real host
SIMULATED = {("icmp_tcp", m) for m in ("reachability", "reach_rtt", "tcp_port")} | {("windows", m) for m in ("cpu_utilisation", "memory_used", "disk_free", "disk_latency", "service_state", "uptime", "time_offset", "pending_reboot")} | {("hyperv", m) for m in ("vm_state", "vm_cpu_used_pct", "vm_memory_used_pct", "checkpoint_age", "replication_health")} \
    | {("snmp", m) for m in ("interface_state", "interface_utilisation", "interface_errors", "uptime", "device_cpu_pct", "device_memory_pct", "device_temperature",
                              "device_power_fan_state", "lldp_cdp_neighbours", "arp_mac_tables")}


def matrix():
    """One row per declared capability, joined with its adapter. Honest by construction: never "available" until validated on a real system."""
    out = []
    for adapter, metric, unit, interval, limits in CAPABILITIES:
        label, method, needs, phase = ADAPTERS[adapter]
        out.append({"adapter": adapter, "adapter_label": label, "method": method, "requires": needs, "metric": metric, "unit": unit,
                    "interval_s": interval, "limits": limits, "status": "simulated" if (adapter, metric) in SIMULATED else "planned", "delivered_in": phase})
    return out
