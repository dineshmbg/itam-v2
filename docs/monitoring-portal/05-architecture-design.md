# 05 - Architecture and design

Status: **design proposal, nothing built.** Items marked **(verify)** depend on Phase 0. Defaults for open questions are used and are listed in `07-open-questions.md`.

## 1. Context and deployment

```
 Operators (browser, office LAN, HTTPS)
        |
        v
 +---------------- Ubuntu 24.04 VM 10.205.64.25 (Podman, Quadlet) ----------------+
 |  [portal container]  Starlette API + UI   (existing)  -- reads mon.*            |
 |  [collector container]  NEW, own DB role, secrets mounted read-only             |
 |        |  scheduler + adapters: windows/hyperv, snmp, icmp/tcp, tls, scan       |
 +--------|----------------------------------------------------------------------+
          | SQL (TLS where supported)                      | probes (read-only)
          v                                                v
 +-- Physical Windows Server (DB host) --+      WinRM/HTTPS 5986 -> Windows servers, Hyper-V hosts
 |  PostgreSQL : schema mon (NEW)        |      SNMPv2c UDP 161 -> Juniper / Cisco (mgmt network only)
 |  existing ITAM schema                 |      ICMP / TCP     -> authorised subnets only
 +---------------------------------------+
        ^  COMMON FAILURE DOMAIN: VM and DB share this host
 Independent machine (NEW): dead-man's switch -> emails if /health is silent
```

- Collector is a **separate container** so a hung poll cannot stall the portal (S-09).
- The DB is not containerised (existing rule). Host/port come from configuration, never source.
- Release path: existing signed `.itamrel` + updater; collector image ships in the same release.

## 2. Components

| Component | Responsibility | Reuses |
|---|---|---|
| Web/API (portal) | UI, REST, permissions, audit, settings, export | existing app, auth, shell |
| Collector service | Scheduling, adapters, writes samples/state, heartbeat | scheduler pattern |
| Adapter layer | Capability-declaring plug-ins (below) | new |
| State engine | Turns samples into status (Healthy..Unsupported) with evidence | new |
| Alert engine | Rules, dedup, hysteresis, maintenance, incidents | new |
| Notification outbox | Portal + email delivery with retry and recorded result | `mailer.py` |
| Scan engine | Allowlist-enforced reachability inventory | new |
| Topology builder | Evidence -> nodes/edges, ageing, history | new |
| Roll-up/retention job | 5m/1h roll-ups, partition create/drop | scheduler |
| Self-monitor | Collector lag, queue depth, DB size, outbox failures | new page |

### Adapter contract (every adapter implements the same)
`describe()` -> capabilities (metrics, units, intervals, required permissions); `probe(target)` -> samples + facts + errors; each result carries `source, collected_at_utc, interval, quality(ok|partial|failed|unsupported|denied)`. The capability matrix page is **generated** from `describe()` (S-16).

| Adapter | Method | Gives | Not given / limits |
|---|---|---|---|
| windows | WinRM HTTPS + CIM/PowerShell, read-only account **(verify)** | OS/version, CPU, memory, disks, NICs, services, uptime, time sync, pending reboot, updates | DCOM/WMI not from Linux; old PowerShell on 2012 limits queries |
| hyperv | WinRM -> Hyper-V cmdlets / `root\virtualization\v2` **(verify)** | VM state, placement, assigned vs used, checkpoints, replication, vSwitch, cluster | Guest-internal detail only if guest also monitored |
| snmp | SNMPv2c bulk walks, read-only view | IF-MIB (HC counters), ENTITY, LLDP, CDP, BRIDGE/Q-BRIDGE, ARP, vendor health | Clear text; per-model MIB support varies |
| icmp/tcp | Probe | Reachability, port check | ICMP blocked != down |
| tls/dns/ntp | Probe | Cert expiry, resolution, time offset | |
| scan | Probe on allowlist | IP table | Only authorised CIDRs |
| ilo/idrac (later) | Redfish/IPMI | Hardware sensors | Out of scope now |

## 3. Data model (`mon` schema)

Timestamps UTC (`timestamptz`), shown in local time. Migrations versioned; collector role has INSERT on samples and SELECT on config only.

