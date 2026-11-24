# Open questions and decisions needed

Each has a recommended default. If you reply "accept defaults", the defaults are used and recorded as assumptions. Generated from `session-log.json`.

## A. Facts that conflict

### Q-01 · Blocker · Answered

- **Question:** Which is right for the physical database server: 10.205.64.47 / Windows Server 2019 (project CLAUDE.md) or 10.205.65.47 / Windows Server 2022 (the prompt)?
- **Why it matters:** Different subnet changes firewall rules and routing between the VM and the DB; the OS changes PostgreSQL service and backup details.
- **Recommended default:** Treat 10.205.64.47 / WS2019 as current (matches the repo and the same /24 as the VM) until you confirm. Keep host and port in config only.
- **Answer:** Accepted recommended default: Treat 10.205.64.47 / WS2019 as current (matches the repo and the same /24 as the VM) until you confirm. Keep host and port in config only.

## B. Architecture

### Q-02 · Blocker · Answered

- **Question:** Should monitoring be a new module inside the existing ITAM portal (same login, same UI shell), or a separate application?
- **Why it matters:** Decides auth reuse, release pipeline reuse, blast radius and UI consistency.
- **Recommended default:** Same portal for UI, auth and release pipeline; new PostgreSQL schema `mon`; collectors in a SEPARATE container so a stuck poll can never freeze the portal.
- **Answer:** Accepted recommended default: Same portal for UI, auth and release pipeline; new PostgreSQL schema `mon`; collectors in a SEPARATE container so a stuck poll can never freeze the portal.

### Q-03 · Blocker · Answered

- **Question:** Where do collectors run? Options: (a) a collector container on the Ubuntu VM; (b) a small Windows collector on the physical host or another Windows machine; (c) both.
- **Why it matters:** A Linux container cannot use DCOM/WMI; it can use WinRM, SNMP, ICMP and TCP. Hyper-V cmdlets need PowerShell on Windows (local or via WinRM).
- **Recommended default:** (a) for SNMP, ping, TCP, TLS and WinRM; add (b) only if WinRM turns out to be blocked or too limited on the 2012-era hosts.
- **Answer:** Accepted recommended default: (a) for SNMP, ping, TCP, TLS and WinRM; add (b) only if WinRM turns out to be blocked or too limited on the 2012-era hosts.

### Q-04 · High · Answered

- **Question:** Is WinRM (HTTPS preferred) allowed from the VM to the Windows servers and Hyper-V hosts, and can a dedicated read-only service account be created (domain or local)?
- **Why it matters:** This is the main agentless route for Windows and Hyper-V telemetry. No account, no data.
- **Recommended default:** WinRM over HTTPS, one dedicated non-interactive account, read-only rights (Performance Monitor Users, Remote Management Users, WMI namespace read, Hyper-V read-only role). Nothing is enabled until you authorise it per server.
- **Answer:** Accepted recommended default: WinRM over HTTPS, one dedicated non-interactive account, read-only rights (Performance Monitor Users, Remote Management Users, WMI namespace read, Hyper-V read-only role). Nothing is enabled until you authorise it per server.

## C. Scope and scale

### Q-05 · High · Answered

- **Question:** Approximate counts: physical Windows hosts, VMs, Hyper-V hosts, Juniper/Cisco devices, subnets, and users of the portal.
- **Why it matters:** Sizes polling load, storage and retention. Also decides whether PostgreSQL alone is enough.
- **Recommended default:** Assume up to 50 hosts, 500 VMs, 60 switches/routers, 40 subnets, 20 users. Design so 10x is a config change, not a rewrite.
- **Answer:** Accepted recommended default: Assume up to 50 hosts, 500 VMs, 60 switches/routers, 40 subnets, 20 users. Design so 10x is a config change, not a rewrite.

### Q-06 · High · Answered

