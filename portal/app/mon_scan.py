"""Monitoring subnet scanner (dev stage). SAFE BY CONSTRUCTION, enforced here on the server (the screen is only a convenience):
  - only subnets an administrator has put on the ALLOWLIST can be scanned, only private IPv4 ranges can ever be added, at most MAX_HOSTS addresses per scan;
  - exclusions are subtracted at launch AND re-checked just before each address is touched;
  - a dry-run says exactly what would happen and touches nothing; one scan at a time; a rate limit; pause / resume / cancel; resumable (progress = stored results);
  - "evidence" scans read address tables other devices already reported (ARP/MAC) and send NOTHING; "active" scans would probe, but the real probe is not
    implemented yet, so only simulated (demo) subnets can be probed;
  - 'no response' is never called 'down': an address may simply not answer ICMP.
Nothing is deleted: exclusions are switched off, not removed."""
import ipaddress
import time

import psycopg.errors
from psycopg.rows import dict_row

from . import auth, db, mon
from .mon_inventory import _bad, _one, _text

MAX_HOSTS = 1022            # a /22
MIN_RATE, MAX_RATE, DEFAULT_RATE = 1, 50, 10
METHODS = ("evidence", "active")
BATCH = 500                 # addresses handled per collector cycle at most
CHECK_EVERY = 10            # re-read pause/cancel every this many addresses
DEMO_CIDR = "192.0.2.0/24"  # documentation range (RFC 5737): the demo network