| Group | Tables | Key columns |
|---|---|---|
| Inventory | `site`, `subnet`, `asset`, `asset_link_itam`, `interface`, `service` | asset: id, type, hostname, fqdn, vendor, model, serial, os, os_support_status, mgmt_addr, lifecycle, source |
| Provenance | `asset_fact` | asset_id, key, value, origin(discovered/configured/manual), source, observed_at, confidence |
| Collection | `collector`, `credential_ref`, `target`, `adapter_config`, `metric_catalog` | credential_ref stores a secret NAME only; target: asset, adapter, interval, enabled, safeguards_confirmed |
| Telemetry | `sample` (partitioned by day), `rollup_5m`, `rollup_1h` | metric_id, asset_id, ts, value, unit, quality, source, interval_s |
| State | `state_current`, `state_history` | asset_id/check, state, reason, evidence_ref, since, last_good_at |
| Alerts | `alert_rule`, `alert`, `alert_event`, `maintenance_window`, `notification_outbox` | rule: expr, for_s, severity, no_data_policy, dedup_key |
| Scanning | `scan_policy`, `scan_allowlist`, `scan_run`, `scan_result` | result: ip, state(Responded/No response/Not scanned/Excluded/Error/Unknown), rdns, mac, vendor, seen_at |
| Topology | `topo_node`, `topo_edge`, `topo_edge_history` | edge: a, b, type(observed/configured/inferred/manual), source, observed_at, last_confirmed_at, confidence |
| Governance | `kpi_registry`, `audit_trail`, `app_log` | kpi: definition, unit, window, aggregation, denominator |

Cardinality rules: metric names come from `metric_catalog` only; labels are fixed columns (asset, interface), never free text.

### Storage estimate (illustrative - replace with real counts, Q-05)
200 assets x 50 series = 10,000 series. At 60 s: 14.4 M rows/day (~0.8 GB/day incl. index, assumed ~55 B/row). At 300 s: 2.9 M rows/day (~0.16 GB/day). Therefore default 60 s only for availability and key counters, 300 s for the rest, raw kept 14 days, then roll-ups.

## 4. State model

States: Healthy, Warning, Critical, Stale, Unknown, Maintenance, Unsupported. Rules:
- **Stale** = no sample within 3x interval (configurable). Stale never counts as Healthy.
- **Unknown** = never observed or collector itself failing.
- **Unsupported/Permission denied** = shown as such, excluded from denominators, listed in the coverage matrix.
- Single failed probe -> "check failed" evidence; **Down** only when multiple independent signals agree (e.g. ICMP + TCP + WinRM + neighbour/ARP evidence) for the configured duration.

## 5. Alert engine

`rule = condition + for-duration + severity + no-data policy + scope`. Lifecycle: Pending -> Firing -> Acknowledged -> Resolved -> (Reopened). Hysteresis (separate clear threshold) and flap suppression (N transitions in T). Dedup key = rule + asset + check. Maintenance windows silence notifications but still record state. Root-cause suppression from topology (S-25). Every transition writes `alert_event` and `audit_trail`. Delivery through the **outbox**: portal notification always; email when SMTP configured and test-sent; each attempt recorded; retries with backoff; failures visible.

## 6. Scanner design

1. Admin defines `scan_allowlist` (CIDRs) and exclusions, rate, concurrency, window.
2. Launch -> **server-side** validation (never UI-only): every target must be inside allowlist and outside exclusions, else 403 and audit.
3. Dry-run returns target count, probes, expected duration, exclusions.
4. Worker probes at the rate limit (ICMP if capability exists, else TCP-connect on configured ports); pause/cancel honoured between targets; run is resumable or marked failed.
5. Reconcile with inventory and previous runs; new/changed shown; **never overwrites another asset's identity**.
6. MAC/vendor preferably from SNMP ARP/MAC tables (S-22); vendor from vendored OUI table.
Port/service probing is a separate opt-in flag, range-limited, off by default.

## 7. Topology design