- **Question:** Hyper-V: which versions (2012 R2 to 2025), standalone or failover-clustered, and are VMs replicated?
- **Why it matters:** Decides which cluster/replication checks exist and which WMI namespace/cmdlets apply.
- **Recommended default:** Support both; detect version per host at first contact and record it.
- **Answer:** Accepted recommended default: Support both; detect version per host at first contact and record it.

### Q-07 · High · Answered

- **Question:** Juniper and Cisco: exact models and OS versions; is the management network isolated; can the community string be limited to a read-only view and the collector's source IP?
- **Why it matters:** SNMPv2c sends the community string in clear text. Without isolation and source filtering it must stay disabled (per the prompt).
- **Recommended default:** Start with 1-2 pilot devices. Poll only after the three safeguards (unique community, read-only view, source-IP ACL) are confirmed on that device.
- **Answer:** Accepted recommended default: Start with 1-2 pilot devices. Poll only after the three safeguards (unique community, read-only view, source-IP ACL) are confirmed on that device.

### Q-16 · Medium · Answered

- **Question:** Windows Server 2012 / 2012 R2 hosts: are they still in extended-support, and what PowerShell/WMF version do they run?
- **Why it matters:** Old PowerShell limits what WinRM can do; unpatched hosts raise the risk of exposing a management port.
- **Recommended default:** Treat patch status as unknown; query via CIM only where PowerShell 4+ exists; flag every unsupported OS in the portal's coverage matrix.
- **Answer:** Accepted recommended default: Treat patch status as unknown; query via CIM only where PowerShell 4+ exists; flag every unsupported OS in the portal's coverage matrix.

### Q-17 · Low · Answered

- **Question:** Server hardware out-of-band (iLO / iDRAC / IMM) in scope now or later?
- **Why it matters:** Hardware sensor health comes from there, not from the OS.
- **Recommended default:** Later phase; capability shown as 'not collected' until then.
- **Answer:** Accepted recommended default: Later phase; capability shown as 'not collected' until then.

## D. Scanning

### Q-08 · High · Answered

- **Question:** Which CIDRs and VLANs may be scanned, which are excluded, what scan rate, and what maintenance window?
- **Why it matters:** The scanner will refuse anything not on the allowlist, so an empty allowlist means no scan runs.
- **Recommended default:** Empty allowlist; reachability-only; max 20 probes per second; no port scanning; manual runs only until you approve a schedule.
- **Answer:** Accepted recommended default: Empty allowlist; reachability-only; max 20 probes per second; no port scanning; manual runs only until you approve a schedule.

## E. Alerts

### Q-09 · High · Answered

