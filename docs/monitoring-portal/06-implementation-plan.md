# 06 - Implementation plan

## Revised approach (2026-11-24, your instruction): develop the whole portal on the dev PC first, then test in production

Original plan: each phase ended with a real pilot host or device. **Now two stages:**

1. **Dev stage (this PC, no real equipment):** every phase is built and tested against *simulated* sources. The simulator exists only for the flagged demo assets, every simulated number is labelled "Simulated", and the coverage page says "Simulated only" (never "Available") for anything not yet seen on real equipment.
2. **Production validation stage (later, with your authorisation):** the real transports (WinRM, SNMPv2c) are implemented and tried on ONE named host / device at a time, read-only. A capability moves from "Simulated only" to "Available" only after that. The old P0 (verification spike) becomes the first step of this stage.

What this changes: no pilot host is needed now; the real WinRM and SNMP transports are *deliberately not implemented* and fail honestly with "not implemented yet"; the original gates still apply, but "pilot data shown" is replaced by "simulated data shown and labelled". What it does NOT change: read-only, allowlisted scanning, secrets by reference, no production change without authorisation.

Dev-stage progress: **P1 done. P2 done** (the reachability adapter is now built on the simulator): Windows and Hyper-V adapters, simulator, polling with back-off, assets list and detail. **P3 done** (alert engine, in-portal alerts, e-mail outbox, maintenance windows, starter rules, e-mail set-up page) and the independent dead-man's switch (pulse + outside script) and self-monitor panel are now built too. **P4 (SNMP adapter on simulated walks, evidence tables) is done**; **Inventory management (add a real asset / target / credential name / confirm safeguards) is done.** **The subnet scanner (P5) is done on the simulated network** (allowlist, exclusions, dry-run, evidence scans, resumable worker). **The reachability adapter (ICMP echo / TCP connect, simulated) is done.** **The topology map (from evidence only) is done.** **The old-data clean-up job is built (ships OFF).** **Logs/capacity/reports (audit viewer, disk forecast, CSV exports) are done.** **Hardening is done** (security tests, scale test, restore drill extended to the monitoring schema, threat model, standards table, final report: `09-hardening-and-final-report.md`). **The dev stage is complete.** Next: the production validation stage - the plan is `10-production-validation-plan.md` (steps V0-V8, decisions D1-D8); nothing in it has started.

Status of the rest of this file: the phase table below is still the order of work; read "pilot" as "simulator" for the dev stage. Effort is relative (S small, M medium, L large); no calendar promises.
Rule: **do not start a phase until the previous gate is accepted by you.** (You asked for the dev stage to proceed; each phase is still reported at its end.)

## Dependency overview

```
P0 spike -> P1 foundation -> P2 Windows/Hyper-V -> P3 alerts + self-monitor -> P4 network SNMP -> P5 scanner -> P6 topology -> P7 logs/capacity/reports -> P8 hardening
                                    \_________ (P3 can start once P2 emits state) _________/
```
P4 can run beside P3 if two sessions are used (separate files, separate branches).

## Phase table

| Phase | Goal | Size | Needs from you | Gate (evidence required) |
|---|---|---|---|---|
| P0 | Verify facts and prove libraries/access; threat model; assumptions doc | M | Answers to Q-01..Q-05; one pilot Windows host, one Juniper, one Cisco; permission to run read-only checks | Report: DB path works, SNMP and WinRM libs work offline on Python 3.14, pilot reads succeed, container probe capabilities known |
| P1 | `mon` schema, migrations, grants, audit hooks, collector container skeleton + heartbeat, capability matrix page, labelled demo mode | M | Branch decision (Q-20) | Migrations up/down pass; permission tests pass; collector heartbeat visible; demo banner cannot be confused with live |
| P2 | Windows + Hyper-V adapters, inventory + asset detail, overview, ITAM link | L | WinRM read-only account on pilot host; then rollout list | Real pilot data shown with source/time/unit/freshness; unsupported shown as such; stale never green; asset link needs human confirm |
| P3 | State + alert engine, in-portal notifications, email outbox, maintenance windows, dead-man's switch, self-monitor page | L | SMTP relay, recipients, severities; second machine for heartbeat | Test email delivered and recorded; failed email visible; dedup/flap tests pass; heartbeat fires when portal is stopped (in a test window) |
| P4 | SNMPv2c adapter: interfaces, health, LLDP/CDP, ARP/MAC for pilot devices | L | Safeguards confirmed on each device (community, view, source ACL, isolated mgmt) | Device refused until safeguards ticked; counters right across wrap; no SET possible; fixtures from recorded walks |
| P5 | Subnet inventory + scanner | M | CIDR allowlist, exclusions, rate, window | Outside-allowlist launch rejected server-side; dry-run accurate; cancel works; audit trail complete; "No response" never labelled down |
| P6 | Topology from evidence, history, root-cause alert suppression | L | Review of the first map against reality | Every edge shows source/age/confidence; stale edges age out; table alternative; no fabricated links |
| P7 | Logs/audit viewers, capacity trends and forecast, reports, exports | M | Retention decisions (Q-13) | Exports permission-checked and audited; forecast shows method and uncertainty only with enough history |
| P8 | Hardening: security tests, scale test, backup/restore drill, docs, standards reference table, final report | M | Independent backup target (Q-14) | Pre-release check passes; restore drill passes; no secret in repo/logs/responses; coverage matrix matches code |

