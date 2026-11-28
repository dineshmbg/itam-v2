"""Network scanner (Monitoring). SAFE BY CONSTRUCTION, enforced here on the server (the screen is only a convenience):
  - only ranges an administrator put on the ALLOWLIST can be scanned; only private IPv4 ranges can ever be listed; at most MAX_HOSTS addresses per scan;
  - ACTIVE probes (packets sent) need a SECOND, separate per-range decision by an administrator ("allow active probes"); it is re-checked every cycle,
    so switching it off stops a running scan at once;
  - exclusions are subtracted at launch AND re-checked just before each address is touched;
  - a dry-run says exactly what would happen and touches nothing; one scan at a time; a rate limit; bounded parallelism; a time budget per collector cycle;
    pause / resume / cancel; resumable (progress = stored results); partial results are kept and marked partial;
  - "evidence" scans read address tables other devices already reported (ARP) and send NOTHING; "active" scans use mon_netscan's low-impact probes
    (ICMP echo, TCP connect to a short validated port list, reverse DNS, the collector's own ARP table) - simulated for the demo network;
  - 'no response' is never called 'down'; a failed run never marks anything unreachable; VLAN and wired/wireless are 'unknown' (no switch integration).
Nothing is deleted: exclusions are switched off, not removed; earlier observations are kept, never merged into one "device"."""
import csv
import datetime as dt
import io
import ipaddress
import json
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg.errors
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import db, mon, mon_netscan as ns
from .mon_inventory import _bad, _one, _text

MAX_HOSTS = 1022            # a /22
MIN_RATE, MAX_RATE, DEFAULT_RATE = 1, 50, 10
METHODS = ("evidence", "active")
BATCH = 500                 # addresses handled per collector cycle at most
CHECK_EVERY = 10            # re-read pause/cancel at least this often
CYCLE_BUDGET_S = 20         # a scan never holds the collector longer than this per cycle (polls keep running)
DEMO_CIDR = "192.0.2.0/24"  # documentation range (RFC 5737): the demo network
STALE_DAYS = 7              # results older than this are shown as stale
LARGE = 256                 # a scan checking more addresses than this needs an explicit confirmation
NO_SWITCH = "unknown: no switch or wireless-controller integration is connected"

