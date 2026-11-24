# 03 - Enhanced build prompt (copy-ready)

What changed versus the original, in short: facts are split into **verified / operator-stated / unknown**; the stack and project rules are stated instead of "inspect and guess"; duplicated text and stray bullets are removed; the prompt now works in **gated phases**; and it adds the items listed in `04-suggestions.md` (S-01 to S-30). Everything the original required is kept.

Copy everything inside the block into the coding agent, in the project root.

````text
# BUILD PROMPT: INFRASTRUCTURE MONITORING, SUBNET INVENTORY & TOPOLOGY MODULE
# (extension of the existing ITAM Portal)

## 0. How to work (read first)

You are a senior engineer working on an EXISTING, running project. Follow this order and do not skip gates:
1. PLAN GATE - inspect the repo read-only, then give me: current stack, reusable pieces, proposed design, the phase you will do, and the questions you still need answered (each with your recommended default). Wait for my reply or "accept defaults".
2. Build ONE phase at a time (section 12). End each phase with the Definition of Done (section 13) and a short report. Do not start the next phase until I say so.
3. Make reasonable calls instead of asking about small things. Ask only when blocked by a decision that is mine to make (scope, security, authorisation, production access).
4. Never delete or overwrite existing data, files, branches or history without my explicit "CONFIRM DELETE <ID>". Never run destructive commands without showing what will be lost first.
5. Pull before editing; one logical change per commit with a why-focused message; push when the phase is ready.

## 1. Outcome

A secure, read-only monitoring module inside the existing portal that lets an operator answer, from evidence:
- What infrastructure do I have, where, and how is it connected?
- What is Healthy / Warning / Critical / Stale / Unknown / Maintenance / Unsupported - and what evidence says so?
- What changed, when, what was affected, what do I check next?
- Which addresses and services are on each AUTHORISED subnet?
- What can this installation actually monitor, and where are the coverage gaps?

## 2. Facts - keep these three lists separate in docs/assumptions.md

VERIFIED BY INSPECTION (re-check, do not trust blindly):
- Portal: Python, Starlette, uvicorn, psycopg3 pool, orjson; front end is vanilla JS built offline with esbuild; auth with ADMIN/USER groups, 2FA, optional LDAP; existing scheduler, mailer, audit/activity log, backup/restore, signed-release updater; Podman Quadlet on the Ubuntu VM; database NOT containerised.
- Project rules: fully offline at run time (no CDN, no external call; vendor everything); Windows dev PC separate from production; design = Swiss/vivid theme, Fira Sans/Fira Code (vendored), Carbon icons, light/dark/auto, WCAG 2.2 AA, must not look generic/AI-made.

STATED BY THE OPERATOR (unverified - treat as configuration, not truth):
- Servers: Windows Server 2012, 2012 R2, 2016, 2019, 2022, 2025. Hypervisor: Microsoft Hyper-V. Network: Juniper and Cisco, SNMPv2c only.
- VM 10.205.64.25 (Ubuntu 24.04, Podman). Database on the physical Windows server - ADDRESS/OS CONFLICT: 10.205.65.47 + WS2022 (this prompt) vs 10.205.64.47 + WS2019 (project notes). Ask me; use config only.
- Alerts: portal notifications + email.

UNKNOWN (ask, with defaults): counts and growth; Hyper-V versions/cluster; Juniper/Cisco models and OS; WinRM availability; collector placement; email relay and recipients; CIDRs to scan and exclusions; retention; independent backup and heartbeat location; whether real devices are reachable from the dev PC.

## 3. Operating principles (unchanged from the original, restated)

- Evidence, not guesswork. Never invent devices, metrics, links, alerts, scan results, integrations or compliance status.
- Never claim complete coverage; ship a coverage matrix (asset x source x metric) separating: collected, not collected, unsupported, permission denied, stale.
- Read-only by default: no reboot, remediation, config change, agent install, SNMP SET, firewall change or intrusive scan without separate authorisation and review.
- Scan only configured, authorised CIDRs. No inference of public or third-party ranges.
- Label every value as measured, configured, inferred or operator-entered, with source and confidence.
- Fail honestly: collectors go offline, credentials expire, probes get blocked. Show it.
- Secrets by reference only (a secret NAME in the database; the value in a Podman secret mounted read-only). Never in source, logs, URLs, browser code, screenshots, demo data or tests.
- Offline: vendored libraries, fonts, icons, MIB files, MAC-vendor table. Research may use the internet while planning; nothing shipped may call out.

## 4. Existing-project fit (new section)

