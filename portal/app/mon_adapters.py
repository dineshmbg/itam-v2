"""What each monitoring adapter WILL be able to collect, declared in one place. The Monitoring > Coverage page is generated from this list, so it can
never claim more than the code declares. Phase 1 has no working adapter: every row is status "planned" and the page says so.
A row becomes "available" only in the phase that ships and tests that adapter (see docs/monitoring-portal/06-implementation-plan.md)."""

STATUSES = ("planned", "available")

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
    ("hyperv", "vm_cpu_assigned_vs_used", "%", 300, "Needs resource metering enabled on the host"),
    ("hyperv", "vm_memory_assigned_vs_used", "bytes", 300, ""),
    ("hyperv", "checkpoint_age", "days", 3600, ""),
    ("hyperv", "replication_health", "state", 300, "Only where replication is configured"),
    ("hyperv", "cluster_state", "state", 300, "Only on clustered hosts"),
    ("snmp", "interface_state", "state", 60, ""),
    ("snmp", "interface_utilisation", "%", 60, "64-bit counters; wrap handled"),
    ("snmp", "interface_errors", "count/s", 60, ""),
    ("snmp", "device_health", "state", 300, "CPU, memory, temperature, power, fans - only where the vendor MIB exposes them"),
    ("snmp", "lldp_cdp_neighbours", "evidence", 600, "Used as topology evidence"),
    ("snmp", "arp_mac_tables", "evidence", 600, "Used as topology and subnet evidence"),
    ("icmp_tcp", "reachability", "state", 60, "No reply is 'No response', never 'Down' on its own"),
    ("tls_dns_ntp", "certificate_days_left", "days", 3600, ""),
]


def matrix():
    """One row per declared capability, joined with its adapter. Honest by construction: everything is planned until an adapter ships."""
    out = []
    for adapter, metric, unit, interval, limits in CAPABILITIES:
        label, method, needs, phase = ADAPTERS[adapter]
        out.append({"adapter": adapter, "adapter_label": label, "method": method, "requires": needs, "metric": metric, "unit": unit,
                    "interval_s": interval, "limits": limits, "status": "planned", "delivered_in": phase})
    return out