Evidence sources -> edge type: LLDP/CDP neighbour (observed), MAC-table port + ARP (observed/inferred), hypervisor vNIC-to-vSwitch-to-physical NIC (observed), config import (configured), operator confirmation (manual). Edge keeps source, observed_at, last_confirmed_at, confidence; unseen for N polls -> Stale; removal and changes recorded in `topo_edge_history`. UI: SVG map (zoom/pan/search/filter/group/status overlay) + table. No traffic path is drawn unless traceroute/flow evidence exists; unknown hops shown as "?".

## 8. API and permissions (sketch)

REST under `/api/mon/...`: `assets`, `assets/{id}`, `metrics/query` (paged, bounded range), `state`, `alerts` (+ack/assign/resolve), `rules`, `maintenance`, `subnets`, `scan/policies`, `scan/dryrun`, `scan/runs`, `topology`, `collectors`, `capabilities`, `kpis`, `logs`, `audit`, `export/*`. All paginated; time-range limited; server-side permission checks.

| Grant | Allows |
|---|---|
| mon.view | Read dashboards, assets, alerts, topology |
| mon.ack | Acknowledge, assign, note, resolve |
| mon.configure | Rules, targets, intervals, maintenance, email |
| mon.scan | Launch/cancel scans within allowlist |
| mon.admin | Allowlist, collectors, credential references, retention |
| mon.export | Exports (audited) |
| audit.view | Read audit trail |

ADMIN has all; USER none by default (like the existing per-module grants).

## 9. Security design (summary)

| Area | Control |
|---|---|
| Secrets | Podman secrets mounted read-only into collector; DB stores names only; never returned to UI; redacted in logs |
| SNMPv2c | Unique community, read-only view, source ACL = collector IP, isolated mgmt network; enforced by per-target `safeguards_confirmed`; UI says "unencrypted"; no SET code path exists |
| Windows | Dedicated read-only account; WinRM HTTPS; no remote enable/installation by the tool |
| DB | Separate least-privilege roles, listener restricted to VM IP, TLS where supported |
| Input | Validated targets, SSRF/allowlist, no shell, no string-built commands |
| Device strings | Length-limited, escaped, treated as hostile |
| Egress | Collector can reach only management networks it needs |
| Logging | Structured, redacted, correlation IDs; audit separate and append-only |
| Self-failure | Dead-man's switch on another machine; independent backup |

STRIDE table and abuse cases are produced in P0/P8 (scanner as pivot, community leakage, malicious LLDP/sysDescr text, collector compromise).

## 10. UI map (maps onto the existing shell)

Monitoring > Overview | Servers | Virtual machines | Network devices | Subnets & scanner | Topology | Alerts | Events & logs | Capacity | Reports | Settings (incl. coverage matrix, collectors, self-monitor). Only built pages appear. Every page: loading / empty / error / stale / denied / setup-needed. Accessible table alternatives for charts and the map.

## 11. Testing strategy

| Layer | Examples |
|---|---|
| Unit | counter wrap, unit conversion, state transitions, hysteresis, CIDR/allowlist maths, edge confidence/ageing, grants, secret redaction |
| Integration | migrations up/down, API permissions, collector timeout/retry, alert dedup, audit rows (all in rolled-back transactions) |
| Simulated devices | recorded SNMP walks, mocked WinRM output, fault injection (timeouts, partial data, wrong community) |
| Security | scan outside allowlist rejected, SSRF/injection attempts, SNMP SET impossible, role boundaries, export access, secrets absent from logs/responses |
| UI | each state, filters, drill-down, keyboard, responsive; checked in a real browser |
| Performance | synthetic 10x scale: paginated queries, partition pruning, topology render |
| Ops | backup/restore drill, update + rollback via the existing updater |

## 12. Risks and mitigations (top)

| Risk | Mitigation |
|---|---|
| WinRM blocked or too limited on old hosts | Phase 0 pilot; fallback Windows-side collector |
| SNMP library fails on Python 3.14 | Spike both pure-Python and net-snmp CLI; vendor wheels |
| Sample table bloat | Partitioning, roll-ups, bounded cardinality, retention job |
| False "Down" alerts | Multi-signal rule, for-duration, maintenance windows |
| Alert storms | Dedup, flap suppression, root-cause suppression, digest |
| Scanner misuse | Server-side allowlist, audit, rate limit, off-by-default ports |
| Shared failure domain | Independent heartbeat and backup |
| Scope creep | Phases with gates |
