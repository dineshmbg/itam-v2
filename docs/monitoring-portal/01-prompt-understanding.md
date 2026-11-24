# 01 - What the prompt asks (my reading, with no assumptions hidden)

Source: `Server Monitoring Portal - Coding-Agent Build Prompt.md` (256 lines, one master prompt for a coding agent).
Status: **planning only. Nothing has been built, installed, scanned or connected.**

## 1. The one-paragraph version

Extend the existing ITAM portal (Podman container on the Ubuntu VM, PostgreSQL on the physical Windows server) with a **read-only infrastructure monitoring, subnet inventory and topology** capability for Windows Server 2012-2025 hosts, Hyper-V, and Juniper/Cisco network gear (SNMPv2c). It must show **evidence, not guesses**: every value carries source, time, unit and freshness; missing data is never shown as healthy or zero; scans run only on explicitly approved ranges; alerts go to the portal and to email; everything is audited.

## 2. Facts given by the prompt (operator-provided, **not verified**)

| Fact | Value | Verification status |
|---|---|---|
| Servers | Windows Server 2012, 2012 R2, 2016, 2019, 2022, 2025 | Unverified - need inventory |
| Virtualisation | Microsoft Hyper-V | Versions/cluster state unknown |
| Network vendors | Juniper, Cisco | Models/OS unknown |
| Switch access | SNMPv2c only (no SNMPv3) | Per-model support unverified |
| Portal | Podman, Ubuntu 24.04 VM, 10.205.64.25 | VM address matches repo notes |
| Database | PostgreSQL on physical Windows Server 2022, 10.205.65.47 | **Conflicts with repo notes (10.205.64.47, WS2019) - Q-01** |
| Alerts | Portal live notifications + email | Email provider/recipients unconfigured |
| Stack | "Not yet identified" | **Now answered by inspection**: Python/Starlette/PostgreSQL (F-01) |

## 3. What the prompt wants, by section

| # | Prompt section | What it demands | My note |
|---|---|---|---|
| 1 | Role and outcome | Operator can answer: what exists, what is healthy and why, what changed, what is on each subnet, what coverage is missing | Defines the "five questions" every screen must serve |
| 2 | Operating principles | Evidence not guesswork; no "complete coverage" claim; read-only default; authorised scans only; label measured/configured/inferred/manual; fail honestly; secrets by reference | These are acceptance rules, not features |
| 3 | Inspect, clarify, implement | Inspect repo first; summarise; ask ONE grouped question set with defaults; record assumptions in `docs/assumptions.md` | Done here in 07-open-questions.md |
| 4A | Overview dashboard | KPIs with definition, unit, window, denominator; stale never = zero | Needs a "KPI definition" registry |
| 4B | Inventory + asset detail | Physical/VM/hypervisor/network/subnet/interface/service; provenance; conflicts; history | Link to existing ITAM assets (F-14) |
| 4C | Live monitoring | Collectors with heartbeat; states Healthy/Warning/Critical/Stale/Unknown/Maintenance/Unsupported; per-sample metadata | Core engine |
| 4D | Subnet scanner | Allowlist, dry-run, rate limits, pause/cancel, audit; Responded/No response/Not scanned/Excluded/Error/Unknown | Safety-critical |
| 4E | Topology | Edges only from evidence (LLDP/CDP/ARP/MAC/hypervisor); source, age, confidence; unknown paths shown as unknown | Never draw a link from an IP alone |
| 4F | Alerts/incidents | Thresholds, dedup, flapping, maintenance, ack, assign, notes; email + portal | Email must show delivery outcome |
| 4G | Logs/audit | Structured logs, separate audit trail, redaction, retention | Not "log everything" |
| 4H | Capacity/trends | Forecast only with enough history, show method and uncertainty | |
| 4I | Settings/integrations | Role-protected config, capability matrix, secret references | Honest "setup needed" states |
| 5 | UI/UX | Operations console, WCAG AA, status = colour + text + icon | Must follow the project design system |
| 6 | Security | RBAC, TLS, SSRF/command-injection defences, SNMPv2c exception documented | SNMPv2c = clear text, isolate it |
| 7 | ISO alignment | Control reference table, no compliance claim | Keep light |
| 8 | Architecture | Preserve existing portal; DB across VM/host boundary with least-privilege role | Shared failure domain flagged |
| 9 | Build workflow | Vertical slices in a given order | Reordered in my plan (scanner after SNMP) |
| 10 | Tests + acceptance | Unit/integration/UI/security/perf/backup tests; a feature is done only with success, failure, permission, empty and provenance covered | Becomes the Definition of Done |
| 11 | Deliverables | 11 kinds of document + working app | Mapped in 06 |

## 4. Hard rules extracted (non-negotiable)

1. **Read-only.** No reboot, no remediation, no device config change, no SNMP SET, no agent install, no firewall change.
2. **Scan only configured and approved CIDRs.** No allowlist = no scan. No credential guessing, brute force, exploit checks, floods.
3. **No fabrication.** No invented devices, metrics, links, alerts, scan results, or compliance status. Demo data is labelled and cannot be mistaken for live.
4. **Honest states.** A failed ping is "No response", not "Down". Missing is "Unknown/Stale", never 0 or green.
5. **Secrets by reference only.** Never in source, logs, URLs, client code, screenshots or demo data.
6. **SNMPv2c exception.** Unique non-default community, read-only MIB view, UDP 161 limited to the collector's fixed IP, isolated management network or tunnel. If that cannot be verified, polling stays disabled and is shown as blocked.
7. **No production change without authorisation** (DB, firewall, Hyper-V, Podman, app config).
8. **Standards are references, not claims.**

## 5. Where the prompt is ambiguous or needs a decision

See `02-findings-conflicts.md` (15 findings) and `07-open-questions.md` (20 questions, each with a recommended default). The three that block design: **Q-01** (DB host conflict), **Q-02** (module vs separate app), **Q-03** (collector placement).

## 6. What "done" means for this planning step

- Prompt fully read and decomposed (this file).
- Repository inspected read-only; stack known.
- Conflicts and risks listed with evidence.
- Enhanced prompt, suggestions, design and phased plan written.
- Questions listed with defaults so work can start on a single "accept defaults".
- **No code written.**
