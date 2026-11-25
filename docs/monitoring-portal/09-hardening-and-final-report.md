# 09 - Hardening results and dev-stage final report

Written 2026-11-25 at the end of the dev stage (P1 to P8) on `feature/monitoring`. Nothing is pushed. **Everything below was tested against simulators and the dev database on the dev PC. No real server, switch or network has been touched.** That is the single most important sentence in this report.

## 1. What was tested against real systems and what was not

| Area | Real system | Simulator / synthetic | Status |
|---|---|---|---|
| PostgreSQL (schema, partitions, functions, CHECKs, retention) | Yes - the dev PC's PostgreSQL | - | Tested in rolled-back transactions. **Not** the production server (10.205.64.47). |
| Windows / Hyper-V reading (WinRM) | **No** | Simulated documents for 5 demo hosts | Transport raises "not implemented"; parsers tested on synthetic JSON |
| SNMP (Juniper / Cisco) | **No** | Simulated switch walk (DEMO-SW-CORE) | Transport raises "not implemented"; parser, rate maths, evidence tested on synthetic data |
| Reachability (ICMP / TCP) | **No** | Simulated profiles | Transport raises "not implemented" |
| Active subnet probing | **No** | Simulated probe on 192.0.2.0/24 only | Real probe raises "not implemented"; an *evidence* scan reads stored ARP data and sends nothing |
| E-mail alerts | Not sent to real recipients | Outbox tested | Test-send exists; not run against a real relay |
| Collector as its own container / database role | **No** | Collector cycle run in-process on the dev PC | `deploy/host/mon-roles.sql` and the Quadlet file are written but **not run or installed** |
| Browser | Yes - every page was opened in a real browser on a separate copy of the portal | - | Dark theme and narrow width **not** checked on most pages |

Nothing in the portal says "available" for any metric: every capability is "planned" or "simulated" (`mon_adapters.py`; a test enforces it).

## 2. Security tests (`tests/test_mon_security.py`, 50 cases)

- **Route matrix:** every `/api/mon/*` route (51 method/path pairs, found automatically) returns 401 to an anonymous caller and 403 to a signed-in user with no monitoring grant. Only two are open by design: `/api/mon/pulse` (public, says only alive / not alive) and `/api/mon/me` (your own grants). Every POST also refuses a request without the portal header, even from an administrator. A guard test fails if route discovery ever stops finding routes.
- **Scanner allowlist bypass:** 20+ ranges refused (public, loopback, link-local, multicast, 0.0.0.0, reserved, CGNAT, IPv6, host bits set, a whole /8 or /16, injected text). Ordinary private ranges are accepted but never allowed automatically.
- **Found and fixed:** `0.0.0.0/8` (and any short prefix overlapping the special blocks) was accepted, because Python's `is_unspecified` / `is_loopback` flags describe single addresses only. The allowlist now also refuses any range that *overlaps* 0/8, 127/8, 169.254/16, 224/4 or 240/4.
- **Hostile input:** script tags, shell characters, SQL fragments, path traversal and over-long names are refused as asset names; URLs, ports, command substitution and newlines are refused as management addresses; a credential can only be a lower-case name, never a secret.
- **No shell, no SET, no write path:** a source scan finds no `subprocess`, `os.system`, `shell=True`, `eval` or `exec` in any monitoring module; no SNMP SET anywhere; every real transport class exposes only `source` and `run`.
- **No secret in the source:** a scan of the monitoring modules, tests and deploy files finds no secret-looking literal.
- **Redaction:** the audit viewer hides secret-looking values (flags and credential *names* are kept); CSV exports neutralise formula-like cells; exports need the `export` grant (and `audit` for the audit trail) and are logged.

Not covered (needs real systems or a separate effort): TLS / certificate handling on real WinRM, a real SNMP source-IP ACL, rate limiting of the login, penetration testing by someone other than the author.

## 3. Scale test (`portal/db/mon_scale_test.py`)

One rolled-back transaction, synthetic rows in 2030 partitions that vanish on rollback (checked: 0 assets and 0 partitions left behind). **Numbers are for the dev PC and its PostgreSQL only.**

| What | Result |
|---|---|
| 200 assets x 10 series x 8 days at 10 minutes = 2,304,000 measurements inserted | 13.8 s (about 167,000 rows/s) |
| Capacity forecast for all 400 disks | 0.77 s |
| Latest value of every series for one asset | 0.02 s |
| Last hour of one series (a chart) | under 0.01 s |
| Capacity table as CSV | 0.82 s |

