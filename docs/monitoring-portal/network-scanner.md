# Network scanner (Monitoring > Network scanner) - 2026-11-28

Built on the existing monitoring scanner (allowlist, exclusions, dry-run, one scan at a time). Files: `portal/app/mon_netscan.py` (probes),
`portal/app/mon_scan.py` (jobs, statuses, device detail, export), `portal/app/routes_mon_scan.py`, `portal/frontend/src/js/views/admin-monitoring-scan.js`,
tests `portal/tests/test_netscan.py` + `test_mon_scan.py`, collector rights `deploy/host/mon-roles.sql` / `check-mon-roles.sql`.

## What it does

| Part | Behaviour |
|---|---|
| Scope | Only ranges on the allowlist (private IPv4, at most a /22, admin decision). **Active probes need a second, separate admin decision per range** ("Allow active probes", off by default, audited, re-checked every collector cycle). Exclusions re-checked before each address. |
| Probes (collector only) | ICMP echo through an unprivileged socket (2 tries) or "not supported"; TCP connect to a preset (common 12 / management 8 / none) or a custom list of at most 32 ports, closed at once; reverse DNS; MAC only from the collector's own ARP table and only for addresses on its own network. No UDP, no full port range, no banners, no logins, no payload. Nothing is built into a shell command. |
| Limits | Rate 1-50 addresses/s; 8 hosts and 8 ports per host in parallel; 1 s TCP and ICMP time-outs; at most 20 s per collector cycle (polls keep running); pause / resume / cancel; partial results kept and marked partial; scopes over 256 addresses or more than 12 ports need an explicit confirmation. |
| Statuses | Reachable (an ICMP reply or a TCP accept/refusal) · Unreachable (answered in an earlier scan or known to the register / monitoring inventory, silent now, on a run that worked) · No response (new address, silence: counted, not listed as a device) · Unknown (nothing could run, or the run failed) · Excluded. Ports: open / closed / filtered (timeout - not closed) / unknown. A failed run never marks anything unreachable. |
| Not available | VLAN and wired / wireless: always "Unknown" with the reason (no switch or wireless-controller integration). MAC across a router: "not available (routed)", never the gateway's MAC. |
| Device panel | This observation with the source of every value, port table with tentative service names ("from the port number only"), earlier observations kept apart (never merged), possible register / monitoring-inventory matches with their evidence. Nothing is written to the register. |
| Export | CSV, JSON, Excel of the current filters with scan metadata; formulas escaped (a value starting `= + - @` gets a leading apostrophe); needs the `export` grant; every export, launch, dry-run and permission change is in the activity log. |

## Integration boundary (what still has to exist for real use)

1. **A running collector.** Scans are carried out only by the collector service (`python -m portal.app.mon_collector`, the `itam-collector` container on the VM). On the dev PC none runs, so a scan waits ("Waiting for the collector") - that is why scan #227 never moved.
2. **ICMP in the container.** The collector container drops all capabilities; an unprivileged ICMP socket also needs `net.ipv4.ping_group_range` to include its group. Without it ICMP shows "not supported" and reachability rests on TCP alone.
3. **Same network for MAC.** MACs appear only for ranges the collector is directly attached to. The VM (10.205.64.25) sees only its own segment.
4. **VLAN / wired / wireless** need a read-only switch (SNMP FDB/VLAN) or wireless-controller integration; the SNMP reader is still not implemented.
5. **Database rights.** After deploying, re-run `deploy/host/mon-roles.sql` on the database server (new: `mon.scan_port` insert, `mon.scan.started_at / collector_id` update) and check with `check-mon-roles.sql`.

## Decisions only the owner can make

- Which ranges, if any, may receive **active probes**, and confirming you are authorised to assess them (first validation on one small range).
- **Retention of scan results.** Today scan results are kept indefinitely (the retention job covers only time-series samples). Choose a keep period or confirm "keep".
- Whether to build the switch / wireless-controller integration (needed for VLAN and wired / wireless).
- The other portal exports (`app/export.py`, used by registers and reports) do **not** escape spreadsheet formulas; only the scanner export does. Fixing it for all exports is a separate small change.
