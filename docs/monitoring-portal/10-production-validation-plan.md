# 10 - Production validation plan

Draft 2026-11-25. **Nothing in this plan has been done and nothing starts without your written authorisation for that step.** The dev stage proved the portal on simulators (see `09-hardening-and-final-report.md`); this stage proves it against real equipment, one named host or device at a time, read-only, in small steps that can each be undone.

## 0. Ground rules for every step

1. **Read-only.** No setting on any server or device is changed by the portal or by me. Where a setting must change (WinRM, SNMP, firewall), **you run the steps**; I write them and review the result.
2. **One named target at a time.** Each step names the exact host or device. A second target needs its own authorisation.
3. **Your authorisation phrase per step**, written in chat, in the form `AUTHORISE <STEP> <HOST-OR-DEVICE>` (for example `AUTHORISE V4 DB-SRV-01`). Anything else is not authorisation. It covers that step and that target only.
4. **No secret in chat, code, git, logs or the database.** Passwords and communities go from you straight into a Podman secret file on the collector; the portal stores only the secret's *name*.
5. **Every step has a kill switch** (listed below) and leaves **evidence**: what was sent, what came back, what the portal stored, recorded in the session log.
6. **Shadow mode first** (V7): data is collected and shown, but **no e-mail and no ticket** until the test-send has passed and a person has reviewed the false positives.
7. **I never**: enable WinRM or SNMP remotely, install anything on a server or device, use a credential you typed into chat, scan a range that is not on the allowlist, switch retention on, push or merge without your word.

## 1. Decisions I need from you before V1 (small, but they are yours)

| # | Decision | My recommendation |
|---|---|---|
| D1 | Pilot Windows host (and, separately, a pilot Hyper-V host) | A non-critical member server first, then one Hyper-V host |
| D2 | One Juniper and one Cisco pilot device | Access or distribution switch, not the core |
| D3 | Collector placement | The Ubuntu VM (10.205.64.25) as a separate container, as designed (Q-03); a Windows collector only if WinRM from Linux fails |
| D4 | Merge / push: the release pipeline builds from committed code; `feature/monitoring` is local only | Push the branch (private if possible; the GitHub repo is **public** - first confirm no real names or addresses in the monitoring docs), merge to `main`, then build a signed release |
| D5 | E-mail relay and the first recipient (for V7) | One person's address only |
| D6 | First range for the scanner pilot | A /28 you own and know |
| D7 | Retention | Stays OFF until after V7; you pick the keep period |
| D8 | Hyper-V read access (see V4b): constrained endpoint vs. the broad Hyper-V Administrators group | Constrained endpoint |

### Your answers (2026-11-26)

| # | Answer |
|---|---|
| D1 | Pilot Windows and Hyper-V hosts: named at V4 |
| D2 | Juniper and Cisco pilots: named at V5 |
| D3 | Collector: separate container on the Ubuntu VM |
| D4 | Check the branch for real names / addresses / secrets, show the result, then push, merge and release on your go |
| D5 | E-mail: the portal's existing SMTP relay; the one recipient named at V7 |
| D6 | First scan range: decided at V6 |
| D7 | Retention stays OFF until after shadow mode |
| D8 | Hyper-V read through a constrained (JEA) endpoint that allows only read commands |

## 2. Steps