DDL = [
    """CREATE TABLE IF NOT EXISTS mon.subnet (
          subnet_id BIGSERIAL PRIMARY KEY, cidr CIDR NOT NULL, name TEXT NOT NULL, site_id BIGINT REFERENCES mon.site (site_id), notes TEXT,
          scan_allowed BOOLEAN NOT NULL DEFAULT FALSE, is_demo BOOLEAN NOT NULL DEFAULT FALSE, created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          UNIQUE (cidr, is_demo))""",
    "ALTER TABLE mon.subnet ADD COLUMN IF NOT EXISTS active_allowed BOOLEAN NOT NULL DEFAULT FALSE",
    """CREATE TABLE IF NOT EXISTS mon.scan_exclusion (
          exclusion_id BIGSERIAL PRIMARY KEY, cidr CIDR NOT NULL, reason TEXT NOT NULL, active BOOLEAN NOT NULL DEFAULT TRUE, created_by TEXT NOT NULL,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    """CREATE TABLE IF NOT EXISTS mon.scan (
          scan_id BIGSERIAL PRIMARY KEY, subnet_id BIGINT NOT NULL REFERENCES mon.subnet (subnet_id), cidr CIDR NOT NULL,
          method TEXT NOT NULL CHECK (method IN ('evidence','active')), state TEXT NOT NULL CHECK (state IN ('running','paused','cancelled','done','failed')),
          rate_pps INTEGER NOT NULL CHECK (rate_pps BETWEEN 1 AND 50), total INTEGER NOT NULL, is_demo BOOLEAN NOT NULL DEFAULT FALSE, requested_by TEXT NOT NULL,
          note TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), finished_at TIMESTAMPTZ)""",
    "ALTER TABLE mon.scan ADD COLUMN IF NOT EXISTS options JSONB NOT NULL DEFAULT '{}'::jsonb",
    "ALTER TABLE mon.scan ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ",
    "ALTER TABLE mon.scan ADD COLUMN IF NOT EXISTS collector_id TEXT",
    # at most one scan is running or paused: the database enforces it, so two launches at once cannot both succeed
    "CREATE UNIQUE INDEX IF NOT EXISTS scan_one_active ON mon.scan ((TRUE)) WHERE state IN ('running','paused')",
    """CREATE TABLE IF NOT EXISTS mon.scan_result (
          scan_id BIGINT NOT NULL REFERENCES mon.scan (scan_id), addr INET NOT NULL,
          state TEXT NOT NULL CHECK (state IN ('responded','no_response','excluded','error','seen','not_seen')), rtt_ms REAL, detail TEXT,
          seen_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (scan_id, addr))""",
    "ALTER TABLE mon.scan_result ADD COLUMN IF NOT EXISTS hostname TEXT",
    "ALTER TABLE mon.scan_result ADD COLUMN IF NOT EXISTS hostname_source TEXT",
    "ALTER TABLE mon.scan_result ADD COLUMN IF NOT EXISTS mac TEXT",
    "ALTER TABLE mon.scan_result ADD COLUMN IF NOT EXISTS mac_source TEXT",
    "ALTER TABLE mon.scan_result ADD COLUMN IF NOT EXISTS probes JSONB",
    # one row per port asked, per address, per scan: an observation, kept as it was seen
    """CREATE TABLE IF NOT EXISTS mon.scan_port (
          scan_id BIGINT NOT NULL REFERENCES mon.scan (scan_id), addr INET NOT NULL, proto TEXT NOT NULL DEFAULT 'tcp' CHECK (proto IN ('tcp')),
          port INTEGER NOT NULL CHECK (port BETWEEN 1 AND 65535), state TEXT NOT NULL CHECK (state IN ('open','closed','filtered','unknown')), rtt_ms REAL,
          seen_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (scan_id, addr, proto, port))""",
]

LABEL = {"responded": "Responded", "no_response": "No response (not proof the address is unused)", "excluded": "Excluded", "error": "Error", "seen": "Seen in an address table",
         "not_seen": "Not seen in any address table"}
# what the screen and the exports call each address, worked out from the stored observation (see status())
STATUS = {"reachable": "Reachable", "unreachable": "Unreachable", "seen": "Seen in an address table", "no_response": "No response", "unknown": "Unknown / not checked",
          "excluded": "Excluded", "not_seen": "Not seen"}
DEVICE = ("reachable", "unreachable", "seen")        # what counts as a device row; the rest is summarised


NEVER = ("0.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16", "224.0.0.0/4", "240.0.0.0/4")      # this-network, loopback, link-local, multicast, reserved


def _net(cidr, what="Range"):
    try:
        n = ipaddress.ip_network(str(cidr or "").strip(), strict=True)
    except ValueError:
        _bad(f"{what} must be an IPv4 range written like 10.205.64.0/24 (the network address, no host bits).")
    if n.version != 4:
        _bad(f"{what} must be IPv4.")
    # the is_* flags describe a single address; a SHORT prefix such as 0.0.0.0/8 only 'overlaps' the special blocks, so check that too
    if not n.is_private or any(n.overlaps(ipaddress.ip_network(b)) for b in NEVER) or n.is_loopback or n.is_link_local or n.is_multicast or n.is_reserved or n.is_unspecified:
        _bad(f"{what} must be a private network range. Public or third-party ranges are never scanned.")
    return n


def _hosts(n):
    return list(n.hosts()) if n.prefixlen < 31 else list(n)


def _too_big(n):
    if len(_hosts(n)) > MAX_HOSTS:
        _bad(f"A scan covers at most {MAX_HOSTS} addresses (a /22). Split the range.")


# ---------------------------------------------------------------- allowlist and exclusions (administrators)
def subnets(demo):
    return db.query("""SELECT subnet_id, cidr::text AS cidr, name, site_id, notes, scan_allowed, active_allowed, created_by, created_at
                       FROM mon.subnet WHERE is_demo = %s ORDER BY cidr""", [demo])


def exclusions():
    return db.query("SELECT exclusion_id, cidr::text AS cidr, reason, active, created_by, created_at FROM mon.scan_exclusion ORDER BY active DESC, cidr")


def add_subnet(b, by):
    n = _net(b.get("cidr"))
    _too_big(n)
    demo = mon.mode() == "demo"
    if demo and str(n) != DEMO_CIDR:
        _bad("In demo mode only the fictional demo network exists.")
    site = b.get("site_id")
    if site not in (None, "") and not db.one("SELECT 1 FROM mon.site WHERE site_id = %s AND is_demo = %s", [int(site), demo]):
        _bad("No such site.")
    try:
        with db.write() as con:
            row = _one(con, "INSERT INTO mon.subnet (cidr, name, site_id, notes, is_demo, created_by) VALUES (%s,%s,%s,%s,%s,%s) RETURNING subnet_id",
                       (str(n), _text(b, "name", 80, True), int(site) if site not in (None, "") else None, _text(b, "notes", 300), demo, by))
    except psycopg.errors.UniqueViolation:
        _bad("That range is already listed.", 409)
    return row["subnet_id"]


def _set_flag(subnet_id, column, allowed):
    with db.write() as con:
        s = _one(con, f"SELECT subnet_id, cidr::text AS cidr, {column} AS v FROM mon.subnet WHERE subnet_id = %s AND is_demo = %s FOR UPDATE", [int(subnet_id), mon.mode() == "demo"])
        if not s:
            _bad("No such range in this mode.", 404)
        con.execute(f"UPDATE mon.subnet SET {column} = %s WHERE subnet_id = %s", (bool(allowed), int(subnet_id)))
    return {"cidr": s["cidr"], "before": s["v"], "after": bool(allowed)}


def set_allowed(subnet_id, allowed, by):
    """Putting a range on the allowlist is the decision that makes scanning it possible. Taking it off stops any scan of it at its next address."""
    return _set_flag(subnet_id, "scan_allowed", allowed)


def set_active_allowed(subnet_id, allowed, by):
    """The second, separate decision: may the collector SEND probes into this range? Off by default; switching it off stops a running active scan."""
    return _set_flag(subnet_id, "active_allowed", allowed)


def add_exclusion(b, by):
    n = _net(b.get("cidr"), "Excluded range") if "/" in str(b.get("cidr") or "") else _net(f"{b.get('cidr')}/32", "Excluded address")
    with db.write() as con:
        row = _one(con, "INSERT INTO mon.scan_exclusion (cidr, reason, created_by) VALUES (%s,%s,%s) RETURNING exclusion_id", (str(n), _text(b, "reason", 200, True), by))
    return row["exclusion_id"]


def set_exclusion_active(exclusion_id, active, by):
    with db.write() as con:
        row = _one(con, "UPDATE mon.scan_exclusion SET active = %s WHERE exclusion_id = %s RETURNING cidr::text AS cidr", (bool(active), int(exclusion_id)))
    if not row:
        _bad("No such exclusion.", 404)
    return {"cidr": row["cidr"], "active": bool(active)}


def _excluded_nets(con=None):
    rows = (con.cursor(row_factory=dict_row).execute("SELECT cidr::text AS cidr FROM mon.scan_exclusion WHERE active").fetchall() if con is not None
            else db.query("SELECT cidr::text AS cidr FROM mon.scan_exclusion WHERE active"))
    return [ipaddress.ip_network(r["cidr"]) for r in rows]


# ---------------------------------------------------------------- dry-run and launch
def plan(b, demo=None):
    """Everything a launch would do, worked out and CHECKED, with nothing touched. Raises when the launch would not be allowed."""
    demo = (mon.mode() == "demo") if demo is None else demo
    method = str(b.get("method") or "evidence")
    if method not in METHODS:
        _bad("Choose evidence or active.")
    try:
        rate = DEFAULT_RATE if b.get("rate_pps") in (None, "") else int(b["rate_pps"])       # 0 is a bad value, not "use the default"
    except (TypeError, ValueError):
        _bad("Rate must be a whole number of addresses per second.")
    if not MIN_RATE <= rate <= MAX_RATE:
        _bad(f"Rate must be between {MIN_RATE} and {MAX_RATE} addresses per second.")
    sub = db.one("SELECT subnet_id, cidr::text AS cidr, name, scan_allowed, active_allowed FROM mon.subnet WHERE subnet_id = %s AND is_demo = %s", [int(b.get("subnet_id") or 0), demo])
    if not sub:
        _bad("Choose one of the listed ranges.", 404)
    if not sub["scan_allowed"]:
        _bad("This range is not on the scan allowlist. An administrator must allow it first.", 403)
    if method == "active" and not demo and not sub["active_allowed"]:
        _bad("Active probes are not allowed for this range. An administrator must allow active probes for it first (a separate decision from the allowlist).", 403)
    allowed = ipaddress.ip_network(sub["cidr"])
    n = _net(b.get("cidr") or sub["cidr"])
    if not n.subnet_of(allowed):
        _bad("The range to scan must lie inside the allowed range.", 403)
    _too_big(n)
    options = {}
    if method == "active":
        try:
            options = ns.clean_options(b)
        except ValueError as e:
            _bad(str(e))
    ex = _excluded_nets()
    addrs = _hosts(n)
    skipped = [a for a in addrs if any(a in e for e in ex)]
    probe = len(addrs) - len(skipped)
    seconds = 0 if method == "evidence" else -(-probe // rate)
    # worst case: every host silent, so every chunk waits for the ICMP retries and one TCP timeout
    worst = 0 if method == "evidence" else -(-probe // min(ns.HOST_WORKERS, rate)) * int((ns.ICMP_TIMEOUT_S * ns.ICMP_TRIES if options.get("icmp") else 0) + (ns.TCP_TIMEOUT_S if options.get("tcp_ports") else 0) + 1)
    large = method == "active" and (probe > LARGE or len(options.get("tcp_ports", [])) > len(ns.PRESETS["common"]))
    return {"subnet_id": sub["subnet_id"], "range_name": sub["name"], "cidr": str(n), "method": method, "rate_pps": rate, "addresses": len(addrs), "excluded": len(skipped), "to_check": probe,
            "estimated_seconds": seconds, "worst_case_seconds": max(seconds, worst), "sends_traffic": method == "active", "demo": demo, "options": options,
            "ports": [{"port": p, "service": ns.service(p)} for p in options.get("tcp_ports", [])], "needs_confirmation": large,
            "note": ("Reads address tables other devices already reported. Sends nothing." if method == "evidence"
                     else ("Simulated demo network: nothing real is sent." if demo else
                           "Sends, per address: " + ", ".join(filter(None, ["an ICMP echo (2 tries)" if options.get("icmp") else "", f"a TCP connect to {len(options['tcp_ports'])} port(s), closed at once" if options.get("tcp_ports") else "",
                                                                          "a reverse-DNS lookup if it answers" if options.get("dns") else ""])) + ". No UDP, no logins, no payload."))}


def launch(b, by):
    p = plan(b)
    if p["needs_confirmation"] and b.get("confirmed") not in (True, "true", "1", 1):
        _bad(f"This scan checks {p['to_check']} addresses / {len(p['ports'])} ports. Confirm the larger scope to start it.", 409)
    try:
        with db.write() as con:
            row = _one(con, """INSERT INTO mon.scan (subnet_id, cidr, method, state, rate_pps, total, is_demo, requested_by, options) VALUES (%s,%s,%s,'running',%s,%s,%s,%s,%s) RETURNING scan_id""",
                       (p["subnet_id"], p["cidr"], p["method"], p["rate_pps"], p["addresses"], p["demo"], by, Jsonb(p["options"])))
    except psycopg.errors.UniqueViolation:
        _bad("Another scan is still running or paused. Finish or cancel it first.", 409)
    return row["scan_id"], p


def control(scan_id, action, by):
    new = {"pause": "paused", "resume": "running", "cancel": "cancelled"}.get(action)
    if not new:
        _bad("Unknown action.")
    frm = {"pause": ("running",), "resume": ("paused",), "cancel": ("running", "paused")}[action]
    with db.write() as con:
        row = _one(con, "UPDATE mon.scan SET state = %s, finished_at = CASE WHEN %s = 'cancelled' THEN now() ELSE finished_at END WHERE scan_id = %s AND state = ANY(%s) AND is_demo = %s RETURNING scan_id",
                   (new, new, int(scan_id), list(frm), mon.mode() == "demo"))
    if not row:
        _bad(f"That scan cannot be {new if action != 'cancel' else 'cancelled'} now.", 409)
    return {"scan_id": int(scan_id), "state": new}


# ---------------------------------------------------------------- the worker (runs in the collector)
SimProbe = ns.SimProbe


class RealProbe(ns.RealProbe):
    pass


def _finish(con, scan_id, state, note=None):
    con.execute("UPDATE mon.scan SET state = %s, note = %s, finished_at = now() WHERE scan_id = %s AND state IN ('running','paused')", (state, note, scan_id))


def _as_dict(r):
    """A probe may answer the old way, (state, rtt): turn it into the full observation."""
    if isinstance(r, dict):
        return r
    state, rtt = r
    return {"status": "reachable" if state == "responded" else ("no_response" if state == "no_response" else "unknown"), "rtt_ms": rtt, "ports": [], "icmp": None,
            "hostname": None, "hostname_source": None, "mac": None, "mac_source": None}


DB_STATE = {"reachable": "responded", "no_response": "no_response", "unknown": "error"}


def _store(con, sid, a, obs):
    probes = {k: obs.get(k) for k in ("icmp", "at") if obs.get(k) is not None}
    if obs.get("ports"):
        probes["ports"] = obs["ports"]
    con.execute("""INSERT INTO mon.scan_result (scan_id, addr, state, rtt_ms, detail, hostname, hostname_source, mac, mac_source, probes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT DO NOTHING""",
                (sid, str(a), DB_STATE[obs["status"]], obs.get("rtt_ms"), obs.get("detail"), obs.get("hostname"), obs.get("hostname_source"), obs.get("mac"), obs.get("mac_source"),
                 Jsonb(probes) if probes else None))
    for p in obs.get("ports") or []:
        con.execute("INSERT INTO mon.scan_port (scan_id, addr, proto, port, state, rtt_ms) VALUES (%s,%s,'tcp',%s,%s,%s) ON CONFLICT DO NOTHING", (sid, str(a), p["port"], p["state"], p.get("rtt_ms")))


def work(con, probe=None, sleep=time.sleep, max_addresses=BATCH, budget_s=CYCLE_BUDGET_S, clock=time.monotonic, collector=None):
    """Advance the running scan by up to `max_addresses` (and at most `budget_s` seconds). Returns how many addresses were handled.
    Safe to call every cycle; does nothing when no scan is running."""
    cur = con.cursor(row_factory=dict_row)
    s = cur.execute("SELECT scan_id, subnet_id, cidr::text AS cidr, method, rate_pps, is_demo, options, started_at FROM mon.scan WHERE state = 'running' ORDER BY scan_id LIMIT 1").fetchone()
    if not s:
        return 0
    sid = s["scan_id"]
    sub = cur.execute("SELECT cidr::text AS cidr, scan_allowed, active_allowed FROM mon.subnet WHERE subnet_id = %s", [s["subnet_id"]]).fetchone()
    net = ipaddress.ip_network(s["cidr"])
    if not sub or not sub["scan_allowed"] or not net.subnet_of(ipaddress.ip_network(sub["cidr"])):     # the allowlist is checked again, here, every time
        _finish(con, sid, "failed", "The range is no longer on the scan allowlist.")
        return 0
    active = s["method"] == "active"
    if active and not s["is_demo"] and not sub["active_allowed"]:
        _finish(con, sid, "failed", "Active probes are not allowed for this range (an administrator has not allowed them, or switched them off). Nothing was sent.")
        return 0
    if s["started_at"] is None:
        con.execute("UPDATE mon.scan SET started_at = now(), collector_id = %s WHERE scan_id = %s", (collector, sid))
    done = {r["a"] for r in cur.execute("SELECT host(addr) AS a FROM mon.scan_result WHERE scan_id = %s", [sid]).fetchall()}
    todo = [a for a in _hosts(net) if str(a) not in done]
    ex = _excluded_nets(con)
    if active and probe is None:
        opts = s["options"] or ns.clean_options({})
        probe = SimProbe(opts) if s["is_demo"] else RealProbe(opts)
    handled, t0 = 0, clock()
    chunk = max(1, min(ns.HOST_WORKERS, s["rate_pps"], CHECK_EVERY)) if active else CHECK_EVERY
    batch = todo[:max_addresses]
    with ThreadPoolExecutor(max_workers=chunk if active else 1, thread_name_prefix="scan") as pool:
        for i in range(0, len(batch), chunk):
            if cur.execute("SELECT state FROM mon.scan WHERE scan_id = %s", [sid]).fetchone()["state"] != "running":
                return handled
            if handled and clock() - t0 >= budget_s:
                return handled                                                    # the rest waits for the next cycle
            part = batch[i:i + chunk]
            ex = _excluded_nets(con)                                              # re-checked just before these addresses are touched
            if active:
                started = clock()
                go = [a for a in part if not any(a in e for e in ex)]
                if hasattr(probe, "refresh_l2"):
                    probe.refresh_l2()

                def one(a):
                    try:
                        return _as_dict(probe.probe(a))
                    except Exception as e:  # noqa: BLE001 - one bad address never stops the scan
                        return {"status": "unknown", "detail": type(e).__name__}
                obs = dict(zip(map(str, go), pool.map(one, go)))
                for a in part:
                    if str(a) in obs:
                        _store(con, sid, a, obs[str(a)])
                    else:                                                         # excluded: never touched
                        con.execute("INSERT INTO mon.scan_result (scan_id, addr, state) VALUES (%s,%s,'excluded') ON CONFLICT DO NOTHING", (sid, str(a)))
                spent = clock() - started
                sleep(max(0.0, len(go) / s["rate_pps"] - spent))                  # never faster than the rate
            else:
                for a in part:
                    if any(a in e for e in ex):
                        state, mac, src = "excluded", None, None
                    else:
                        e = cur.execute("""SELECT e.detail->>'mac' AS mac, e.last_seen FROM mon.evidence e JOIN mon.asset x USING (asset_id)
                                           WHERE e.kind = 'arp' AND e.remote = %s AND x.is_demo = %s ORDER BY e.last_seen DESC LIMIT 1""", [str(a), s["is_demo"]]).fetchone()
                        state = "seen" if e else "not_seen"
                        mac, src = (e["mac"].upper() if e and e["mac"] else None), (f"ARP table reported by a monitored device, {e['last_seen']:%d-%m-%Y %H:%M}" if e and e["mac"] else None)
                    con.execute("INSERT INTO mon.scan_result (scan_id, addr, state, mac, mac_source) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", (sid, str(a), state, mac, src))
            handled += len(part)
    if len(todo) <= max_addresses and handled >= len(batch):
        _finish(con, sid, "done")
    return handled


# ---------------------------------------------------------------- reading results
def _freshness(s, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    end = s.get("finished_at") or s.get("created_at")
    return "stale" if end and (now - end).days >= STALE_DAYS else "current"


def scans(demo, limit=20):
    rows = db.query("""SELECT s.scan_id, s.cidr::text AS cidr, s.method, s.state, s.rate_pps, s.total, s.requested_by, s.note, s.created_at, s.started_at, s.finished_at,
                              s.collector_id, s.options, (SELECT COUNT(*) FROM mon.scan_result r WHERE r.scan_id = s.scan_id) AS done_count,
                              (SELECT COUNT(*) FROM mon.scan_result r WHERE r.scan_id = s.scan_id AND r.state IN ('responded','seen')) AS found
                       FROM mon.scan s WHERE s.is_demo = %s ORDER BY s.scan_id DESC LIMIT %s""", [demo, max(1, min(int(limit), 100))])
    for r in rows:
        r["partial"] = r["state"] in ("cancelled", "failed") and r["done_count"] > 0
        r["freshness"] = _freshness(r)
    return rows


def _scan(scan_id):
    demo = mon.mode() == "demo"
    s = db.one("""SELECT scan_id, subnet_id, cidr::text AS cidr, method, state, rate_pps, total, requested_by, note, created_at, started_at, finished_at, collector_id, options, is_demo
                  FROM mon.scan WHERE scan_id = %s AND is_demo = %s""", [int(scan_id), demo])
    if not s:
        _bad("No such scan in this mode.", 404)
    return s


def detail(scan_id):
    s = _scan(scan_id)
    demo = s["is_demo"]
    counts = {r["state"]: r["n"] for r in db.query("SELECT state, COUNT(*) n FROM mon.scan_result WHERE scan_id = %s GROUP BY state", [s["scan_id"]])}
    s["counts"] = counts
    s["done_count"] = sum(counts.values())
    s["partial"] = s["state"] in ("cancelled", "failed") and s["done_count"] > 0
    s["freshness"] = _freshness(s)
    end = s["finished_at"] or (dt.datetime.now(dt.timezone.utc) if s["state"] in ("running", "paused") else None)
    s["duration_s"] = int((end - s["started_at"]).total_seconds()) if s["started_at"] and end else None
    s["unmanaged"] = db.one("""SELECT COUNT(*) n FROM mon.scan_result r WHERE r.scan_id = %s AND r.state IN ('responded','seen')
                               AND NOT EXISTS (SELECT 1 FROM mon.asset a WHERE a.mgmt_addr = host(r.addr) AND a.is_demo = %s)""", [s["scan_id"], demo])["n"]
    prev = db.one("SELECT scan_id, created_at FROM mon.scan WHERE cidr = %s AND method = %s AND state = 'done' AND scan_id < %s AND is_demo = %s ORDER BY scan_id DESC LIMIT 1", [s["cidr"], s["method"], s["scan_id"], demo])
    live = ("responded", "seen")
    if prev:
        q = """SELECT host(a.addr) AS addr FROM mon.scan_result a WHERE a.scan_id = %s AND a.state = ANY(%s)
               AND NOT EXISTS (SELECT 1 FROM mon.scan_result b WHERE b.scan_id = %s AND b.addr = a.addr AND b.state = ANY(%s)) ORDER BY a.addr LIMIT 200"""
        s["compared_with"] = {"scan_id": prev["scan_id"], "when": prev["created_at"], "appeared": [r["addr"] for r in db.query(q, [s["scan_id"], list(live), prev["scan_id"], list(live)])],
                              "no_longer_answering": [r["addr"] for r in db.query(q, [prev["scan_id"], list(live), s["scan_id"], list(live)])]}
    s["labels"] = LABEL
    s["status_labels"] = STATUS
    s["ports"] = [{"port": p, "service": ns.service(p)} for p in (s["options"] or {}).get("tcp_ports", [])]
    s.pop("is_demo", None)
    return s


def status(row, scan_state):
    """The one place an observation becomes a status. 'Unreachable' needs a device we knew before AND a run that worked; a failed run proves nothing."""
    st = row["state"]
    if st == "responded":
        return "reachable"
    if st == "seen":
        return "seen"
    if st == "no_response":
        if scan_state == "failed":
            return "unknown"
        return "unreachable" if (row.get("earlier") or row.get("known_as") or row.get("register_key")) else "no_response"
    return {"error": "unknown", "excluded": "excluded", "not_seen": "not_seen"}.get(st, "unknown")


def _rows(s):
    demo = s["is_demo"] if "is_demo" in s else (mon.mode() == "demo")
    rows = db.query("""SELECT host(r.addr) AS addr, r.state, r.rtt_ms, r.detail, r.seen_at, r.hostname, r.hostname_source, r.mac, r.mac_source,
                              ka.hostname AS known_as, reg.asset_key AS register_key,
                              h.first_seen, h.last_seen, h.earlier,
                              (SELECT array_agg(p.port ORDER BY p.port) FROM mon.scan_port p WHERE p.scan_id = r.scan_id AND p.addr = r.addr AND p.state = 'open') AS open_ports,
                              ev.mac AS ev_mac, ev.last_seen AS ev_seen
                       FROM mon.scan_result r
                       LEFT JOIN LATERAL (SELECT hostname FROM mon.asset x WHERE x.mgmt_addr = host(r.addr) AND x.is_demo = %(demo)s LIMIT 1) ka ON TRUE
                       LEFT JOIN LATERAL (SELECT asset_key FROM asset a WHERE a.is_current = 1 AND a.ip_address = host(r.addr) AND NOT %(demo)s LIMIT 1) reg ON TRUE
                       LEFT JOIN LATERAL (SELECT min(o.seen_at) AS first_seen, max(o.seen_at) AS last_seen, bool_or(o.scan_id < r.scan_id) AS earlier
                                          FROM mon.scan_result o JOIN mon.scan s2 ON s2.scan_id = o.scan_id
                                          WHERE o.addr = r.addr AND o.state IN ('responded','seen') AND s2.is_demo = %(demo)s) h ON TRUE
                       LEFT JOIN LATERAL (SELECT e.detail->>'mac' AS mac, e.last_seen FROM mon.evidence e JOIN mon.asset x USING (asset_id)
                                          WHERE e.kind = 'arp' AND e.remote = host(r.addr) ORDER BY e.last_seen DESC LIMIT 1) ev ON TRUE
                       WHERE r.scan_id = %(sid)s ORDER BY r.addr""", {"demo": demo, "sid": s["scan_id"]})
    for r in rows:
        r["status"] = status(r, s["state"])
        if not r["mac"] and r["ev_mac"]:                                     # older evidence rows stored no MAC of their own
            r["mac"], r["mac_source"] = r["ev_mac"], f"ARP table reported by a monitored device, {r['ev_seen']:%d-%m-%Y %H:%M}"
        r["open_ports"] = r["open_ports"] or []
        r["vlan"], r["vlan_source"] = None, NO_SWITCH
        r["connection"], r["connection_source"] = "unknown", NO_SWITCH
        r.pop("ev_mac", None), r.pop("ev_seen", None)
    return rows


SORTS = {"addr": lambda r: ipaddress.ip_address(r["addr"]), "status": lambda r: (r["status"], ipaddress.ip_address(r["addr"])),
         "hostname": lambda r: ((r["hostname"] or r["known_as"] or "~").lower(), ipaddress.ip_address(r["addr"])),
         "last_seen": lambda r: (r["last_seen"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc)), "ports": lambda r: (-len(r["open_ports"]), ipaddress.ip_address(r["addr"]))}


def query(scan_id, state=None, unmanaged=False, limit=300, offset=0, statuses=None, q=None, within=None, port=None, sort="addr", desc=False, devices_only=False):
    """Filtered, sorted, paged rows of one scan, plus accurate counts. Every filter is checked here."""
    s = _scan(scan_id)
    if state and state not in LABEL:
        _bad("Unknown result state.")
    for st in statuses or []:
        if st not in STATUS:
            _bad("Unknown status.")
    if sort not in SORTS:
        _bad("Unknown sort.")
    net = None
    if within:
        try:
            net = ipaddress.ip_network(str(within).strip(), strict=False)
        except ValueError:
            _bad("Subnet filter must look like 10.205.64.0/26.")
    if port not in (None, ""):
        try:
            port = int(port)
        except ValueError:
            _bad("Port filter must be a number.")
    rows = _rows(s)
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    needle = (q or "").strip().lower()
    out = [r for r in rows
           if (not state or r["state"] == state)
           and (not unmanaged or (r["state"] in ("responded", "seen") and r["known_as"] is None))
           and (not statuses or r["status"] in statuses)
           and (not devices_only or r["status"] in DEVICE)
           and (net is None or ipaddress.ip_address(r["addr"]) in net)
           and (port in (None, "") or port in r["open_ports"])
           and (not needle or any(needle in str(r.get(k) or "").lower() for k in ("addr", "hostname", "mac", "known_as", "register_key")))]
    out.sort(key=SORTS[sort], reverse=bool(desc))
    lim, off = max(1, min(int(limit), 1100)), max(0, int(offset))
    return {"total": len(out), "counts": counts, "rows": out[off:off + lim]}


def results(scan_id, state=None, unmanaged=False, limit=300, offset=0):
    return query(scan_id, state, unmanaged, limit, offset)["rows"]


def device(scan_id, addr):
    """Everything known about one address: this scan's observation and probe evidence, earlier observations (kept apart, never merged),
    and POSSIBLE register matches with the evidence for each. Nothing here changes the register."""
    s = _scan(scan_id)
    try:
        a = ipaddress.ip_address(str(addr))
    except ValueError:
        _bad("Not an address.")
    row = next((r for r in _rows(s) if r["addr"] == str(a)), None)
    if not row:
        _bad("That address is not in this scan.", 404)
    obs = db.one("SELECT probes FROM mon.scan_result WHERE scan_id = %s AND addr = %s", [s["scan_id"], str(a)])
    row["probes"] = (obs or {}).get("probes")
    row["ports"] = [{**p, "service": ns.service(p["port"])} for p in db.query(
        "SELECT port, proto, state, rtt_ms, seen_at FROM mon.scan_port WHERE scan_id = %s AND addr = %s ORDER BY port", [s["scan_id"], str(a)])]
    row["history"] = db.query("""SELECT r.scan_id, s.method, s.state AS scan_state, s.created_at, r.state, r.hostname, r.mac, r.seen_at
                                 FROM mon.scan_result r JOIN mon.scan s USING (scan_id) WHERE r.addr = %s AND s.is_demo = %s AND r.scan_id <> %s
                                 ORDER BY r.scan_id DESC LIMIT 20""", [str(a), s["is_demo"], s["scan_id"]])
    matches = []
    if not s["is_demo"]:
        short = (row["hostname"] or "").split(".")[0].upper() or None
        for m in db.query("""SELECT asset_key, hostname, ip_address, asset_class, location_code FROM asset WHERE is_current = 1
                             AND (ip_address = %s OR (%s::text IS NOT NULL AND upper(hostname) = %s)) LIMIT 5""", [str(a), short, short]):
            why = (["IP address matches the register"] if m["ip_address"] == str(a) else []) + (["host name matches the register"] if short and (m["hostname"] or "").upper() == short else [])
            matches.append({"source": "ITAM register", **m, "evidence": why, "strength": "strong" if len(why) == 2 else "possible"})
    for m in db.query("SELECT asset_id, hostname, itam_asset_key FROM mon.asset WHERE mgmt_addr = %s AND is_demo = %s LIMIT 3", [str(a), s["is_demo"]]):
        matches.append({"source": "Monitoring inventory", "asset_key": m["itam_asset_key"], "hostname": m["hostname"], "evidence": ["management address matches"], "strength": "possible"})
    row["matches"] = matches
    row["scan"] = {"scan_id": s["scan_id"], "cidr": s["cidr"], "method": s["method"], "state": s["state"], "created_at": s["created_at"], "collector_id": s["collector_id"]}
    return row


# ---------------------------------------------------------------- export
FORMULA = ("=", "+", "-", "@", "\t", "\r")


def safe(v):
    """A cell a spreadsheet will never run: text that starts like a formula gets a leading apostrophe."""
    if isinstance(v, str) and v.startswith(FORMULA):
        return "'" + v
    return v


def _cell(v):
    if isinstance(v, dt.datetime):
        return v.astimezone().strftime("%d-%m-%Y %H:%M:%S")
    if isinstance(v, (list, tuple)):
        return ", ".join(map(str, v))
    return safe(v)


COLUMNS = [("addr", "IP address"), ("status_label", "Status"), ("hostname", "Host name"), ("hostname_source", "Host name source"), ("mac", "MAC address"), ("mac_source", "MAC source"),
           ("connection", "Connection"), ("vlan", "VLAN"), ("vlan_source", "VLAN / connection source"), ("open_ports", "Open TCP ports"), ("rtt_ms", "Round trip (ms)"),
           ("known_as", "Monitoring inventory name"), ("register_key", "Register asset (IP match)"), ("first_seen", "First seen"), ("last_seen", "Last seen"), ("seen_at", "Observed at")]


def export(scan_id, fmt, filters):
    """-> (bytes, mime, filename, meta). The same filters as the screen; metadata on top; nothing secret (no credentials exist in these tables)."""
    if fmt not in ("csv", "json", "xlsx"):
        _bad("Export as csv, json or xlsx.")
    d = detail(scan_id)
    res = query(scan_id, limit=1100, **filters)
    rows = res["rows"]
    for r in rows:
        r["status_label"] = STATUS[r["status"]]
        r["vlan"] = r["vlan"] or "Unknown"
    meta = [("Scan", f"#{d['scan_id']}"), ("Range", d["cidr"]), ("Method", "Active probe" if d["method"] == "active" else "Evidence (nothing sent)"), ("State", d["state"] + (" (partial)" if d["partial"] else "")),
            ("Requested by", d["requested_by"]), ("Created", d["created_at"]), ("Started", d["started_at"]), ("Finished", d["finished_at"]), ("Collector", d["collector_id"] or "-"),
            ("Probes", ", ".join(k for k in ("icmp", "dns", "arp") if (d["options"] or {}).get(k)) or "-"), ("TCP ports", ", ".join(str(p["port"]) for p in d["ports"]) or "-"),
            ("Rows exported", len(rows)), ("Filters", json.dumps({k: v for k, v in filters.items() if v not in (None, "", [], False)}) or "none"),
            ("Note", "Statuses: Unreachable = known before and silent now on a working run; No response is not proof an address is unused; VLAN and connection are unknown without a switch integration.")]
    name = f"network_scan_{d['scan_id']}"
    if fmt == "json":
        body = {"scan": {k: _cell(v) if isinstance(v, dt.datetime) else v for k, v in d.items() if k not in ("labels", "status_labels", "compared_with")},
                "filters": filters, "rows": [{k: (_cell(r.get(k)) if isinstance(r.get(k), dt.datetime) else r.get(k)) for k, _ in COLUMNS} for r in rows]}
        return json.dumps(body, indent=1, default=str).encode("utf-8"), "application/json", name + ".json", meta
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\r\n")
        for k, v in meta:
            w.writerow([safe(k), _cell(v)])
        w.writerow([])
        w.writerow([label for _, label in COLUMNS])
        for r in rows:
            w.writerow([_cell(r.get(k)) for k, _ in COLUMNS])
        return ("﻿" + buf.getvalue()).encode("utf-8"), "text/csv; charset=utf-8", name + ".csv", meta
    from . import export as ex
    table = {"title": "Devices", "columns": COLUMNS, "rows": [{k: _cell(r.get(k)) for k, _ in COLUMNS} for r in rows]}
    return ex.xlsx_bytes([table], f"Network scan #{d['scan_id']}", [(k, _cell(v)) for k, v in meta], f"Range {d['cidr']}"), ex.MIME["xlsx"], name + ".xlsx", meta


def seed_demo(con):
    """The fictional demo network: allowed, so the scanner can be tried safely. Never touches live rows."""
    con.execute("INSERT INTO mon.subnet (cidr, name, notes, scan_allowed, is_demo, created_by) VALUES (%s,%s,%s,TRUE,TRUE,'demo') ON CONFLICT DO NOTHING", (DEMO_CIDR, "DEMO network", "Fictional - demo mode only"))
