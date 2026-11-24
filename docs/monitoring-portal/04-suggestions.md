# 04 - Suggestions added beyond the original prompt

Each item says **why** and **where it lands**. "Adopted" = already written into `03-enhanced-prompt.md`.

## A. Process and scope

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-01 | Work in gated phases P0-P8; stop and report after each | The scope is too large for one pass (F-12); gates stop half-built breadth | Yes (sec.12) |
| S-02 | Phase 0 read-only verification spike before freezing design | Library, WinRM, Hyper-V and SNMP behaviour on these exact OS/device versions is unproven (F-05, F-06) | Yes (sec.5) |
| S-03 | Split facts into verified / operator-stated / unknown | The prompt's own "confirmed environment" is unverified and already contradicts the repo (F-02) | Yes (sec.2) |
| S-04 | Single question gate with "accept defaults" | Matches the project rule "make reasonable calls"; avoids ping-pong | Yes (sec.0) |
| S-05 | Build the Windows/Hyper-V + alerts slice first, scanner and topology later | Fastest real value; the scanner needs the router ARP tables from P4 to be good | Yes (sec.12) |

## B. Reliability of the monitor itself

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-06 | Independent dead-man's switch on a different machine | VM and DB share one host; if it dies nobody is told (F-09) | Yes |
| S-07 | Independent backup copy of DB and secrets | Same reason; backups on the failing host are lost with it | Yes |
| S-08 | "Monitoring the monitor" page: collector lag, queue depth, poll duration, DB size, partition health, mail outbox failures | Prompt asks for it in one line; make it a real page | Yes |
| S-09 | Collectors in a separate container with their own DB role | Stuck polls cannot freeze the portal; limits credential blast radius | Yes |
| S-10 | Per-target time budget, jitter, max concurrency, circuit breaker after repeated failures | One dead switch must not stall all polling | Yes |
| S-11 | Clock-drift check between VM, DB host and targets | Wrong time makes graphs and alerts lie | Yes (P0) |

## C. Data honesty

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-12 | KPI registry table (definition, unit, window, aggregation, denominator) the UI reads | Guarantees the "every KPI has a definition" rule; one place to audit | Yes |
| S-13 | Counter wrap/reset handling; use 64-bit SNMP counters; rate only from two valid samples | Classic source of false spikes | Yes |
| S-14 | Edges and samples age out to Stale automatically | Last-known value must never look current | Yes |
| S-15 | Demo mode with a visible banner and fixtures that cannot be written to live tables | Prevents fake data being mistaken for live | Yes |
| S-16 | Capability matrix generated from adapter declarations, not typed by hand | Cannot drift from what the code does | Yes |

## D. Fit with the existing portal

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-17 | Link monitored hosts to ITAM assets by serial/hostname/IP, human-confirmed | One asset list, not two (F-14) | Yes |
| S-18 | Monitoring grants on the existing ADMIN/USER model instead of four new roles | Keeps tested permission model (F-04) | Yes |
| S-19 | Ship via the existing signed-release updater, with manual update steps each time | Project rule; proven path | Yes |
| S-20 | Hand-built SVG topology renderer using the portal's chart code, plus table view | No CDN; accessibility; design consistency (F-13) | Yes |
| S-21 | Vendor MAC-vendor table, MIB files, libraries | Offline rule (F-03) | Yes |

## E. Network and scanning

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-22 | Learn IP->MAC and MAC->port from router/switch ARP and MAC tables over SNMP; scan only to fill gaps | More accurate, less intrusive, works across routed subnets (F-08) | Yes |
| S-23 | Per-device "SNMP safeguards confirmed" checklist the collector enforces | Turns the prompt's SNMPv2c warning into a hard gate | Yes |
| S-24 | Enforce the scan allowlist in the API and the worker, not only the UI | UI-only checks can be bypassed | Yes |
| S-25 | Topology-based alert suppression: if the upstream switch is down, mark downstream "unreachable via X" | Avoids alert storms; keeps root cause visible | Yes |
| S-26 | Treat device-supplied strings as hostile (sysName, ifAlias, LLDP text) | XSS/log injection from the network itself | Yes |

## F. Alerts

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-27 | Notification outbox pattern (write intent, send, record result, retry) | Email failures are visible and retried, never lost | Yes |
| S-28 | Email digest for Warnings, immediate for Critical; test-send button; "setup needed" until a test succeeds | Prevents alert fatigue; honest status | Yes |
| S-29 | Starter rule pack (disk < 15% free, no heartbeat 5 min, VM replication unhealthy, checkpoint older than N days, cert expiry 30 days) each shown as a suggestion the admin enables | Useful on day one, nothing active by surprise | Proposed |

## G. Operations and testing

| ID | Suggestion | Why | Adopted |
|---|---|---|---|
| S-30 | Develop against simulators (recorded SNMP walks, mocked WinRM) and test real devices only on a named pilot, read-only | Dev PC is separate from production; no production tests without authorisation | Yes |
| S-31 | Estimated storage growth shown from real counts, labelled estimate | Retention decisions need numbers | Yes |
| S-32 | Runbook per alert type (what to check first) | Prompt requires runbook links; write the first 10 | Proposed |
| S-33 | Pilot rollout: one host, one Juniper, one Cisco for two weeks before widening | Learn the false-positive rate safely | Proposed |

## H. Things I suggest NOT doing yet

- SNMP traps/informs (clear-text, extra attack surface).
- Remediation or restart buttons.
- NetFlow/sFlow ingestion (heavy; add later only if you need real traffic paths).
- Full ISO control mapping (cheap reference table instead until someone owns the assessment).
- Port scanning by default.
- TimescaleDB dependency (use native partitioning first).
