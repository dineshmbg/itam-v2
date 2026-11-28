"""Monitoring inventory: add and edit REAL assets, the monitoring target for each, credential NAMES, and the SNMP safeguard confirmations.
Nothing here contacts a device. A target is created switched OFF; switching it on is a separate, audited step that the database itself also guards.
A credential is only ever a name (the secret lives in a Podman secret on the collector, never here). Nothing is deleted: an asset is retired, a target is switched off."""
import ipaddress
import json
import re

import psycopg.errors
from psycopg.rows import dict_row

from . import auth, db, mon, mon_reach
from .mon import ADAPTER_NAMES, ASSET_TYPES, SNMP_SAFEGUARDS

HOST_RE = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9_.-]{0,61}[A-Za-z0-9])?$")
KIND_FOR = {"snmp": "SNMP_V2C_COMMUNITY", "windows": "WINRM_ACCOUNT", "hyperv": "WINRM_ACCOUNT", "icmp_tcp": None}     # None: needs no credential
TYPES_FOR = {"snmp": {"NETWORK_DEVICE"}, "windows": {"PHYSICAL_SERVER", "VIRTUAL_MACHINE", "HYPERVISOR"}, "hyperv": {"HYPERVISOR"}, "icmp_tcp": set(ASSET_TYPES)}
LIFECYCLES = ("ACTIVE", "RETIRED")
MIN_INTERVAL = 30


def _one(con, sql, params):
    """One row as a dict whatever row factory the connection has (the tests share one plain connection)."""
    return con.cursor(row_factory=dict_row).execute(sql, params).fetchone()


def _bad(msg, status=400):
    raise auth.AuthError(msg, status)


def _text(b, key, limit, required=False):
    v = str(b.get(key) or "").strip()
    if required and not v:
        _bad(f"{key.replace('_', ' ').capitalize()} is required.")
    if len(v) > limit:
        _bad(f"{key.replace('_', ' ').capitalize()} is longer than {limit} characters.")
    return v or None


def _addr(v):
    if not v:
        return None
    try:
        return str(ipaddress.ip_address(v))
    except ValueError:
        if HOST_RE.match(v):
            return v
    _bad("Management address must be an IP address or a host name.")


def sites():
    return db.query("SELECT site_id, name, notes, location_code FROM mon.site WHERE NOT is_demo ORDER BY name")


def add_site(b, by):
    name = _text(b, "name", 80, True)
    try:
        with db.write() as con:
            row = _one(con, "INSERT INTO mon.site (name, notes) VALUES (%s,%s) RETURNING site_id", (name, _text(b, "notes", 300)))
    except psycopg.errors.UniqueViolation:
        _bad("A site with that name already exists.", 409)
    return row["site_id"]


def credentials():
    return db.query("SELECT ref_name, kind, description, created_by, created_at FROM mon.credential_ref ORDER BY ref_name")


def add_credential(b, by):
    name, kind = str(b.get("ref_name") or "").strip(), str(b.get("kind") or "")
    if not re.match(r"^[a-z0-9][a-z0-9_.-]{2,63}$", name):
        _bad("Use 3-64 lower-case letters, digits, dot, dash or underscore. This is a NAME, never the secret itself.")
    if kind not in KIND_FOR.values():
        _bad("Choose SNMP community or Windows remote-management account.")
    try:
        with db.write() as con:
            con.execute("INSERT INTO mon.credential_ref (ref_name, kind, description, created_by) VALUES (%s,%s,%s,%s)", (name, kind, _text(b, "description", 200), by))
    except psycopg.errors.UniqueViolation:
        _bad("That credential name already exists.", 409)
    return name


