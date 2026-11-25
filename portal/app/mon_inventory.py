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
    return db.query("SELECT site_id, name, notes FROM mon.site WHERE NOT is_demo ORDER BY name")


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
    assets = db.query("SELECT asset_id, hostname, asset_type, site_id, mgmt_addr, vendor, model, os_name, lifecycle, origin FROM mon.asset WHERE NOT is_demo ORDER BY hostname LIMIT 500")
    targets = db.query("""SELECT t.target_id, t.asset_id, t.adapter, t.interval_s, t.enabled, t.credential_ref, t.safeguards, t.options, t.notes, t.last_poll_at, t.last_ok_at, t.last_error
                          FROM mon.target t JOIN mon.asset a USING (asset_id) WHERE NOT a.is_demo ORDER BY t.target_id""")
    by = {}
    for t in targets:
        by.setdefault(t["asset_id"], []).append(t)
    for a in assets:
        a["targets"] = by.get(a["asset_id"], [])
    return {"assets": assets, "sites": sites(), "credentials": credentials(), "asset_types": list(ASSET_TYPES), "adapters": {k: {"kinds": KIND_FOR.get(k), "types": sorted(TYPES_FOR.get(k, ()))} for k in ("windows", "hyperv", "snmp", "icmp_tcp")},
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