- Reuse: login, 2FA, sessions, audit/activity log, mailer, scheduler pattern, backup/restore, release pipeline, UI shell, chart code, tables/filters, export, hover cards.
- Use a NEW PostgreSQL schema `mon` with versioned migrations (follow the repo's existing table-ensure/migration pattern). Dedicated least-privilege DB role for the collector (insert samples, read config) separate from the portal role.
- Collectors run in a SEPARATE container/process from the web app so a stuck poll cannot freeze the portal. They write to the database; the web app only reads.
- Link a monitored host to an existing ITAM asset by serial/hostname/IP as a human-confirmed link; never auto-overwrite either side.
- Permissions: keep ADMIN/USER; add monitoring grants (view, acknowledge/assign, configure, scan, export) and an audit-trail viewer. Enforce on the server and cover with tests like the existing permission matrix.
- Ship through the existing signed release + updater; provide manual update steps.

## 5. Phase 0 - verification spike (read-only, before any design is frozen)

Produce a short report, no production changes:
1. DB path from the VM to the DB host (resolve the IP conflict), PostgreSQL version, TLS support, role to be created (script only, I run it).
2. Python 3.14 + offline wheels: choose and prove SNMP (pure-Python library vs net-snmp CLI) and WinRM (e.g. pywinrm with NTLM/Kerberos) approaches. Vendor wheels.
3. Windows access model: WinRM over HTTPS, one dedicated read-only account, minimum rights; test against ONE pilot host I name. Record exact OS/PowerShell/WMF version found.
4. Hyper-V: confirm namespace/cmdlets per version (root\virtualization\v2 on 2012+; Get-VMHost, Get-VM, Measure-VM, Get-VMReplication, Get-Cluster*).
5. SNMP pilot: ONE Juniper and ONE Cisco device, read-only view, source-IP ACL confirmed; walk IF-MIB (64-bit counters), ENTITY-MIB, LLDP-MIB, CISCO-CDP-MIB, BRIDGE/Q-BRIDGE, ipNetToMedia; vendor health MIBs. Save recorded walks as test fixtures with community strings and sensitive names redacted.
6. Container capabilities: can the collector send ICMP / TCP probes? What does Podman networking allow?
7. Time: NTP source and clock offset between VM, DB host and a sample of targets.

## 6. Functional scope (A-I as in the original, with these precisions)

A. Overview: every KPI has definition, unit, window, aggregation and denominator in a KPI registry the UI reads; "last good data" time always visible; stale data never counted as current.
B. Inventory/asset detail: provenance per field (discovered / configured / manual), conflict handling, history, "what changed" view, OS support status (flag 2012/2012 R2 and any other unsupported OS).
C. Monitoring: adapters declare capabilities; per-sample metadata (asset, metric, value, unit, UTC time, source, interval, quality, threshold). Counters: handle wrap and reset, use 64-bit counters, derive rates only from two valid samples. Collector heartbeat, version, last success, bounded retry with backoff and jitter, per-target timeout, per-collector concurrency cap.
D. Scanner: allowlist-enforced in the SERVER (not only the UI); dry-run summary; rate limit; pause/cancel; resumable runs; per-target results; ICMP failure = "No response". Prefer ARP/MAC evidence from network devices over active probing. Port probing opt-in and range-limited.
E. Topology: nodes and edges from evidence only; edge has type (observed/configured/inferred/manually confirmed), source, observed-at, last-confirmed-at, confidence; edges age out to Stale; history of changes; text/table alternative for the map; use the topology to SUPPRESS downstream alerts when an upstream device is the root cause (shown, not hidden).
F. Alerts: rule = condition + for-duration + severity + no-data policy; deduplication key; hysteresis and flap suppression; maintenance windows; ack/assign/note/resolve/reopen; every transition audited; notification outbox with retry and recorded delivery result (portal always; email when configured and test-sent).
G. Logs/audit: structured logs with correlation IDs, redaction, log-injection safe; separate audit trail (who/what/when/outcome/before-after); retention and export.
H. Capacity: trends, baselines, forecast only with enough history; show method, horizon, uncertainty.
I. Settings: sites, subnets/allowlists, collectors, credentials-by-reference, intervals, retention, rules, maintenance windows, grants, email; each integration shows permissions, health, last success, setup-needed state.

## 7. Windows and Hyper-V specifics

Metrics where exposed: availability, CPU, memory, pagefile, disks/volumes (capacity, latency, queue), NIC throughput/errors, services and processes of interest, uptime/restarts, time sync, pending reboot, patch/update inventory, event-log counts for selected IDs. Hyper-V: host and guest health, VM state, vSwitches, placement, assigned vs used CPU/memory/storage, checkpoints, replication state, cluster/CSV/failover status. Unsupported/denied fields are "Unsupported"/"Permission denied", never 0. Query with the least privilege that works; prefer constrained endpoints where the OS supports them. Do not enable remote management or install anything on a server - give me the exact steps and let me run them.

## 8. Network specifics (SNMPv2c)

Read-only walks/bulk-gets only; never SET; traps/informs off unless separately authorised. Per device record: community SECRET NAME, source IP allowed, view name, last success. Refuse to poll a device until the three safeguards are marked confirmed (unique community, read-only view, collector-only source ACL) and the management network is marked isolated or tunnelled. Collect: interface state/speed/duplex/errors/discards/utilisation, VLANs, LLDP/CDP neighbours, ARP and MAC tables, device health (CPU/memory/temperature/PSU/fans where the vendor MIB exists), uptime. Poll in bulk with bounded max-repetitions and a per-device time budget so a slow switch cannot stall the collector. Mark SNMPv2c plainly as unencrypted in the UI and docs.

## 9. Data, retention and performance

Schema `mon`: sites, subnets, assets, asset_links (to ITAM), interfaces, collectors, credentials_ref, metrics_catalog, samples (partitioned by day), rollups_5m, rollups_1h, state_current, state_history, alert_rules, alerts, alert_events, notifications_outbox, maintenance_windows, scan_policies, scan_runs, scan_results, topology_nodes, topology_edges, topology_edge_history, kpi_registry, capability_matrix, audit_trail. Bounded label cardinality. Roll-ups and partition drops run from the scheduler. Show estimated row/disk growth from the real counts I give you; label it an estimate.

## 10. Security and safety (as original, plus)

- Authorisation on every API, export and scan launch; CSRF, rate limiting, secure headers, input validation, SSRF defences on any user-supplied target (allowlist, no redirects), no shell execution from the UI, no string-built commands.
- Collector-to-DB: dedicated role, TLS where supported, DB listener firewall-restricted to the VM. Document the shared failure domain.
- Independent dead-man's-switch: a tiny check on a DIFFERENT machine that emails if the portal's health endpoint is silent. Independent backup copy of DB and secrets.
- Threat model (STRIDE) for portal, collectors, DB, secrets, scanner, topology data; abuse cases: using the scanner as a pivot, SNMP community leakage, malicious hostnames/sysDescr/LLDP strings (XSS/log injection), credential theft from the collector.
- Treat all device-supplied strings (sysName, ifAlias, LLDP descriptions, event text) as untrusted: length-limit and escape.

## 11. UI/UX

Use the existing shell and design system; add Monitoring navigation only for built features. Each screen has loading, empty, error, stale, permission-denied and setup-needed states. Status = colour + icon + text. Every number has a "how is this measured" popover. KPI -> asset -> metric/alert/event -> raw evidence drill-down, keeping filters. Charts and the map each have an accessible table alternative. Keyboard and screen-reader support; reduced motion. Verify in a real browser before declaring a UI change done.

## 12. Phases (each ends with a gate; stop and report)

P0 Verification spike (section 5) + assumptions + threat model.
P1 Foundation: `mon` schema + migrations, grants/permissions, audit hooks, settings shell, collector container skeleton with heartbeat, capability matrix page, demo-mode fixtures clearly labelled.
P2 Windows + Hyper-V monitoring (pilot host first), inventory + asset detail, overview dashboard, link to ITAM assets.
P3 Alert engine + in-portal notifications + email outbox, maintenance windows, dead-man's-switch, self-monitoring page.
P4 Network devices via SNMPv2c (pilot devices first): interfaces, health, neighbours, ARP/MAC.
P5 Subnet inventory + safe scanner (allowlist, dry-run, rate limit, history).
P6 Topology from evidence + history + alert suppression by root cause.
P7 Logs/audit viewer, capacity and reports, exports.
P8 Hardening: security tests, performance at synthetic scale, backup/restore drill, docs, standards reference table, final report.

## 13. Definition of Done (every phase)

Success path, failure path, permission boundary, empty state and provenance are each tested or explicitly documented as blocked. Tests run inside rolled-back transactions and never touch real data. Front end rebuilt; the pre-release check script passes. Feature exercised in a browser. Report states exactly what was verified, what was not, and what needs my input. No secret anywhere. No claim of an integration, scan or compliance result without evidence.

## 14. Deliverables

Working code + migrations + tests; README/run/upgrade guide; architecture and data-flow diagram; data-model reference; metric and source coverage matrix; scanning authorisation and safety guide; threat model; short standards-reference table (not a certification claim); `.env.example` with placeholders only; backup/restore, retention, troubleshooting and collector-operations guides; manual-update steps for each release; final report listing what was tested against real systems versus simulators.

## 15. Start now

Do the PLAN GATE (section 0, step 1) and Phase 0 planning only. Do not write application code and do not contact any server, device or subnet until I answer.
````