def inventory():
    """Live (non-demo) assets with their targets, for the inventory screen."""
    assets = db.query("SELECT asset_id, hostname, asset_type, site_id, mgmt_addr, vendor, model, os_name, lifecycle, origin, itam_asset_key FROM mon.asset WHERE NOT is_demo ORDER BY hostname LIMIT 1000")
    targets = db.query("""SELECT t.target_id, t.asset_id, t.adapter, t.interval_s, t.enabled, t.credential_ref, t.safeguards, t.options, t.notes, t.last_poll_at, t.last_ok_at, t.last_error
                          FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE NOT a.is_demo ORDER BY t.target_id""")
    by = {}
    for t in targets:
        by.setdefault(t["asset_id"], []).append(t)
    keys = [a["itam_asset_key"] for a in assets if a["itam_asset_key"]]
    cls = {r["asset_key"]: r["asset_class"] for r in db.query("SELECT asset_key, asset_class FROM asset WHERE is_current = 1 AND asset_key = ANY(%s)", [keys])} if keys else {}
    for a in assets:
        a["targets"] = by.get(a["asset_id"], [])
        a["register"] = register_state(a) if a["itam_asset_key"] else None      # ponytail: 1-3 queries per linked asset; batch it if the list grows past a few hundred
        a["kind"] = cls.get(a["itam_asset_key"]) or ("SERVER" if a["asset_type"] in TYPES_FOR["windows"] else "NETWORK" if a["asset_type"] == "NETWORK_DEVICE" else "OTHER")
    return {"assets": assets, "sites": sites(), "locations": locations(), "credentials": credentials(), "asset_types": list(ASSET_TYPES), "adapters": {k: {"kinds": KIND_FOR.get(k), "types": sorted(TYPES_FOR.get(k, ()))} for k in ("windows", "hyperv", "snmp", "icmp_tcp")},
            "safeguards": list(SNMP_SAFEGUARDS), "min_interval": MIN_INTERVAL}


def _fields(b):
    atype = str(b.get("asset_type") or "")
    if atype not in ASSET_TYPES:
        _bad("Choose what kind of asset this is.")
    site = b.get("site_id")
    if site not in (None, "") and not db.one("SELECT 1 FROM mon.site WHERE site_id = %s AND NOT is_demo", [int(site)]):
        _bad("No such site.")
    return {"hostname": _text(b, "hostname", 63, True), "asset_type": atype, "site_id": int(site) if site not in (None, "") else None, "mgmt_addr": _addr(_text(b, "mgmt_addr", 255)),
            "vendor": _text(b, "vendor", 80), "model": _text(b, "model", 80), "os_name": _text(b, "os_name", 80)}


def add_asset(b, by):
    f = _fields(b)
    if not HOST_RE.match(f["hostname"]):
        _bad("Host name may use letters, digits, dot, dash and underscore only.")
    try:
        with db.write() as con:
            row = _one(con, """INSERT INTO mon.asset (hostname, asset_type, site_id, mgmt_addr, vendor, model, os_name, origin, is_demo)
                                 VALUES (%(hostname)s,%(asset_type)s,%(site_id)s,%(mgmt_addr)s,%(vendor)s,%(model)s,%(os_name)s,'MANUAL',FALSE) RETURNING asset_id""", f)
    except psycopg.errors.UniqueViolation:
        _bad("An asset with that host name already exists.", 409)
    return row["asset_id"]


def update_asset(asset_id, b, by):
    f = _fields(b)
    if not HOST_RE.match(f["hostname"]):
        _bad("Host name may use letters, digits, dot, dash and underscore only.")
    life = str(b.get("lifecycle") or "ACTIVE")
    if life not in LIFECYCLES:
        _bad("Lifecycle must be ACTIVE or RETIRED.")
    try:
        with db.write() as con:
            old = _one(con, "SELECT * FROM mon.asset WHERE asset_id = %s AND NOT is_demo FOR UPDATE", [int(asset_id)])
            if not old:
                _bad("No such asset.", 404)
            con.execute("""UPDATE mon.asset SET hostname=%(hostname)s, asset_type=%(asset_type)s, site_id=%(site_id)s, mgmt_addr=%(mgmt_addr)s, vendor=%(vendor)s, model=%(model)s,
                           os_name=%(os_name)s, lifecycle=%(lifecycle)s WHERE asset_id=%(id)s""", {**f, "lifecycle": life, "id": int(asset_id)})
            if life == "RETIRED":            # a retired asset is never polled; nothing is deleted
                con.execute("UPDATE mon.target SET enabled = FALSE WHERE asset_id = %s", [int(asset_id)])
    except psycopg.errors.UniqueViolation:
        _bad("An asset with that host name already exists.", 409)
    return {k: old[k] for k in ("hostname", "asset_type", "mgmt_addr", "lifecycle")}