| Step | What | Who acts | First real contact | Gate to pass | Kill switch |
|---|---|---|---|---|---|
| **V0** | Pre-flight: answer D1-D8; I re-run the full test suite and the restore drill; you review `deploy/host/mon-roles.sql` | You + me | none | Suite green, drill passes, decisions recorded | n/a |
| **V1** | Database role on the production server (10.205.64.47): you run `mon-roles.sql` and set the collector role's password; I give a read-only check that the role can do exactly what it should and nothing else | You run, I verify | The database, read-only check | Role can read config, insert samples, call `apply_retention`/`ensure_sample_partitions`; **cannot** alter targets, credentials, alerts or the allowlist | `REVOKE`/`ALTER ROLE ... NOLOGIN` |
| **V2** | Release and collector container on the VM: build a signed release (existing pipeline, backup + health check + auto-rollback), install the Quadlet unit, put the secret files in place; capability test from inside the container: ICMP, TCP, UDP 161 egress | You + me | The VM only | Collector heartbeat shows in Monitoring; self-monitor green; capability test results recorded; **no targets switched on** | `systemctl stop` the collector unit; updater rollback |
| **V3** | Reachability (ICMP/TCP) to **one named host**: I implement the real transport (the management address must be passed to it), tested against a local listener first; then one cycle against your host | Me, then you authorise | One ping and the ports you choose, to one host | Result matches what you know (reachable / refused / silent); "no response" is shown as no response; nothing else sent | Switch the target off in Inventory |
| **V4a** | WinRM (HTTPS) read-only to **one Windows host**: you run the host-side steps in Appendix A; I vendor the WinRM client library as wheels (offline rule), implement the transport, compare a real reply with the simulated document, store a redacted copy as a test fixture | You then me | One read-only query set to one host | Every metric matches what you see on the host (CPU, memory, disks, uptime, services); a metric the account cannot read shows "permission denied", never 0 | Switch target off; disable the account; remove the firewall rule |
| **V4b** | Hyper-V on **one host**: same, with the read-only approach from D8 | You then me | One read-only query set | VM list, states, checkpoints, replication match Hyper-V Manager | Same |
| **V5a** | SNMPv2c to **one Juniper**: you do the four safeguards (Appendix B); the portal refuses to enable the target until they are ticked; I vendor an SNMP library, implement GET/GETBULK only, record a redacted walk as a fixture | You then me | GET/GETBULK to one device | Interface states, counters, rates, LLDP/ARP/MAC match the device's own CLI; collector's source IP is the only allowed client | Switch target off; remove the community / client-list entry on the device |
| **V5b** | Same for **one Cisco** (CDP, different MIBs) | You then me | Same | Same | Same |
| **V6** | Scanner pilot on the **/28 from D6**: I implement the real active probe; dry-run first, rate 5/s, exclusions set; then one scan | Me, then you authorise | One probe per address in that /28 | Responders match what you know; unknown devices appear as "not in the inventory"; "no response" never called down | Cancel the scan; un-allow the range |
| **V7** | Shadow mode, about two weeks: pilots polled, alerts in the portal only, no e-mail; send one test e-mail, then enable e-mail for **one** recipient; weekly review of every alert (true / false / why) | You review, I adjust thresholds | Continuous, read-only | No unexplained false positive for a week; no collector crash; no growth surprise in the database | Switch the targets off; stop the collector |
| **V8** | Widen in batches you approve (each batch recorded in the audit trail); decide retention; independent backup target (Q-14); update + rollback drill through the real updater; final report v2 | You | Batches | Each batch clean for a week before the next | Per batch |

## 2a. V1 runbook - the collector's database role (rehearsed 2026-11-26, NOT yet run on production)

**Order correction:** the `mon` schema is created by the portal when it first starts a release that contains monitoring. So the portal half of V2 (deploy the signed release, no collector yet) comes **before** V1; the collector container comes after V1.

**Rehearsal on the dev PC** (in the restore-drill scratch copy, not the dev database and not production): `mon-roles.sql` applied, `check-mon-roles.sql` gave **34 of 34 PASS**, then one real collector cycle ran *as* `mon_collector`: 72 measurements written, heartbeat recorded, the only error the expected simulated one (DEMO-SRV-OLD), and an attempt by the role to switch a target on was refused by PostgreSQL ("permission denied for table target").

