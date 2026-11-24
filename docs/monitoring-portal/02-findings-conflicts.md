# Findings, conflicts and risks

What was found while reading the prompt and inspecting the repository. Evidence is cited so each can be re-checked. Generated from `session-log.json`.

| ID | Severity | Finding | Status |
|---|---|---|---|
| F-01 | Info | Existing portal stack is known, so the stack question in the prompt is answered | Verified |
| F-02 | Blocker | Database host IP and OS differ between the prompt and the project notes | Open |
| F-03 | High | 'Verify current guidance online' conflicts with the offline rule | Open |
| F-04 | High | Role model mismatch | Open |
| F-05 | High | No SNMP or WinRM client library is vendored; Python 3.14 compatibility unproven | Open |
| F-06 | High | A Linux container cannot use WMI/DCOM; Hyper-V data needs PowerShell semantics | Open |
| F-07 | Medium | Time-series in plain PostgreSQL on a Windows host | Open |
| F-08 | Medium | ICMP and ARP from a rootless container are limited | Open |
| F-09 | High | Monitoring system and its database share one physical host and one failure domain | Open |
| F-10 | Medium | Windows Server 2012 / 2012 R2 are past standard support | Open |
| F-11 | Low | Prompt hygiene: duplicated and malformed text | Open |
| F-12 | High | Scope is too large for one pass | Open |
| F-13 | Medium | Project design rules constrain the topology map and charts | Open |
| F-14 | Medium | Existing ITAM asset register can be linked to monitored hosts | Open |
| F-15 | Low | Plan files not committed | Noted |

### F-01 · Info · Existing portal stack is known, so the stack question in the prompt is answered