def save_target(asset_id, b, by):
    """Create or update the target for (asset, adapter). Always (re)saved SWITCHED OFF and with safeguards untouched unless the settings that matter changed."""
    adapter = str(b.get("adapter") or "")
    if adapter not in KIND_FOR:
        _bad("Choose Windows, Hyper-V, SNMP or reachability.")
    a = db.one("SELECT asset_type, mgmt_addr, lifecycle FROM mon.asset WHERE asset_id = %s AND NOT is_demo", [int(asset_id)])
    if not a:
        _bad("No such asset.", 404)
    if a["asset_type"] not in TYPES_FOR[adapter]:
        _bad(f"A {a['asset_type'].replace('_', ' ').lower()} cannot be monitored with {adapter}.")
    if not a["mgmt_addr"]:
        _bad("Give the asset a management address first.")
    try:
        interval = int(b.get("interval_s") or 300)
    except (TypeError, ValueError):
        _bad("Interval must be a whole number of seconds.")
    if interval < MIN_INTERVAL or interval > 86400:
        _bad(f"Interval must be between {MIN_INTERVAL} and 86400 seconds.")
    cred = str(b.get("credential_ref") or "") or None
    options = {}
    if adapter == "icmp_tcp":
        if cred:
            _bad("Reachability checks need no credential.")
        try:
            options = mon_reach.clean_options(b)
        except ValueError as e:
            _bad(str(e))
    if cred:
        c = db.one("SELECT kind FROM mon.credential_ref WHERE ref_name = %s", [cred])
        if not c:
            _bad("No such credential name.")
        if c["kind"] != KIND_FOR[adapter]:
            _bad("That credential is the wrong kind for this adapter.")
    with db.write() as con:
        row = _one(con, """INSERT INTO mon.target (asset_id, adapter, interval_s, credential_ref, notes, options) VALUES (%s,%s,%s,%s,%s,%s::jsonb)
                             ON CONFLICT (asset_id, adapter) DO UPDATE SET interval_s = EXCLUDED.interval_s, credential_ref = EXCLUDED.credential_ref, notes = EXCLUDED.notes,
                             options = CASE WHEN EXCLUDED.options = '{}'::jsonb THEN mon.target.options ELSE EXCLUDED.options END,
                             enabled = FALSE RETURNING target_id""", (int(asset_id), adapter, interval, cred, _text(b, "notes", 300), json.dumps(options)))
    return row["target_id"]


def _target(con, target_id):
    t = _one(con, """SELECT t.*, a.asset_type, a.lifecycle FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE t.target_id = %s AND NOT a.is_demo FOR UPDATE OF t""", [int(target_id)])
    if not t:
        _bad("No such target.", 404)
    return t


def set_safeguards(target_id, b, by):
    """A person confirms, on the device itself, that each safeguard is true. Taking one back also switches the target off."""
    if set(b) - set(SNMP_SAFEGUARDS) - {"confirm"}:
        _bad("Unknown safeguard.")
    new = {k: bool(b.get(k)) for k in SNMP_SAFEGUARDS}
    with db.write() as con:
        t = _target(con, target_id)
        if t["adapter"] != "snmp":
            _bad("Safeguards apply to SNMP targets only.")
        newly = [k for k in SNMP_SAFEGUARDS if new[k] and not (t["safeguards"] or {}).get(k)]
        if newly and b.get("confirm") is not True:      # taking a safeguard back needs no confirmation
            _bad("Tick 'I have checked these on the device' to record the confirmation.")
        con.execute("UPDATE mon.target SET safeguards = %s::jsonb, enabled = enabled AND %s WHERE target_id = %s", (json.dumps(new), all(new.values()), int(target_id)))
    return {"before": t["safeguards"], "after": new}