DDL = [
    """CREATE TABLE IF NOT EXISTS mon.subnet (
          subnet_id BIGSERIAL PRIMARY KEY, cidr CIDR NOT NULL, name TEXT NOT NULL, site_id BIGINT REFERENCES mon.site (site_id), notes TEXT,
          scan_allowed BOOLEAN NOT NULL DEFAULT FALSE, is_demo BOOLEAN NOT NULL DEFAULT FALSE, created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
          UNIQUE (cidr, is_demo))""",
    """CREATE TABLE IF NOT EXISTS mon.scan_exclusion (
          exclusion_id BIGSERIAL PRIMARY KEY, cidr CIDR NOT NULL, reason TEXT NOT NULL, active BOOLEAN NOT NULL DEFAULT TRUE, created_by TEXT NOT NULL,
          created_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    """CREATE TABLE IF NOT EXISTS mon.scan (
          scan_id BIGSERIAL PRIMARY KEY, subnet_id BIGINT NOT NULL REFERENCES mon.subnet (subnet_id), cidr CIDR NOT NULL,
          method TEXT NOT NULL CHECK (method IN ('evidence','active')), state TEXT NOT NULL CHECK (state IN ('running','paused','cancelled','done','failed')),
          rate_pps INTEGER NOT NULL CHECK (rate_pps BETWEEN 1 AND 50), total INTEGER NOT NULL, is_demo BOOLEAN NOT NULL DEFAULT FALSE, requested_by TEXT NOT NULL,
          note TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), finished_at TIMESTAMPTZ)""",
    # at most one scan is running or paused: the database enforces it, so two launches at once cannot both succeed
    "CREATE UNIQUE INDEX IF NOT EXISTS scan_one_active ON mon.scan ((TRUE)) WHERE state IN ('running','paused')",
    """CREATE TABLE IF NOT EXISTS mon.scan_result (
          scan_id BIGINT NOT NULL REFERENCES mon.scan (scan_id), addr INET NOT NULL,
          state TEXT NOT NULL CHECK (state IN ('responded','no_response','excluded','error','seen','not_seen')), rtt_ms REAL, detail TEXT,
          seen_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (scan_id, addr))""",
]

LABEL = {"responded": "Responded", "no_response": "No response (not proof the address is unused)", "excluded": "Excluded", "error": "Error", "seen": "Seen in an address table",
         "not_seen": "Not seen in any address table"}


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
    return db.query("SELECT subnet_id, cidr::text AS cidr, name, site_id, notes, scan_allowed, created_by, created_at FROM mon.subnet WHERE is_demo = %s ORDER BY cidr", [demo])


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


def set_allowed(subnet_id, allowed, by):
    """Putting a range on the allowlist is the one decision that makes scanning it possible. Taking it off stops any scan of it at its next address."""
    with db.write() as con:
        s = _one(con, "SELECT subnet_id, cidr::text AS cidr, scan_allowed FROM mon.subnet WHERE subnet_id = %s AND is_demo = %s FOR UPDATE", [int(subnet_id), mon.mode() == "demo"])
        if not s:
            _bad("No such range in this mode.", 404)
        con.execute("UPDATE mon.subnet SET scan_allowed = %s WHERE subnet_id = %s", (bool(allowed), int(subnet_id)))
    return {"cidr": s["cidr"], "before": s["scan_allowed"], "after": bool(allowed)}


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
    sub = db.one("SELECT subnet_id, cidr::text AS cidr, scan_allowed FROM mon.subnet WHERE subnet_id = %s AND is_demo = %s", [int(b.get("subnet_id") or 0), demo])
    if not sub:
        _bad("Choose one of the listed ranges.", 404)
    if not sub["scan_allowed"]:
        _bad("This range is not on the scan allowlist. An administrator must allow it first.", 403)
    allowed = ipaddress.ip_network(sub["cidr"])
    n = _net(b.get("cidr") or sub["cidr"])
    if not n.subnet_of(allowed):
        _bad("The range to scan must lie inside the allowed range.", 403)
    _too_big(n)
    ex = _excluded_nets()
    addrs = _hosts(n)
    skipped = [a for a in addrs if any(a in e for e in ex)]
    probe = len(addrs) - len(skipped)
    seconds = 0 if method == "evidence" else -(-probe // rate)
    return {"subnet_id": sub["subnet_id"], "cidr": str(n), "method": method, "rate_pps": rate, "addresses": len(addrs), "excluded": len(skipped), "to_check": probe,
            "estimated_seconds": seconds, "sends_traffic": method == "active", "demo": demo,
            "note": ("Reads address tables other devices already reported. Sends nothing." if method == "evidence"
                     else "Would send one probe per address at the rate shown. " + ("Simulated: nothing real is sent." if demo else "The real probe is not implemented yet, so this scan will stop with an explanation."))}


def launch(b, by):
    p = plan(b)
    try:
        with db.write() as con:
            row = _one(con, """INSERT INTO mon.scan (subnet_id, cidr, method, state, rate_pps, total, is_demo, requested_by) VALUES (%s,%s,%s,'running',%s,%s,%s,%s) RETURNING scan_id""",
                       (p["subnet_id"], p["cidr"], p["method"], p["rate_pps"], p["addresses"], p["demo"], by))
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
class SimProbe:
    """The demo network. Deterministic, obviously fictional: the demo hosts answer, one known host does not (to show 'no response'), one unknown device does."""
    simulated = True
    ANSWER = {"192.0.2.2": 1.2, "192.0.2.11": 0.8, "192.0.2.12": 0.9, "192.0.2.21": 1.1, "192.0.2.50": 2.5}

    def probe(self, addr):
        a = str(addr)
        return ("responded", self.ANSWER[a]) if a in self.ANSWER else ("no_response", None)


class RealProbe:
    simulated = False

    def probe(self, addr):
        raise NotImplementedError("Active probing is not implemented yet. It must first be validated on a real network, one range at a time, with your authorisation.")


def _finish(con, scan_id, state, note=None):
    con.execute("UPDATE mon.scan SET state = %s, note = %s, finished_at = now() WHERE scan_id = %s AND state IN ('running','paused')", (state, note, scan_id))


def work(con, probe=None, sleep=time.sleep, max_addresses=BATCH):
    """Advance the running scan by up to `max_addresses`. Returns how many addresses were handled. Safe to call every cycle; does nothing when no scan is running."""
    cur = con.cursor(row_factory=dict_row)
    s = cur.execute("SELECT scan_id, subnet_id, cidr::text AS cidr, method, rate_pps, is_demo FROM mon.scan WHERE state = 'running' ORDER BY scan_id LIMIT 1").fetchone()
    if not s:
        return 0
    sid = s["scan_id"]
    sub = cur.execute("SELECT cidr::text AS cidr, scan_allowed FROM mon.subnet WHERE subnet_id = %s", [s["subnet_id"]]).fetchone()
    net = ipaddress.ip_network(s["cidr"])
    if not sub or not sub["scan_allowed"] or not net.subnet_of(ipaddress.ip_network(sub["cidr"])):     # the allowlist is checked again, here, every time
        _finish(con, sid, "failed", "The range is no longer on the scan allowlist.")
        return 0
    done = {r["a"] for r in cur.execute("SELECT host(addr) AS a FROM mon.scan_result WHERE scan_id = %s", [sid]).fetchall()}
    todo = [a for a in _hosts(net) if str(a) not in done]
    ex = _excluded_nets(con)
    active = s["method"] == "active"
    if active and probe is None:
        probe = SimProbe() if s["is_demo"] else RealProbe()
    handled = 0
    for a in todo[:max_addresses]:
        if handled % CHECK_EVERY == 0 and cur.execute("SELECT state FROM mon.scan WHERE scan_id = %s", [sid]).fetchone()["state"] != "running":
            return handled
        if any(a in e for e in ex):
            state, rtt, why = "excluded", None, None
        elif active:
            try:
                state, rtt = probe.probe(a)
                why = None
            except NotImplementedError as e:
                _finish(con, sid, "failed", str(e))
                return handled
            except Exception as e:  # noqa: BLE001 - one bad address never stops the scan
                state, rtt, why = "error", None, type(e).__name__
            sleep(1.0 / s["rate_pps"])
        else:
            seen = cur.execute("SELECT 1 FROM mon.evidence e JOIN mon.asset x USING (asset_id) WHERE e.kind = 'arp' AND e.remote = %s AND x.is_demo = %s LIMIT 1", [str(a), s["is_demo"]]).fetchone()
            state, rtt, why = ("seen" if seen else "not_seen"), None, None
        con.execute("INSERT INTO mon.scan_result (scan_id, addr, state, rtt_ms, detail) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", (sid, str(a), state, rtt, why))
        handled += 1
    if len(todo) <= max_addresses:
        _finish(con, sid, "done")
    return handled


# ---------------------------------------------------------------- reading results
def scans(demo, limit=20):
    return db.query("""SELECT s.scan_id, s.cidr::text AS cidr, s.method, s.state, s.rate_pps, s.total, s.requested_by, s.note, s.created_at, s.finished_at,
                              (SELECT COUNT(*) FROM mon.scan_result r WHERE r.scan_id = s.scan_id) AS done_count
                       FROM mon.scan s WHERE s.is_demo = %s ORDER BY s.scan_id DESC LIMIT %s""", [demo, max(1, min(int(limit), 100))])


def detail(scan_id):
    demo = mon.mode() == "demo"
    s = db.one("SELECT scan_id, subnet_id, cidr::text AS cidr, method, state, rate_pps, total, requested_by, note, created_at, finished_at FROM mon.scan WHERE scan_id = %s AND is_demo = %s", [int(scan_id), demo])
    if not s:
        _bad("No such scan in this mode.", 404)
    counts = {r["state"]: r["n"] for r in db.query("SELECT state, COUNT(*) n FROM mon.scan_result WHERE scan_id = %s GROUP BY state", [s["scan_id"]])}
    s["counts"] = counts
    s["done_count"] = sum(counts.values())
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
    return s


def results(scan_id, state=None, unmanaged=False, limit=300, offset=0):
    demo = mon.mode() == "demo"
    if not db.one("SELECT 1 FROM mon.scan WHERE scan_id = %s AND is_demo = %s", [int(scan_id), demo]):
        _bad("No such scan in this mode.", 404)
    if state and state not in LABEL:
        _bad("Unknown result state.")
    rows = db.query("""SELECT host(r.addr) AS addr, r.state, r.rtt_ms, r.detail, r.seen_at, a.hostname,
                              (SELECT e.detail->>'mac' FROM mon.evidence e WHERE e.kind = 'arp' AND e.remote = host(r.addr) ORDER BY e.last_seen DESC LIMIT 1) AS mac
                       FROM mon.scan_result r LEFT JOIN LATERAL (SELECT hostname FROM mon.asset x WHERE x.mgmt_addr = host(r.addr) AND x.is_demo = %s LIMIT 1) a ON TRUE
                       WHERE r.scan_id = %s AND (%s::text IS NULL OR r.state = %s) AND (NOT %s OR (r.state IN ('responded','seen') AND a.hostname IS NULL))
                       ORDER BY r.addr LIMIT %s OFFSET %s""", [demo, int(scan_id), state, state, bool(unmanaged), max(1, min(int(limit), 1100)), max(0, int(offset))])
    return rows


def seed_demo(con):
    """The fictional demo network: allowed, so the scanner can be tried safely. Never touches live rows."""
    con.execute("INSERT INTO mon.subnet (cidr, name, notes, scan_allowed, is_demo, created_by) VALUES (%s,%s,%s,TRUE,TRUE,'demo') ON CONFLICT DO NOTHING", (DEMO_CIDR, "DEMO network", "Fictional - demo mode only"))