- **Evidence:** portal/requirements.txt (starlette 0.47.3, uvicorn, psycopg 3.3.6 pool, orjson, openpyxl, reportlab, ldap3); portal/app/*.py incl. scheduler.py, mailer.py, auth.py; deploy/ (Containerfile, Quadlet, updater, signed .itamrel); frontend built by esbuild, offline.
- **Impact:** The prompt says 'do not assume a stack, inspect first'. Inspection answers it: extend the existing Python/Starlette/PostgreSQL portal.
- **Action / recommendation:** Reuse auth, mailer, scheduler pattern, audit/activity log, UI shell, backup and release pipeline. Do not introduce a new framework.

### F-02 · Blocker · Database host IP and OS differ between the prompt and the project notes

- **Evidence:** Prompt sec.3/8: 10.205.65.47, Windows Server 2022. Project CLAUDE.md: 10.205.64.47, Windows Server 2019. VM 10.205.64.25 agrees in both.
- **Impact:** Wrong IP = wrong firewall and DB connection; different subnet suggests either a typo or a routed path.
- **Action / recommendation:** Ask user (Q-01). Keep host/port in config; verify with a read-only connectivity check from the VM before relying on either.

### F-03 · High · 'Verify current guidance online' conflicts with the offline rule

- **Evidence:** Prompt sec.5, 7 ask to verify design/accessibility and standards editions. Project CLAUDE.md: no CDN, no internet at run time, anywhere.
- **Impact:** Ambiguity could lead to runtime calls (fonts, CDNs, online lookups such as MAC-vendor APIs or NVD).
- **Action / recommendation:** Research is a build-time activity only. Everything shipped is vendored (fonts, icons, MAC vendor table, MIB files, libraries).

### F-04 · High · Role model mismatch

- **Evidence:** Prompt sec.6: viewer/operator/administrator/auditor. Portal: groups ADMIN/USER, row scoping, per-module grants (portal/README.md 'Who can do what').
- **Impact:** Adding four new roles would break the established permission tests and mental model.
- **Action / recommendation:** Recommend monitoring grants on the existing model (Q-11).

### F-05 · High · No SNMP or WinRM client library is vendored; Python 3.14 compatibility unproven

- **Evidence:** portal/requirements.txt has none. Portal runs on Python 3.14 (project CLAUDE.md).
- **Impact:** The two core collectors depend on libraries that must be vendored as wheels for offline install, and must work on this Python version.
- **Action / recommendation:** Phase 0 spike: choose between a pure-Python SNMP library and the net-snmp command-line tools in the collector image; same for WinRM (pywinrm + NTLM/Kerberos). Verify before committing the design.

### F-06 · High · A Linux container cannot use WMI/DCOM; Hyper-V data needs PowerShell semantics

- **Evidence:** General platform knowledge (verify): WMI over DCOM is Windows-to-Windows; Linux uses WinRM. Hyper-V cmdlets (Get-VM, Get-VMHost, Measure-VM, Get-VMReplication) run in PowerShell on the host.
- **Impact:** Collector placement and the credential/permission model hinge on this (Q-03, Q-04).
- **Action / recommendation:** Primary: WinRM HTTPS from the VM running read-only PowerShell/CIM queries. Fallback: Windows-side collector. Decide in Phase 0.

### F-07 · Medium · Time-series in plain PostgreSQL on a Windows host

- **Evidence:** DB runs natively on Windows; TimescaleDB availability for the installed PostgreSQL 18 on Windows is unverified.
- **Impact:** Unbounded sample tables will bloat; queries get slow.
- **Action / recommendation:** Design for native declarative partitioning (by day) plus roll-up tables run by the portal's scheduler. Treat TimescaleDB as an optional later optimisation, not a dependency.

### F-08 · Medium · ICMP and ARP from a rootless container are limited

- **Evidence:** General platform knowledge (verify): raw sockets need CAP_NET_RAW; ARP is same-subnet only; container networking may NAT.
- **Impact:** The scanner may not see MAC addresses; ping may fail even when hosts are up.
- **Action / recommendation:** Prefer evidence from the network: read ARP and MAC tables from the routers/switches by SNMP. Use TCP-connect probes as fallback; label ICMP failure as 'No response', never 'Down'.

### F-09 · High · Monitoring system and its database share one physical host and one failure domain

- **Evidence:** Prompt sec.8 itself notes it; VM 10.205.64.25 is a Hyper-V guest of the DB server.
- **Impact:** If the host fails, no alert is sent, because the alerting system is down with it.
- **Action / recommendation:** Independent dead-man's-switch on another machine; independent backup copy (Q-10, Q-14).

### F-10 · Medium · Windows Server 2012 / 2012 R2 are past standard support

- **Evidence:** General knowledge: mainstream/extended support ended 2023; paid ESU was the only route (believed to end October 2026 - verify against official Microsoft pages).
- **Impact:** Unpatched hosts, old PowerShell, possible TLS limits for WinRM HTTPS.
- **Action / recommendation:** Show OS support status per host in inventory; raise a recurring 'unsupported OS' finding; do not weaken the portal's security to suit them.

### F-11 · Low · Prompt hygiene: duplicated and malformed text

- **Evidence:** Stray '- -' bullets at lines 174, 222, 225; confirmed-environment facts repeated in sec.3 and sec.8; 'ask me first' rule clashes with project rule 'make reasonable calls instead of stopping to ask'.
- **Impact:** Agent may over-ask or mis-parse.
- **Action / recommendation:** Fixed in 03-enhanced-prompt.md: one facts section, one question gate with defaults.

### F-12 · High · Scope is too large for one pass

- **Evidence:** 11 functional areas A-I plus ISO mapping, 11 deliverable types, and a full acceptance list.
- **Impact:** Risk of half-built breadth and unverified claims.
- **Action / recommendation:** Phased plan with a gate after each phase (06-implementation-plan.md).

### F-13 · Medium · Project design rules constrain the topology map and charts

- **Evidence:** Project CLAUDE.md: vendored Fira fonts, Carbon icons, WCAG 2.2 AA, 'Swiss' + vivid layer, no CDN, must not look AI-generated.
- **Impact:** No external graph/chart library from a CDN; a graph library must be vendored or the map hand-built in SVG.
- **Action / recommendation:** Reuse the portal's own chart code (ui/Chart); build a small SVG topology renderer with a text/table alternative.

### F-14 · Medium · Existing ITAM asset register can be linked to monitored hosts

- **Evidence:** portal/app has inventory_match.py, netid.py, swobs.py (software observations), endpoint_report.py.
- **Impact:** Without linking, monitoring creates a second, conflicting asset list.
- **Action / recommendation:** Match monitored host to ITAM asset by serial/hostname/IP with a human-confirmed link; never auto-overwrite.

### F-15 · Low · Plan files not committed

- **Evidence:** Current branch redesign/ui-ux-pro-max; no commit requested for this planning work.
- **Impact:** Files exist only locally until committed.
- **Action / recommendation:** Q-20.