def set_enabled(target_id, enabled, by):
    with db.write() as con:
        t = _target(con, target_id)
        if enabled:
            if t["lifecycle"] != "ACTIVE":
                _bad("A retired asset cannot be monitored.")
            if KIND_FOR[t["adapter"]] and not t["credential_ref"]:
                _bad("Choose a credential name first.")
            if t["adapter"] == "snmp":
                missing = [k for k in SNMP_SAFEGUARDS if not (t["safeguards"] or {}).get(k)]
                if missing:
                    _bad("Confirm all four SNMP safeguards first: " + ", ".join(missing) + ".")
        con.execute("UPDATE mon.target SET enabled = %s, consecutive_failures = CASE WHEN %s THEN 0 ELSE consecutive_failures END WHERE target_id = %s", (bool(enabled), bool(enabled), int(target_id)))
    return {"target_id": int(target_id), "enabled": bool(enabled), "adapter": t["adapter"]}


# ---------------------------------------------------------------- assets from the ITAM asset register (read only: the register is never changed from here)
# servers, real switches (not SFPs, fibre modules or hubs) and routers that are current and in use
ELIGIBLE = """a.is_current = 1 AND a.asset_status = 'IN_USE' AND ((a.asset_class = 'SERVER' AND a.asset_type IN ('SERVER', 'VM SERVER'))
              OR (a.asset_class = 'SWITCH' AND a.asset_type IN ('L2 SWITCH', 'L3 SWITCH')) OR a.asset_class = 'ROUTER')"""
KINDS = ("SERVER", "SWITCH", "ROUTER")
UNMANAGED_MAKES = {"D-LINK", "DIGISOL", "NETGEAR"}          # usually no SNMP: offered ping/TCP only
_REG = """SELECT a.asset_key, a.hostname, a.asset_class, a.asset_type, a.make, a.model, a.location_code, a.asset_status,
                 COALESCE(NULLIF(trim(a.mgmt_ip), ''), NULLIF(trim(a.ip_address), '')) AS address FROM asset a"""


def _mon_type(r):
    return "VIRTUAL_MACHINE" if r["asset_type"] == "VM SERVER" else "PHYSICAL_SERVER" if r["asset_class"] == "SERVER" else "NETWORK_DEVICE"


def _reg_name(r):
    for n in (r["hostname"], r["asset_key"]):
        if n and HOST_RE.match(n.strip()):
            return n.strip()
    return None


def _reg_addr(v):
    try:
        return str(ipaddress.ip_address((v or "").strip()))
    except ValueError:
        return None


def _problem(r):
    if not _reg_name(r):
        return "no usable host name in the register"
    if not _reg_addr(r["address"]):
        return "no valid IP address in the register"
    return None


def _checks(r):
    return ["Ping/TCP"] + (["Windows"] if r["asset_class"] == "SERVER" else [] if (r["make"] or "").upper() in UNMANAGED_MAKES else ["SNMP"])


def register_candidates(site=None, kind=None, q=None, limit=500):
    """What could be added to monitoring, with the reason when an asset cannot be (yet)."""
    where, p = [ELIGIBLE], []
    if site:
        where.append("a.location_code = %s")
        p.append(site)
    if kind in KINDS:
        where.append("a.asset_class = %s")
        p.append(kind)
    if q:
        where.append("(a.hostname ILIKE %s OR a.asset_key ILIKE %s OR a.ip_address ILIKE %s OR a.make ILIKE %s)")
        p += [f"%{q.strip()}%"] * 4
    rows = db.query(f"{_REG} WHERE {' AND '.join(where)} ORDER BY a.location_code, a.asset_class, a.hostname LIMIT %s", p + [max(1, min(int(limit), 1000))])
    linked = {r["itam_asset_key"] for r in db.query("SELECT itam_asset_key FROM mon.asset WHERE itam_asset_key IS NOT NULL AND NOT is_demo")}
    for r in rows:
        r.update(in_monitoring=r["asset_key"] in linked, problem=_problem(r), name=_reg_name(r), address=_reg_addr(r["address"]) or r["address"], checks=_checks(r))
    return rows