For comparison, 200 servers polled once a minute with 30 series each is about 6,000 rows a minute. Not measured: the production server's hardware, 1,000+ assets, concurrent users, the alert engine under load, and a real collector with slow or dead hosts at scale.

## 4. Backup and restore drill

`portal/db/restore_drill.py` (existing) was **extended to cover the `mon` schema**: it now compares the row count of all 21 monitoring tables (the daily sample partitions through their parent), checks that the retention functions exist in the restored copy, that the retention policy is identical, and warns if the partition count differs. Run on 2026-11-25: dump of the live dev database (4.2 MB) restored into a scratch database and compared - **PASSED, 72 tables**. The scratch database was kept (`--keep`) because your rule is that nothing is deleted without your phrase; see the closing message for its name and the `DROP` line.

**Not done:** an independent backup target (Q-14), and the update + rollback drill through the signed-release updater (nothing from this branch has been released).

## 5. Threat model (short form)

| Threat | Where | Control | Evidence |
|---|---|---|---|
| Scanner used as a pivot | Scanner | Allowlist (admin only), private ranges only, at most a /22, exclusions, re-check every pass, rate cap, one scan at a time, audited | `test_mon_scan.py`, `test_mon_security.py` |
| SNMP community leaked | Credentials, logs, API, audit | Credentials are names only (no column for a secret); secret-looking values redacted; errors scrubbed | `test_mon_snmp.py`, `test_mon_reports.py` |
| SNMP write / device change | Collector | Read-only verbs enforced in code; no SET anywhere; real transport not built | `test_mon_security.py` |
| Hostile device text (hostnames, sysDescr, LLDP names) | Parsers, UI | Length limits and character cleaning on the way in; the UI builds text nodes, not HTML (not separately tested in a browser with hostile text) | `test_mon_snmp.py` |
| Spreadsheet formula injection | CSV | Leading `=`, `+`, `-`, `@` neutralised | `test_mon_reports.py` |
| Privilege escalation | API | Grants checked on the server for every route; matrix test | `test_mon_security.py` |
| Silent data loss | Retention | Ships OFF, typed phrase, whole days only, minimum 30 days, audited | `test_mon_retention.py` |
| Monitoring stops and nobody notices | Whole system | Heartbeat, silence check with an outside script, self-monitor | `test_mon_health.py` |
| False "down" | Alerts, scanner, topology | "No response" is never "down"; stale evidence is labelled, not turned into an outage | tests in each module |

## 6. Standards reference table (an orientation, **not a compliance or certification claim**)

| Reference | How the design relates |
|---|---|
| OWASP ASVS (access control, input validation, logging) | Server-side grants on every route, validated input, redacted audit trail |
| NIST SP 800-137 (continuous monitoring) | Defined metrics, intervals, freshness states, a monitor for the monitor |
| NIST SP 800-92 (log management) | Separate audit trail, retention policy, redaction |
| CIS Controls: inventory of assets, network monitoring | Inventory, subnet scan evidence, "not in the inventory" findings |
| ISO/IEC 27001 Annex A (monitoring, logging, change control) | Audited changes, typed confirmation for destructive settings |
| RFC 1157 / 3416 / 3418 (SNMP), RFC 2863 (IF-MIB), RFC 2922 / IEEE 802.1AB (LLDP) | Read-only GET / GETBULK, 64-bit counters, neighbour evidence |
| RFC 5737 (documentation addresses) | The fictional demo network 192.0.2.0/24 |

## 7. Known limits and decisions that are yours

1. **First real use is the production validation stage** and needs your authorisation per host or device: real WinRM, SNMP and probe transports are not written.
2. **Retention is OFF.** Do not switch it on in production until you have chosen the keep period.
3. **Before running** `deploy/host/mon-roles.sql` or installing the collector container, review it: it creates a database role and grants.
4. Forecasts and the topology map have only been seen on synthetic or simulated data.
5. Honest gaps: no memory / CPU / switch-port capacity forecasts; no scheduled or e-mailed reports; fixed-layout network map; scan results, alert history and evidence are not pruned; dark theme and narrow width unchecked on most pages.
6. Dev database leftovers (removal needs `CONFIRM DELETE <ITEM-ID>`): the retired test asset INVTEST-SW-1 and credential name `snmp-demo-test-cred`, subnet `10.77.9.0/24` (not allowed), earlier demo data, the inactive MONTEST account, and the kept restore-drill scratch database.
