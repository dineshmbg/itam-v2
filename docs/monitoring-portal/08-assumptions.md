# 08 - Assumptions in force (from "accept defaults", 2026-11-24)

These are **assumptions, not verified facts**. Each is configurable and must be re-checked in Phase 0. Full wording per question is in [07-open-questions.md](07-open-questions.md).

| # | Assumption | Source | Check in |
|---|---|---|---|
| A-01 | **CONFIRMED by you (2026-11-24):** database host is 10.205.64.47 / Windows Server 2019, not 10.205.65.47 / WS2022. Host and port live in config only. | Q-01 | production validation: read-only connectivity check |
| A-02 | Monitoring is a module of the existing ITAM portal (shared login, UI shell, release pipeline); new schema `mon`. | Q-02 | P1 |
| A-03 | Collectors run in a separate container on the Ubuntu VM; a Windows-side helper only if WinRM proves insufficient. | Q-03 | P0 |
| A-04 | WinRM over HTTPS with one dedicated read-only account; nothing is enabled on any server by the tool - you run the steps. | Q-04 | P0 pilot host |
| A-05 | Scale: up to 50 hosts, 500 VMs, 60 network devices, 40 subnets, 20 users; design for 10x. | Q-05 | P0 (replace with real counts) |
| A-06 | Hyper-V: support standalone and clustered, versions detected per host. | Q-06 | P2 |
| A-07 | SNMPv2c polling only after per-device safeguards (unique community, read-only view, collector-IP ACL, isolated management network) are confirmed; pilot with 1-2 devices. | Q-07 | P4 |
| A-08 | Scan allowlist starts empty; reachability only; max 20 probes/s; manual runs only; no port scanning. | Q-08 | P5 |
| A-09 | Email reuses the portal's mailer; Critical immediate, Warning hourly digest; "setup needed" until a test mail succeeds. | Q-09 | P3 |
| A-10 | Independent dead-man's switch on another machine. | Q-10 | P3 |
| A-11 | Keep ADMIN/USER; add `mon.*` grants and an audit viewer. | Q-11 | P1 |
| A-12 | Secrets in Podman secrets; database stores names only. | Q-12 | P1 |
| A-13 | Retention: raw 14 d, 5-min roll-ups 13 months, hourly 3 years, events 1 year, audit 3 years. | Q-13 | P7 (disk on DB host unknown) |
| A-14 | Independent backup copy to a network share on a different machine. | Q-14 | P8 |
| A-15 | Development uses simulators; real devices only on a named pilot, read-only, with your sign-off. | Q-15 | P0 |
| A-16 | Windows 2012/2012 R2 patch status unknown; flagged unsupported in the portal. | Q-16 | P0 |
| A-17 | Out-of-band hardware sensors (iLO/iDRAC) deferred. | Q-17 | later |
| A-18 | Phased delivery P0-P8 with a gate after each. | Q-18 | each gate |
| A-19 | Standards: short reference table only, not a certification claim. | Q-19 | P8 |
| A-20 | Docs commit to main after your review; build on branch `feature/monitoring`. | Q-20 | now |
| A-21 | Dev-first: the whole portal is built and tested on the dev PC against simulated sources; real WinRM/SNMP are implemented and validated later, one named host/device at a time, with your authorisation. Anything unproven on real equipment is labelled "Simulated only". | your message 2026-11-24 | production validation stage |

## Still needed from you before anything REAL is touched (production validation stage only - see A-21)
Not needed for the dev stage, which runs on simulators. Defaults cannot supply these, so real contact stays **paused** until you give them:
1. Name of **one pilot Windows/Hyper-V host**, and permission to create the read-only WinRM account (you run the steps).
2. Name of **one Juniper and one Cisco pilot device**, with the SNMP safeguards done on them.
3. Confirmation of the database host address (A-01), if my default is wrong.
4. Your OK to commit these docs to main.

Until then the only possible work is offline: the simulator-based foundation (P1) could begin without touching production, if you want it.