def locations():
    """Sites = the register's location codes that hold servers, switches or routers, with how many are in monitoring and switched on."""
    return db.query(f"""SELECT a.location_code, COUNT(*) AS in_register, COUNT(m.asset_id) AS in_monitoring,
                               COUNT(m.asset_id) FILTER (WHERE EXISTS (SELECT 1 FROM mon.target t WHERE t.asset_id = m.asset_id AND t.enabled)) AS monitoring_on
                        FROM asset a LEFT JOIN mon.asset m ON m.itam_asset_key = a.asset_key AND NOT m.is_demo
                        WHERE {ELIGIBLE} AND a.location_code IS NOT NULL GROUP BY 1 ORDER BY 1""")


def _site_for(con, code):
    if not code:
        return None
    row = _one(con, "SELECT site_id FROM mon.site WHERE location_code = %s AND NOT is_demo", [code])
    if row:
        return row["site_id"]
    row = _one(con, "SELECT site_id FROM mon.site WHERE name = %s AND NOT is_demo", [code])       # a site typed in by hand with the same name: link it
    if row:
        con.execute("UPDATE mon.site SET location_code = %s WHERE site_id = %s", (code, row["site_id"]))
        return row["site_id"]
    return _one(con, "INSERT INTO mon.site (name, location_code, notes) VALUES (%s,%s,'From the asset register') RETURNING site_id", (code, code))["site_id"]


def add_from_register(keys, by):
    """Add register assets to monitoring. Each gets its checks created SWITCHED OFF. Returns what was added and what was skipped, and why."""
    keys = [str(k) for k in (keys or []) if k][:300]
    if not keys:
        _bad("Choose at least one asset.")
    added, skipped = [], []
    for key in keys:
        r = db.one(f"{_REG} WHERE {ELIGIBLE} AND a.asset_key = %s", [key])
        if not r:
            skipped.append({"asset_key": key, "why": "not a server, switch or router in use in the register"})
            continue
        why = _problem(r)
        if why:
            skipped.append({"asset_key": key, "hostname": r["hostname"], "why": why})
            continue
        name, addr = _reg_name(r), _reg_addr(r["address"])
        if db.one("SELECT 1 AS x FROM mon.asset WHERE itam_asset_key = %s AND NOT is_demo", [key]):
            skipped.append({"asset_key": key, "hostname": name, "why": "already in monitoring"})
            continue
        try:
            with db.write() as con:
                aid = _one(con, """INSERT INTO mon.asset (hostname, asset_type, site_id, mgmt_addr, vendor, model, origin, is_demo, itam_asset_key)
                                   VALUES (%s,%s,%s,%s,%s,%s,'CONFIGURED',FALSE,%s) RETURNING asset_id""",
                           (name, _mon_type(r), _site_for(con, r["location_code"]), addr, r["make"], r["model"], key))["asset_id"]
                con.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, options) VALUES (%s,'icmp_tcp',60,%s::jsonb)", (aid, json.dumps({"icmp": True, "tcp_ports": []})))
                if r["asset_class"] == "SERVER":
                    con.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, options) VALUES (%s,'windows',300,%s::jsonb)", (aid, json.dumps({"services": []})))
                elif (r["make"] or "").upper() not in UNMANAGED_MAKES:
                    con.execute("INSERT INTO mon.target (asset_id, adapter, interval_s) VALUES (%s,'snmp',300)", (aid,))
            added.append({"asset_key": key, "asset_id": aid, "hostname": name})
        except psycopg.errors.UniqueViolation:
            skipped.append({"asset_key": key, "hostname": name, "why": "a monitored asset with that host name already exists"})
    return {"added": added, "skipped": skipped}


def register_state(a):
    """How a linked asset compares with its register record now: None when it matches."""
    r = db.one(f"{_REG} WHERE a.asset_key = %s AND a.is_current = 1", [a["itam_asset_key"]])
    if not r:
        return {"gone": True, "why": "no longer a current record in the asset register"}
    if r["asset_status"] != "IN_USE":
        return {"gone": True, "why": f"marked {(r['asset_status'] or 'unknown').replace('_', ' ').lower()} in the asset register"}
    site = db.one("SELECT location_code FROM mon.site WHERE site_id = %s", [a["site_id"]]) if a.get("site_id") else None
    differs = [f for f, mine, theirs in (("host name", a["hostname"], _reg_name(r)), ("address", a["mgmt_addr"], _reg_addr(r["address"])),
                                         ("site", (site or {}).get("location_code"), r["location_code"])) if (theirs or None) != (mine or None)]
    return {"gone": False, "differs": differs} if differs else None