- **Question:** Email: which SMTP relay (the portal's existing e-mail settings?), which recipients, which severities, any escalation?
- **Why it matters:** Email is the primary external alert channel. Delivery cannot be claimed until tested.
- **Recommended default:** Reuse the portal's existing mailer settings; Critical emails immediately, Warning in an hourly digest; recipients configurable per rule; shown as 'setup needed' until a test mail succeeds.
- **Answer:** Accepted recommended default: Reuse the portal's existing mailer settings; Critical emails immediately, Warning in an hourly digest; recipients configurable per rule; shown as 'setup needed' until a test mail succeeds.

### Q-10 · High · Answered

- **Question:** If the VM or the physical host dies, who tells you? Can a second, independent place (another PC or server) send a 'portal is silent' email?
- **Why it matters:** The portal VM and the database share one physical host, so the monitoring system cannot report its own total failure.
- **Recommended default:** A tiny independent dead-man's-switch check (a scheduled task on a different machine that calls a health URL and emails on failure).
- **Answer:** Accepted recommended default: A tiny independent dead-man's-switch check (a scheduled task on a different machine that calls a health URL and emails on failure).

## F. Security and access

### Q-11 · High · Answered

- **Question:** Roles: keep ADMIN/USER with per-module grants, or add viewer / operator / administrator / auditor?
- **Why it matters:** The prompt lists four roles; the portal has two groups plus grants. Changing the model touches every permission test.
- **Recommended default:** Keep ADMIN/USER and add monitoring grants: view, acknowledge, configure, scan, export. Add an auditor view of the audit trail.
- **Answer:** Accepted recommended default: Keep ADMIN/USER and add monitoring grants: view, acknowledge, configure, scan, export. Add an auditor view of the audit trail.

### Q-12 · High · Answered

- **Question:** Where may secrets (SNMP community, WinRM account) be stored? There is no vault today.
- **Why it matters:** The prompt forbids secrets in code, URLs, logs, UI.
- **Recommended default:** Podman secrets on the VM mounted read-only into the collector; the database stores only a secret NAME; never returned to the browser.
- **Answer:** Accepted recommended default: Podman secrets on the VM mounted read-only into the collector; the database stores only a secret NAME; never returned to the browser.

## G. Operations

### Q-13 · Medium · Answered

- **Question:** Retention: how long to keep raw samples, rolled-up samples, events and audit records? How much disk is free on the DB host?
- **Why it matters:** Time-series data is the fastest-growing part.
- **Recommended default:** Raw 14 days, 5-minute roll-ups 13 months, hourly roll-ups 3 years, events 1 year, audit 3 years (or your policy).
- **Answer:** Accepted recommended default: Raw 14 days, 5-minute roll-ups 13 months, hourly roll-ups 3 years, events 1 year, audit 3 years (or your policy).

### Q-14 · Medium · Answered

- **Question:** Is there an independent backup destination (not on the physical host) for the database and the secrets?
- **Why it matters:** The prompt flags the shared failure domain. A backup on the same host is not a backup.
- **Recommended default:** Existing backup feature plus a copy to a network share on a different machine; restore drill documented.
- **Answer:** Accepted recommended default: Existing backup feature plus a copy to a network share on a different machine; restore drill documented.

### Q-15 · Medium · Answered

- **Question:** Can the dev PC reach any real switches or servers for testing? If not, is an SNMP/WinRM simulator acceptable for development?
- **Why it matters:** Dev is separate from production; nothing may be tested against production without authorisation.
- **Recommended default:** Develop against simulators (recorded SNMP walks, mocked WinRM). Real-device tests only on a named pilot device, read-only, with your sign-off.
- **Answer:** Accepted recommended default: Develop against simulators (recorded SNMP walks, mocked WinRM). Real-device tests only on a named pilot device, read-only, with your sign-off.

## H. Delivery

### Q-18 · Medium · Answered

- **Question:** Phasing: agree to deliver Phase 1 (inventory, Windows/Hyper-V health, email alerts) before the scanner and topology?
- **Why it matters:** The prompt is a very large scope. Value arrives earlier and risk drops if it ships in slices.
- **Recommended default:** Yes - see 06-implementation-plan.md.
- **Answer:** Accepted recommended default: Yes - see 06-implementation-plan.md.

### Q-19 · Low · Answered

- **Question:** Standards mapping: full ISO table, or a short control-reference table only?
- **Why it matters:** Full mapping needs authorised assessment and owners; a reference table is cheap.
- **Recommended default:** Short reference table with owner/gap columns, clearly labelled 'not a certification claim'.
- **Answer:** Accepted recommended default: Short reference table with owner/gap columns, clearly labelled 'not a certification claim'.

### Q-20 · Medium · Answered

- **Question:** Which git branch should the plan files be committed to, and should the later build go on its own branch?
- **Why it matters:** The current branch (redesign/ui-ux-pro-max) is unrelated UI work.
- **Recommended default:** Commit docs to main after you review; build on a new branch `feature/monitoring`.
- **Answer:** Accepted recommended default: Commit docs to main after you review; build on a new branch `feature/monitoring`.

### Q-21 · High · Answered

- **Question:** Please sign in on http://127.0.0.1:8431 in the browser pane with your own account (or tell me to create a temporary test account in the dev database) so I can check the Monitoring page visually.
- **Why it matters:** The demo account is not available here and I will not guess or reset credentials.
- **Recommended default:** You sign in; I then view Monitoring > light/dark, narrow width, keyboard.
- **Answer:** Make a test account (done; MONTEST, now inactive)