## Task breakdown per phase (what the coding agent will do)

### P0 - Verification spike
1. Resolve DB host conflict; read-only connectivity check VM -> DB (port, TLS, version).
2. Script (not run by agent) for creating `mon_app` and `mon_collector` roles; you run it.
3. Spike A: SNMP in Python 3.14 - pure-Python library vs net-snmp CLI in collector image; vendor wheels/packages offline.
4. Spike B: WinRM HTTPS client (NTLM/Kerberos) offline; run `Get-CimInstance`, `Get-VMHost`, `Get-VM` read-only on the pilot host.
5. SNMP pilot walks (one Juniper, one Cisco); store redacted recordings as fixtures.
6. Container capability test: ICMP, TCP, UDP 161 egress.
7. NTP/clock offset survey.
8. Write `docs/assumptions.md` and the STRIDE threat model v1.
Deliverable: P0 report + updated findings/questions.

### P1 - Foundation
1. Migrations for inventory, collection, telemetry (partitioned), state, alerts, governance tables; `kpi_registry` seeded.
2. Permissions (`mon.*` grants) + tests in the style of the existing permission matrix.
3. Audit hooks reused; app_log structure with redaction.
4. Collector container: config loading, secret mount, DB role, scheduler loop, heartbeat; Quadlet unit; release packaging.
5. Settings shell: sites, collectors, capability matrix (generated), credentials by reference.
6. Demo mode: separate fixture schema or flagged rows; banner; cannot be written to live tables.

### P2 - Windows and Hyper-V
1. Windows adapter (OS facts, CPU/mem/disk/NIC, services, uptime, time sync, pending reboot, updates).
2. Hyper-V adapter (host, VM state, placement, assigned vs used, checkpoints, replication, vSwitch, cluster).
3. Asset inventory + detail pages: provenance per field, history, "what changed".
4. Overview dashboard with KPI definitions in popovers.
5. ITAM link UI (suggest match, human confirm).
6. OS support flag (2012/2012 R2 etc.) from a reference table you approve.

### P3 - Alerts and self-monitoring
1. State engine (multi-signal Down logic, Stale/Unknown/Unsupported).
2. Rule engine with for-duration, hysteresis, no-data, flap suppression, dedup, maintenance.
3. Incident workflow UI (ack/assign/note/resolve/reopen) with audit.
4. Notification outbox: portal + email; test-send; recorded results; retries.
5. Starter rule pack (S-29) disabled by default.
6. Self-monitor page; dead-man's-switch script + instructions for the second machine.

### P4 - Network devices
1. Safeguards checklist per device enforced by collector.
2. SNMP adapter: bulk walks with bounded max-repetitions, per-device time budget, circuit breaker.
3. Interfaces, utilisation (HC counters), errors/discards, VLANs, device health (Juniper/Cisco MIBs per model).
4. LLDP/CDP neighbours, ARP, MAC tables stored as evidence rows.
5. Network device pages + coverage per model.

### P5 - Subnet scanner
1. Subnet/VLAN/site model, allowlist and exclusions UI.
2. Dry-run API + server-side enforcement.
3. Scan worker (rate, concurrency, pause/cancel/resume), result states.
4. IP table with filters, history comparison, export.
5. Reconciliation with inventory and ARP/MAC evidence.

### P6 - Topology
1. Evidence-to-edge builder and ageing.
2. SVG renderer + table alternative, filters, overlays, drill-down.
3. Edge history view.
4. Root-cause suppression in alert engine.

### P7 - Logs, capacity, reports
1. Log and audit viewers (search, filter, links to assets/alerts/scans).
2. Capacity pages and forecast (only with enough history; method and horizon shown).
3. Reports and exports (permission-checked, audited).

### P8 - Hardening
1. Security test suite (allowlist bypass, SSRF/injection, secret redaction, role boundaries, SNMP write impossible).
2. Synthetic-scale performance run.
3. Backup/restore drill with independent copy; update + rollback drill.
4. Docs: README, data-flow diagram, data model, coverage matrix, scanning guide, threat model, retention, troubleshooting, collector operations, standards reference table.
5. Final report: tested on real systems vs simulators, known limits.

## Definition of Done (applies to every phase)

- Success, failure, permission, empty-state and provenance each tested or documented as blocked.
- Tests run in rolled-back transactions; none touch real data.
- Front end rebuilt; the project's pre-release check script passes.
- UI exercised in a real browser (light/dark, keyboard, narrow width).
- No secret in code, logs, responses or fixtures.
- Report lists exactly what was verified, what was not, what is blocked.
- Manual update steps written with the release.

## Release and rollout

1. Build a signed release per phase through the existing pipeline; deploy to the VM via the updater (backup + health check + auto-rollback exist).
2. First live use is **shadow mode**: one pilot host, one Juniper, one Cisco for about two weeks; no email until the test-send succeeds; review false positives.
3. Widen in batches you approve; every batch recorded in the audit trail.
4. Rollback = existing updater rollback; migrations are additive so rollback is safe.

## What I need from you to start P0

Accept defaults or answer: **Q-01 (DB host)**, Q-02 (module vs separate), Q-03 (collector placement), Q-04 (WinRM + account), Q-05 (counts), Q-07 (device models/safeguards), Q-15 (dev access vs simulators), Q-20 (branch). Everything else can follow in later phases.