def sync_from_register(asset_id, by):
    """Take the register's current host name, address, make, model and location. If the register no longer has it in use, monitoring is retired (switched off, kept)."""
    with db.write() as con:
        a = _one(con, "SELECT * FROM mon.asset WHERE asset_id = %s AND NOT is_demo FOR UPDATE", [int(asset_id)])
        if not a or not a["itam_asset_key"]:
            _bad("This asset is not linked to the asset register.", 404)
        r = _one(con, f"{_REG} WHERE {ELIGIBLE} AND a.asset_key = %s", [a["itam_asset_key"]])
        before = {"hostname": a["hostname"], "mgmt_addr": a["mgmt_addr"], "lifecycle": a["lifecycle"]}
        if not r:
            con.execute("UPDATE mon.asset SET lifecycle = 'RETIRED' WHERE asset_id = %s", [a["asset_id"]])
            con.execute("UPDATE mon.target SET enabled = FALSE WHERE asset_id = %s", [a["asset_id"]])
            return {"retired": True, "before": before}
        name, addr = _reg_name(r), _reg_addr(r["address"])
        if not name or not addr:
            _bad("The register record has no usable host name or IP address. Fix it in the register first.")
        try:
            with con.transaction():
                con.execute("UPDATE mon.asset SET hostname = %s, mgmt_addr = %s, vendor = %s, model = %s, site_id = %s, asset_type = %s WHERE asset_id = %s",
                            (name, addr, r["make"], r["model"], _site_for(con, r["location_code"]), _mon_type(r), a["asset_id"]))
        except psycopg.errors.UniqueViolation:
            _bad("Another monitored asset already uses that host name.", 409)
    return {"retired": False, "before": before, "after": {"hostname": name, "mgmt_addr": addr}}


def set_asset_monitoring(asset_id, on, by):
    """The single On/Off switch for an asset. Off switches every check off. On switches on every check that is ready and says why the others are not;
    if none is ready, nothing changes and the reasons are the error."""
    a = db.one("SELECT asset_id, hostname, lifecycle, mgmt_addr, itam_asset_key, site_id FROM mon.asset WHERE asset_id = %s AND NOT is_demo", [int(asset_id)])
    if not a:
        _bad("No such asset.", 404)
    if not on:
        with db.write() as con:
            con.execute("UPDATE mon.target SET enabled = FALSE WHERE asset_id = %s", [a["asset_id"]])
        return {"asset_id": a["asset_id"], "hostname": a["hostname"], "on": [], "not_ready": [], "monitoring": False}
    if a["lifecycle"] != "ACTIVE":
        _bad(f"{a['hostname']}: a retired asset cannot be monitored.")
    if not a["mgmt_addr"]:
        _bad(f"{a['hostname']}: no address to check.")
    if a["itam_asset_key"]:
        reg = register_state(a)
        if reg and reg.get("gone"):
            _bad(f"{a['hostname']}: {reg['why']}.")
    targets = db.query("SELECT target_id, adapter FROM mon.target WHERE asset_id = %s ORDER BY target_id", [a["asset_id"]])
    if not targets:
        _bad(f"{a['hostname']}: no checks are set up yet.")
    ok, not_ready = [], []
    for t in targets:
        try:
            set_enabled(t["target_id"], True, by)
            ok.append(t["adapter"])
        except auth.AuthError as e:
            not_ready.append({"adapter": t["adapter"], "why": str(e)})
    if not ok:
        _bad(f"{a['hostname']} can't be turned on yet: " + " ".join(n["why"] for n in not_ready))
    return {"asset_id": a["asset_id"], "hostname": a["hostname"], "on": ok, "not_ready": not_ready, "monitoring": True}


def set_many(asset_ids, on, by):
    done, refused = [], []
    for aid in [int(x) for x in (asset_ids or [])][:500]:
        try:
            done.append(set_asset_monitoring(aid, on, by))
        except auth.AuthError as e:
            refused.append({"asset_id": aid, "why": str(e)})
    return {"done": done, "refused": refused}