**On the production server (10.205.64.47), you run, as the database administrator, after the release is deployed:**
1. `psql -U postgres -d ongc_ank -f mon-roles.sql` (creates the role with no password; grants as listed in the file).
2. `psql -U postgres -c "\password mon_collector"` - type a long random password; it goes nowhere else except step 5.
3. `pg_hba.conf`: one line allowing `mon_collector` to `ongc_ank` **only from 10.205.64.25**, `scram-sha-256`; `hostssl` if the server has TLS set up (check first: `SHOW ssl;` - if it is `off`, we decide together whether to enable TLS before going further, because otherwise the collector's password crosses the LAN in a TLS-less session). Reload PostgreSQL.
4. `psql -U postgres -d ongc_ank -f check-mon-roles.sql` - every line must say PASS. Send me the output (it contains no secret).
5. At V2, on the VM: `printf '%s' '<the password>' | podman secret create itam-mon-db-password -`
Undo at any point: `ALTER ROLE mon_collector NOLOGIN;` (stops it instantly; nothing is deleted).

**Found while rehearsing, for V3:** the collector's container unit drops all Linux capabilities (`DropCapability=ALL`), so it cannot send ICMP echo (ping needs raw sockets). TCP checks work. At V3 we either add only `NET_RAW` to the collector or use TCP checks only - your call then.

## 3. What can go wrong, and what I will watch

- **Old Windows (2012 / 2012 R2):** TLS 1.2 and PowerShell 4 limits may break the query set; the transport must fail with a clear message, not silently return zeros.
- **SNMP counters:** 32-bit counters wrap on fast links; the portal already refuses a rate from 32-bit counters. Real devices may expose fewer vendor MIBs than the simulator; missing health values show "unsupported".
- **Load on a device:** one GETBULK walk per device per interval, bounded repetitions, per-device time budget. If a device's CPU rises, switch it off first and ask questions after.
- **Firewall surprises:** UDP 161 and TCP 5986 from the VM may be blocked; V2's capability test finds that before any target exists.
- **Data growth:** retention is OFF, so storage grows; V7 measures the real rate and V8 decides retention with real numbers.
- **The public repo:** nothing here should name a real device or address. Pilot names live in the database, not in git.

## 4. Evidence I will record per step

Date and time, the exact target, the exact commands or queries sent (not their secrets), the raw-but-redacted reply, what the portal stored, a comparison with what you saw on the device, the result of the gate, and anything surprising. These go into the session log (md and Excel) and a `docs/monitoring-portal/validation/` note per step.

## Appendix A - WinRM over HTTPS, read-only (DRAFT: you run it, on the pilot host, after we review it for that OS version)

1. A server certificate for WinRM (domain CA preferred; self-signed only if the collector is told to trust exactly that certificate).
2. An HTTPS listener bound to that certificate's thumbprint on TCP 5986.
3. A Windows Firewall rule that allows TCP 5986 **only from the collector's address** (10.205.64.25).
4. A dedicated, non-interactive, non-administrator account (local or domain) that is a member of **Performance Monitor Users** and **Remote Management Users**, with WMI namespace read on `root\cimv2`; its password is created by you and written straight to the collector's secret file.
5. Nothing is installed; nothing else is enabled. To undo: delete the listener, the firewall rule and the account.

I will write the exact PowerShell for your OS version at V4a. Hyper-V (V4b) needs more than this: the *Hyper-V Administrators* group gives full control and is **not** read-only, so the plan is a constrained remote endpoint that exposes only the read commands (D8).

## Appendix B - SNMPv2c safeguards (DRAFT: you run them on the pilot device; syntax to be checked against that device's OS version)

The portal will not switch a device on until you have confirmed all four:

1. **Unique community**: one long random community for this collector only, never `public` / `private`, never reused; its name (not value) is recorded in the portal.
2. **Read-only view**: the community can only read, and only the subtrees needed. Junos: a `snmp view` with `oid ... include` and a community with `authorization read-only`. IOS: `snmp-server view ... included` and `snmp-server community ... view ... RO`.
3. **Source ACL**: only the collector's address may use it (Junos `clients <collector>/32`; IOS `access-list` referenced by the community).
4. **Isolated management network**: SNMPv2c is clear text; the path between the collector and the device is a management network or a tunnel.

Nothing in the portal changes any of this on the device.
