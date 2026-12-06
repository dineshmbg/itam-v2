"""Maintenance Register: one job card per asset brought to the office for repair, from the helpdesk counter back to the user.

Approved with the user on 2026-12-05 (demo: samples/Maintenance_Register_Demo.html). It is a module of its own and never writes into
Inward, Outward, OEM RMA or Calls. Six stages: Receive (helpdesk) > Diagnose > Repair > Test > Close (diagnosis report) > Hand over
(helpdesk). The NOC ticket no comes from the NOC ticketing system outside the portal: it is not asked at receipt, it can be entered at any
stage, and the job cannot be closed without it.

Job no MR-YYYY-NNNN (calendar year of the receive date, running number restarting every 1 January) is given by the database only when
Receive succeeds, under a lock, so two helpdesk users never get the same number and abandoned forms leave no gaps. Nothing is deleted:
a job entered by mistake is Cancelled with a reason, a part line entered by mistake is voided.

Who: an administrator (or a User with extended access) everything; a User granted maint_access HELPDESK receives, assigns, hands over
and sees every job; ENGINEER sees and works (stages 2-5) only jobs assigned to their own engineer_key. NONE (the default) sees nothing.
"""
import datetime as dt
import html
import io
import json
import re

from . import auth, db, mailer
from .edit import Conflict, Invalid, NotFound, _rows

KINDS = ("DESKTOP", "LAPTOP", "SERVER", "PRINTER", "SCANNER", "UPS")   # checklist sets; LAPTOP/SERVER stay for older jobs
# only assets of these register classes are found and received (user's rule, 12-05); a DESKTOP-class office laptop keeps the laptop lists
RECEIVE_CLASSES = ("DESKTOP", "WORKSTATION", "PRINTER", "UPS", "SCANNER")
NOT_COVERED = "This asset class is not handled by the Maintenance Register (desktops, workstations, printers, UPS and scanners only)."
LISTS = ("PROBLEM", "ACCESSORY", "FAULT", "TEST", "HANDOVER")
STATUS = {"RECEIVED": "Received", "DIAGNOSIS": "Under diagnosis", "REPAIR": "Under repair", "AWAITING_PART": "Awaiting part", "WITH_VENDOR": "With vendor",
          "TESTING": "Testing", "READY": "Ready for hand over", "HANDED_OVER": "Handed over", "CANCELLED": "Cancelled"}
OPEN = ("RECEIVED", "DIAGNOSIS", "REPAIR", "AWAITING_PART", "WITH_VENDOR", "TESTING", "READY")
PRIORITY_DAYS = {"NORMAL": 5, "HIGH": 2, "CRITICAL": 1}
ROUTES = {"IN_HOUSE": "In-house repair", "PART": "Part needed", "VENDOR": "Send unit to vendor / OEM", "NOT_REPAIRABLE": "Not repairable"}
OUTCOMES = {"REPAIRED": "Repaired", "NOT_REPAIRABLE": "Not repairable", "RETURNED_UNREPAIRED": "Returned unrepaired", "NO_FAULT": "No fault found"}
COVERAGE = {"WARRANTY": "Warranty", "AMC": "AMC", "STOCK": "Own stock", "CHARGEABLE": "Chargeable"}
SOURCES = ("OEM", "AMC VENDOR", "OWN STOCK", "PURCHASED")
DISPOSAL = ("RETURNED TO OEM", "RETURNED TO VENDOR", "KEPT BY ONGC (DATA SECURITY)", "SCRAPPED")
UNCOLLECTED_DAYS = 3
PHOTO_MAX = 600_000          # bytes, after the browser has scaled the picture down

DDL = [
    """CREATE TABLE IF NOT EXISTS maint_job (
         job_no TEXT PRIMARY KEY, yr INT NOT NULL, seq INT NOT NULL, UNIQUE (yr, seq),
         asset_key TEXT NOT NULL, kind TEXT NOT NULL, snapshot JSONB NOT NULL,
         owner_cpf TEXT, owner_name TEXT, owner_email TEXT NOT NULL,
         brought_by TEXT NOT NULL DEFAULT 'SELF', brought_cpf TEXT, brought_name TEXT, brought_email TEXT,
         mobile TEXT NOT NULL, ext TEXT, problem_cat TEXT NOT NULL, problem_text TEXT NOT NULL, priority TEXT NOT NULL DEFAULT 'NORMAL',
         accessories JSONB NOT NULL DEFAULT '[]', accessories_other TEXT, condition_text TEXT, format_consent BOOLEAN NOT NULL DEFAULT FALSE,
         received_at TIMESTAMPTZ NOT NULL DEFAULT now(), received_by TEXT NOT NULL,
         status TEXT NOT NULL DEFAULT 'RECEIVED', engineer_key TEXT, noc_ticket TEXT,
         diag_at TIMESTAMPTZ, fault_cat TEXT, observations TEXT, root_cause TEXT, repair_route TEXT,
         wait_since TIMESTAMPTZ, wait_kind TEXT, wait_detail JSONB, wait_total_s BIGINT NOT NULL DEFAULT 0,
         test_checks JSONB, test_findings TEXT, test_result TEXT, tested_by TEXT, tested_at TIMESTAMPTZ,
         outcome TEXT, resolution TEXT, advice TEXT, ready_at TIMESTAMPTZ, closed_by TEXT, report_pdf BYTEA,
         reviewed_by TEXT, reviewed_at TIMESTAMPTZ,
         handed_to_cpf TEXT, handed_to_name TEXT, handed_reason TEXT, handed_at TIMESTAMPTZ, handed_engineer TEXT, handed_helpdesk TEXT,
         accessories_returned JSONB, handover_checks JSONB, accessories_note TEXT, feedback INT, user_remarks TEXT, handover_pdf BYTEA,
         reminded_at TIMESTAMPTZ, cancel_reason TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
         CHECK (status IN ('RECEIVED','DIAGNOSIS','REPAIR','AWAITING_PART','WITH_VENDOR','TESTING','READY','HANDED_OVER','CANCELLED')),
         CHECK (priority IN ('NORMAL','HIGH','CRITICAL')), CHECK (feedback IS NULL OR feedback BETWEEN 1 AND 5))""",
    "CREATE INDEX IF NOT EXISTS ix_maint_job_asset ON maint_job (asset_key)",
    "CREATE INDEX IF NOT EXISTS ix_maint_job_status ON maint_job (status)",
    # one open job per asset, enforced by the database as well as by receive()
    "CREATE UNIQUE INDEX IF NOT EXISTS ux_maint_job_open ON maint_job (asset_key) WHERE status NOT IN ('HANDED_OVER','CANCELLED')",
    """CREATE TABLE IF NOT EXISTS maint_event (
         event_id BIGSERIAL PRIMARY KEY, job_no TEXT NOT NULL REFERENCES maint_job(job_no), at TIMESTAMPTZ NOT NULL DEFAULT now(),
         by_user TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, detail JSONB)""",
    "CREATE INDEX IF NOT EXISTS ix_maint_event_job ON maint_event (job_no, event_id)",
    """CREATE TABLE IF NOT EXISTS maint_part (
         part_id BIGSERIAL PRIMARY KEY, job_no TEXT NOT NULL REFERENCES maint_job(job_no), part TEXT NOT NULL, old_serial TEXT, new_serial TEXT,
         source TEXT, coverage TEXT NOT NULL, cost NUMERIC(12,2), ref TEXT, disposal TEXT,
         added_by TEXT NOT NULL, added_at TIMESTAMPTZ NOT NULL DEFAULT now(), void_reason TEXT, voided_by TEXT,
         CHECK (coverage IN ('WARRANTY','AMC','STOCK','CHARGEABLE')))""",
    """CREATE TABLE IF NOT EXISTS maint_photo (
         photo_id BIGSERIAL PRIMARY KEY, job_no TEXT NOT NULL REFERENCES maint_job(job_no), name TEXT, mime TEXT NOT NULL, data BYTEA NOT NULL,
         added_by TEXT NOT NULL, added_at TIMESTAMPTZ NOT NULL DEFAULT now())""",
    """CREATE TABLE IF NOT EXISTS maint_list (
         kind TEXT NOT NULL, list TEXT NOT NULL, item TEXT NOT NULL, sort INT NOT NULL DEFAULT 0, active BOOLEAN NOT NULL DEFAULT TRUE,
         PRIMARY KEY (kind, list, item))""",
    # who may use the module (see the module docstring)
    "ALTER TABLE portal_user ADD COLUMN IF NOT EXISTS maint_access TEXT NOT NULL DEFAULT 'NONE'",
    "ALTER TABLE portal_user DROP CONSTRAINT IF EXISTS portal_user_maint_access_check",
    "ALTER TABLE portal_user ADD CONSTRAINT portal_user_maint_access_check CHECK (maint_access IN ('NONE','ENGINEER','HELPDESK'))",
]

# Starting lists per asset type (the user checks and edits them later; retired items stay readable on old jobs).
STARTER = {
    "DESKTOP": {
        "PROBLEM": ["No power", "No display", "Slow performance", "Hang / auto restart", "Boot failure", "Hard disk / SSD", "RAM / beep codes", "SMPS",
                    "Keyboard / mouse", "Monitor", "OS / software", "Network / LAN", "USB / ports", "Virus / malware", "Other"],
        "ACCESSORY": ["Monitor", "Keyboard", "Mouse", "CPU power cable", "Monitor power cable", "VGA / HDMI cable", "LAN cable", "Webcam / speakers"],
        "FAULT": ["Motherboard", "SMPS", "RAM", "Hard disk / SSD", "Processor / cooling fan", "CMOS battery", "Monitor panel", "Monitor power board",
                  "Keyboard / mouse", "Network card", "OS corruption", "Driver / software", "Virus / malware", "No fault found"],
        "TEST": ["Powers on, POST clean", "Boots to Windows within 2 minutes", "Domain login works", "LAN and intranet reachable", "All USB ports work",
                 "Monitor display, no lines", "Keyboard and mouse work", "Antivirus and patch agent running", "Disk health (SMART) OK", "2-hour burn-in"],
        "HANDOVER": ["Asset tag intact", "User logged in and checked", "Shared printers / drives mapped", "Data checked by user"]},
    "LAPTOP": {
        "PROBLEM": ["No power", "Battery not charging", "No display / lines", "Broken screen", "Keyboard", "Touchpad", "Hinge / body damage", "Overheating",
                    "Slow performance", "Boot failure", "Wi-Fi", "Webcam / mic / audio", "Charging port", "Liquid spill", "OS / software", "Other"],
        "ACCESSORY": ["Adapter / charger", "Power cord", "Laptop bag", "Mouse", "Docking station", "Security lock"],
        "FAULT": ["Motherboard", "Battery", "Adapter", "LCD panel", "Display cable", "Keyboard", "Touchpad", "Hinge / body", "RAM", "SSD",
                  "Fan / thermal paste", "Wi-Fi card", "DC jack", "Liquid damage", "OS / software", "No fault found"],
        "TEST": ["Powers on, no beep codes", "Display at all brightness levels, external port", "Every key on the keyboard", "Touchpad and clicks",
                 "Battery charges and holds charge", "Wi-Fi and LAN", "Webcam, mic and speakers", "Domain login works", "Antivirus and patch agent running", "4-hour burn-in"],
        "HANDOVER": ["Asset tag intact", "User logged in and checked", "Battery level shown to user", "Data checked by user"]},
    "SERVER": {
        "PROBLEM": ["Not booting", "Disk failure / RAID degraded", "Power supply fault", "Fan / temperature alert", "Memory error", "Network port down",
                    "iLO / iDRAC alert", "OS crash", "Performance", "Other"],
        "ACCESSORY": ["Power cords (2)", "Rail kit", "Front bezel and keys", "Spare disk caddies", "Network cables"],
        "FAULT": ["Power supply", "Hard disk", "RAID controller / battery", "Memory DIMM", "Fan", "System board", "Network card", "iLO / iDRAC",
                  "Backplane", "Firmware", "OS", "No fault found"],
        "TEST": ["Both power supplies redundant", "POST clean, no amber LED", "RAID array optimal", "Memory test passed", "All network links up",
                 "iLO / iDRAC reachable", "OS boots, services running", "Firmware at approved level", "8-hour burn-in"],
        "HANDOVER": ["Rack-mounted and cabled", "Owner confirms services / data", "Monitoring alerts cleared", "Asset tag intact"]},
    "PRINTER": {
        "PROBLEM": ["Paper jam", "Poor print quality", "Not printing", "Error code on panel", "Fuser noise", "Toner / cartridge", "Network printing",
                    "Scan not working (MFP)", "Paper pickup", "Other"],
        "ACCESSORY": ["Power cord", "USB cable", "LAN cable", "Toner / cartridge", "Paper tray"],
        "FAULT": ["Fuser unit", "Pickup roller", "Drum unit", "Toner / cartridge", "Transfer roller", "Formatter board", "Power board",
                  "Laser scanner unit", "Network card", "Firmware", "No fault found"],
        "TEST": ["Self-test page clean", "20-page print run, no jam", "Duplex printing", "All paper trays", "Network print from user PC",
                 "Scan / copy (MFP)", "No error on panel"],
        "HANDOVER": ["Test page shown to user", "Page counter noted", "Installed on user PC", "Asset tag intact"]},
    "SCANNER": {
        "PROBLEM": ["Not scanning", "Lines on image", "Paper feed / ADF", "Not detected by PC", "Driver / software", "Glass damage", "Other"],
        "ACCESSORY": ["Power adapter", "USB cable", "ADF tray", "Driver CD"],
        "FAULT": ["Feed roller / ADF", "Image sensor", "Lamp", "Glass", "Main board", "Driver / software", "No fault found"],
        "TEST": ["Flatbed scan clean", "ADF 20 sheets, no misfeed", "Duplex scan", "Resolution check", "Scan to user PC", "No lines or streaks"],
        "HANDOVER": ["Sample scan shown to user", "Driver installed on user PC", "Asset tag intact"]},
    "UPS": {
        "PROBLEM": ["No output", "Battery backup low", "Continuous beeping / alarm", "Not switching on", "Overload", "Not charging", "Burning smell / noise", "Display / panel fault", "Other"],
        "ACCESSORY": ["Power cord", "Output cables", "External battery pack", "Communication cable"],
        "FAULT": ["Battery", "Inverter board", "Charger board", "Relay", "Fan", "Display / panel", "MOSFET / power section", "Fuse", "No fault found"],
        "TEST": ["Output voltage within limits", "Switches to battery on mains failure", "Backup time at load", "Battery charges", "No alarm or fault LED", "Overload cut-off works", "2-hour load run"],
        "HANDOVER": ["Installed and load connected", "Backup shown to user", "Asset tag intact"]},
}


class MaintError(Exception):
    http_error = True
    status = 400


def seed_lists(con):
    for kind, lists in STARTER.items():
        for name, items in lists.items():
            for i, item in enumerate(items):
                con.execute("INSERT INTO maint_list (kind, list, item, sort) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (kind, name, item, (i + 1) * 10))


# ---------------------------------------------------------------- who may do what
def access(u):
    """ADMIN / HELPDESK / ENGINEER / NONE."""
    if auth.is_admin(u):
        return "ADMIN"
    return u.get("maint_access") or "NONE"


def _deny(msg="You do not have access to this."):
    raise auth.AuthError(msg, 403, code="forbidden")


def require_any(u):
    if access(u) == "NONE":
        _deny("The Maintenance Register has not been opened for your account. Ask an administrator.")


def is_desk(u):
    return access(u) in ("ADMIN", "HELPDESK")


def _can_see(u, job):
    a = access(u)
    return a in ("ADMIN", "HELPDESK") or (a == "ENGINEER" and job["engineer_key"] and job["engineer_key"] == u.get("engineer_key"))


def _can_work(u, job):
    """Engineer stages (diagnose, repair, test, close): an administrator, or the engineer the job is assigned to."""
    return access(u) == "ADMIN" or (access(u) != "NONE" and job["engineer_key"] and job["engineer_key"] == u.get("engineer_key"))


def _need_desk(u):
    if not is_desk(u):
        _deny("Only the helpdesk or an administrator can do this.")


def _need_work(u, job):
    if not _can_work(u, job):
        _deny("Only the engineer assigned to this job (or an administrator) can do this.")


# ---------------------------------------------------------------- helpers
def kind_of(row):
    t, c = (row.get("asset_type") or "").upper(), (row.get("asset_class") or "").upper()
    if c not in RECEIVE_CLASSES:
        return None
    if t in ("LAPTOP", "OFFICE LAPTOP", "TABLET") or c == "LAPTOP":
        return "LAPTOP"
    if c in ("DESKTOP", "WORKSTATION"):
        return "DESKTOP"
    return c if c in KINDS else None


def coverage(row, on=None):
    on = on or dt.date.today()
    ct, end = (row.get("cover_type") or "").upper(), row.get("cover_expiry_date")
    if ct not in ("WRTY", "AMC") or (end and end < on):
        return "OUT_OF_COVER"
    return "WARRANTY" if ct == "WRTY" else "AMC"


def _txt(v, n=2000):
    v = re.sub(r"[ \t]+", " ", str(v or "")).strip()
    return v[:n] or None


def _email(v, field):
    v = (v or "").strip().lower()
    if v and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
        raise Invalid("Enter a valid e-mail address.", {field: "not a valid e-mail address"})
    return v or None


def _now():
    return dt.datetime.now().astimezone()


def _event(con, no, by, kind, text, detail=None):
    con.execute("INSERT INTO maint_event (job_no, by_user, kind, text, detail) VALUES (%s,%s,%s,%s,%s::jsonb)", (no, by, kind, text, json.dumps(detail, default=str) if detail else None))
    con.execute("UPDATE maint_job SET updated_at = now() WHERE job_no = %s", (no,))


def _load(con, no, lock=True):
    r = _rows(con, "SELECT * FROM maint_job WHERE job_no = %s" + (" FOR UPDATE" if lock else ""), (str(no or "").strip().upper(),))
    if not r:
        raise NotFound(f"Job '{no}' was not found.")
    return r[0]


def _status(con, job, new, by, text, detail=None):
    con.execute("UPDATE maint_job SET status = %s WHERE job_no = %s", (new, job["job_no"]))
    _event(con, job["job_no"], by, "STATUS", text, {"from": job["status"], "to": new, **(detail or {})})
    job["status"] = new


def _must_be(job, *states):
    if job["status"] not in states:
        raise Conflict(f"Job {job['job_no']} is {STATUS[job['status']].lower()}; this step is not possible now.", {"status": job["status"]})


def lists(kind, active_only=True):
    rows = db.query("SELECT list, item, active FROM maint_list WHERE kind = %s" + (" AND active" if active_only else "") + " ORDER BY list, sort, item", [kind])
    out = {k: [] for k in LISTS}
    for r in rows:
        out[r["list"]].append(r["item"] if active_only else {"item": r["item"], "active": r["active"]})
    return out


MAIL_DOMAIN = "ongc.co.in"


def cpf_mail(cpf):
    """Every ONGC employee's mailbox is <CPF no>@ongc.co.in, so the e-mail is never typed."""
    c = str(cpf or "").strip()
    return f"{int(c)}@{MAIL_DOMAIN}" if c.isdigit() and int(c) > 0 else None


def _person(cpf):
    if not cpf:
        return None
    try:
        c = int(str(cpf).strip())
    except ValueError:
        return None
    return db.one("SELECT cpf_no, employee_name, designation, mobile_no FROM v_employee_current WHERE cpf_no = %s", [c])


def person(cpf):
    p = _person(cpf)
    if not p:
        raise NotFound(f"No employee with CPF no {cpf}.")
    return {"cpf": str(p["cpf_no"]), "name": p["employee_name"], "designation": p["designation"], "mobile": p["mobile_no"], "email": cpf_mail(p["cpf_no"])}


# ---------------------------------------------------------------- stage 1: find the asset and receive it
def lookup(q, u):
    require_any(u)
    q = re.sub(r"\s+", "", str(q or "")).upper()
    if len(q) < 3:
        return {"rows": []}
    params = [list(RECEIVE_CLASSES), q, q, q, q]
    cpf_sql = ""
    if q.isdigit():
        cpf_sql = " OR cpf_no = %s"
        params.append(int(q))
    rows = db.query("SELECT asset_key, ci_no, asset_class, asset_type, make, model, serial_no, hostname, cpf_no, user_name, user_designation, user_mobile, user_department, "
                    "location_code, floor_area, room, engineer_name, cover_type, cover_expiry_date FROM asset WHERE is_current = 1 AND record_level = 'ASSET' "
                    "AND asset_class = ANY(%s) AND (upper(serial_no) = %s OR upper(hostname) = %s OR upper(asset_key) = %s OR upper(ci_no::text) = %s" + cpf_sql + ") ORDER BY asset_class, asset_key LIMIT 50", params)
    if not rows:
        other = db.one("SELECT asset_key, asset_class FROM asset WHERE is_current = 1 AND record_level = 'ASSET' AND (upper(serial_no) = %s OR upper(hostname) = %s "
                       "OR upper(asset_key) = %s OR upper(ci_no::text) = %s" + cpf_sql + ") LIMIT 1", params[1:])
        return {"rows": [], "note": f"{other['asset_key']} is a {other['asset_class'].lower().replace('_', ' ')}. {NOT_COVERED}" if other else None}
    out = []
    today = dt.date.today()
    for r in rows:
        k = kind_of(r)
        open_job = db.one("SELECT job_no, status FROM maint_job WHERE asset_key = %s AND status = ANY(%s)", [r["asset_key"], list(OPEN)])
        recent = db.one("SELECT count(*) n, max(received_at) last FROM maint_job WHERE asset_key = %s AND status <> 'CANCELLED' AND received_at > now() - interval '90 days'", [r["asset_key"]])
        hist = db.one("SELECT count(*) n FROM maint_job WHERE asset_key = %s AND status <> 'CANCELLED'", [r["asset_key"]])["n"]
        cov = coverage(r, today)
        warn = []
        if recent["n"] >= 2:
            warn.append(f"Repeat repair: {recent['n']} jobs on this asset in the last 90 days.")
        if cov != "OUT_OF_COVER" and r["cover_expiry_date"] and (r["cover_expiry_date"] - today).days <= 30:
            warn.append(f"{COVERAGE[cov]} cover ends on {r['cover_expiry_date']:%d-%m-%Y}.")
        out.append({**r, "kind": k, "coverage": cov, "open_job": open_job, "history": hist, "warnings": warn, "owner_email": cpf_mail(r["cpf_no"]),
                    "blocked": None if k else NOT_COVERED})
    return {"rows": out}


def suggest(q, u):
    """Live list while typing: people (CPF no / name) and assets (serial / host / asset id) whose text contains q."""
    require_any(u)
    q = re.sub(r"\s+", " ", str(q or "")).strip().upper()
    if len(q) < 2:
        return {"people": [], "assets": []}
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    base = "FROM asset WHERE is_current = 1 AND record_level = 'ASSET' AND asset_class = ANY(%s) "
    people = db.query("SELECT cpf_no::text AS cpf, max(user_name) AS name, count(*)::int AS n " + base +
                      "AND cpf_no > 0 AND (cpf_no::text LIKE %s OR upper(user_name) LIKE %s) GROUP BY cpf_no ORDER BY max(user_name), cpf_no LIMIT 10",
                      [list(RECEIVE_CLASSES), like.lstrip("%"), like])
    assets = db.query("SELECT asset_key, asset_type, make, model, serial_no, hostname " + base +
                      "AND (upper(serial_no) LIKE %s OR upper(hostname) LIKE %s OR upper(asset_key) LIKE %s) ORDER BY asset_key LIMIT 10", [list(RECEIVE_CLASSES), like, like, like])
    return {"people": people, "assets": assets}


def receive(b, u):
    """Stage 1. Gives the job no and saves the job card in one transaction. Returns the job no; the caller then sends the slip by e-mail."""
    _need_desk(u)
    key = str(b.get("asset_key") or "").strip().upper()
    missing = {}
    if not key:
        missing["asset_key"] = "find the asset first"
    mobile = _txt(b.get("mobile"), 40)
    if not mobile:
        missing["mobile"] = "required"
    problem = _txt(b.get("problem_text"), 4000)
    if not problem:
        missing["problem_text"] = "required"
    cat = _txt(b.get("problem_cat"), 120)
    if not cat:
        missing["problem_cat"] = "required"
    by = "OTHER" if b.get("brought_by") == "OTHER" else "SELF"
    if by == "OTHER" and not _txt(b.get("brought_name"), 120):
        missing["brought_name"] = "who brought it"
    if missing:
        raise Invalid("Fill in: " + ", ".join(missing) + ". No job no is given until the job card can be saved.", missing)
    pr = b.get("priority") or "NORMAL"
    if pr not in PRIORITY_DAYS:
        raise Invalid("Choose a priority.", {"priority": "invalid"})
    row = db.one("SELECT * FROM asset WHERE asset_key = %s AND is_current = 1", [key])
    if not row:
        raise NotFound(f"Asset '{key}' is not in the register.")
    # filled as <owner CPF no>@ongc.co.in; the helpdesk may correct it (a typed address wins)
    owner_email = _email(b.get("owner_email"), "owner_email") or cpf_mail(row.get("cpf_no"))
    if not owner_email:
        raise Invalid("Enter the owner's e-mail - this asset has no owner CPF no in the register.", {"owner_email": "required"})
    kind = kind_of(row)
    if not kind:
        raise Invalid(NOT_COVERED, {"asset_key": "class not covered"})
    allowed = set(lists(kind)["ACCESSORY"])
    acc = [a for a in (b.get("accessories") or []) if a in allowed]
    if cat not in lists(kind)["PROBLEM"]:
        raise Invalid("Choose a problem category from the list.", {"problem_cat": "not in the list for this asset type"})
    snap = {f: row.get(f) for f in ("asset_key", "ci_no", "asset_class", "asset_type", "make", "model", "serial_no", "hostname", "cpf_no", "user_name", "user_designation",
                                     "user_department", "location_code", "floor_area", "room", "engineer_name", "cover_type", "cover_expiry_date")}
    snap["coverage"] = coverage(row)
    now = _now()
    with db.write() as con:
        con.execute("SELECT pg_advisory_xact_lock(7302101)")          # the job-no counter: one receive at a time
        if _rows(con, "SELECT 1 FROM maint_job WHERE asset_key = %s AND status = ANY(%s)", (key, list(OPEN))):
            raise Conflict(f"Asset {key} already has an open job. Open that job instead.", {})
        seq = _rows(con, "SELECT coalesce(max(seq), 0) + 1 AS n FROM maint_job WHERE yr = %s", (now.year,))[0]["n"]
        no = f"MR-{now.year}-{seq:04d}"
        bp = _person(b.get("brought_cpf")) if by == "OTHER" and b.get("brought_cpf") else None
        con.execute("""INSERT INTO maint_job (job_no, yr, seq, asset_key, kind, snapshot, owner_cpf, owner_name, owner_email, brought_by, brought_cpf, brought_name, brought_email,
                         mobile, ext, problem_cat, problem_text, priority, accessories, accessories_other, condition_text, format_consent, received_at, received_by)
                       VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s)""",
                    (no, now.year, seq, key, kind, json.dumps(snap, default=str), str(row["cpf_no"]) if row.get("cpf_no") else None, row.get("user_name"), owner_email,
                     by, str(bp["cpf_no"]) if bp else (_txt(b.get("brought_cpf"), 20) if by == "OTHER" else None), (bp["employee_name"] if bp else _txt(b.get("brought_name"), 120)) if by == "OTHER" else None,
                     (cpf_mail(b.get("brought_cpf")) or _email(b.get("brought_email"), "brought_email")) if by == "OTHER" else None,
                     mobile, _txt(b.get("ext"), 20), cat, problem, pr, json.dumps(acc), _txt(b.get("accessories_other"), 300), _txt(b.get("condition_text"), 2000),
                     bool(b.get("format_consent")), now, u["username"]))
        _event(con, no, u["username"], "RECEIVED", f"Asset {key} received by Helpdesk, job card created", {"coverage": snap["coverage"]})
        if b.get("engineer_key"):
            _assign(con, _load(con, no), b.get("engineer_key"), u)
    return no


def _assign(con, job, engineer, u):
    eng = str(engineer or "").strip().upper()
    if not _rows(con, "SELECT 1 FROM portal_engineer WHERE engineer_key = %s", (eng,)):
        raise Invalid("Choose an engineer from the list.", {"engineer_key": "unknown engineer"})
    con.execute("UPDATE maint_job SET engineer_key = %s WHERE job_no = %s", (eng, job["job_no"]))
    _event(con, job["job_no"], u["username"], "ASSIGNED", f"Assigned to {eng}", {"engineer": eng})
    if job["status"] == "RECEIVED":
        con.execute("UPDATE maint_job SET diag_at = now() WHERE job_no = %s", (job["job_no"],))
        _status(con, job, "DIAGNOSIS", u["username"], "Diagnosis started")


def assign(no, engineer, u):
    _need_desk(u)
    with db.write() as con:
        job = _load(con, no)
        _must_be(job, *OPEN)
        _assign(con, job, engineer, u)


def set_noc(no, noc, u):
    noc = _txt(noc, 60)
    with db.write() as con:
        job = _load(con, no)
        if not (is_desk(u) or _can_work(u, job)):
            _deny()
        if job["status"] == "CANCELLED":
            raise Conflict("This job is cancelled.", {})
        con.execute("UPDATE maint_job SET noc_ticket = %s WHERE job_no = %s", (noc.upper() if noc else None, job["job_no"]))
        _event(con, job["job_no"], u["username"], "NOC", f"NOC ticket no set to {noc.upper()}" if noc else "NOC ticket no cleared")
        fresh = _load(con, no, lock=False)
        if job["report_pdf"] is not None:
            con.execute("UPDATE maint_job SET report_pdf = %s WHERE job_no = %s", (report_pdf(fresh, _parts(con, no), con), job["job_no"]))
        if job["handover_pdf"] is not None:
            con.execute("UPDATE maint_job SET handover_pdf = %s WHERE job_no = %s", (handover_pdf(fresh, con), job["job_no"]))


# ---------------------------------------------------------------- stages 2-4
def diagnose(no, b, u):
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "DIAGNOSIS", "REPAIR")
        fault, obs, root, route = _txt(b.get("fault_cat"), 120), _txt(b.get("observations"), 4000), _txt(b.get("root_cause"), 1000), b.get("repair_route")
        bad = {k: "required" for k, v in (("fault_cat", fault), ("observations", obs), ("root_cause", root)) if not v}
        if route not in ROUTES:
            bad["repair_route"] = "choose one"
        if fault and fault not in lists(job["kind"])["FAULT"]:
            bad["fault_cat"] = "not in the list for this asset type"
        if bad:
            raise Invalid("Fill in the diagnosis.", bad)
        con.execute("UPDATE maint_job SET fault_cat=%s, observations=%s, root_cause=%s, repair_route=%s WHERE job_no=%s", (fault, obs, root, route, job["job_no"]))
        _event(con, job["job_no"], u["username"], "DIAGNOSIS", f"Diagnosis saved: {fault} ({ROUTES[route].lower()})", {"fault": fault, "root_cause": root, "route": route})
        if job["status"] == "DIAGNOSIS":
            _status(con, job, "REPAIR", u["username"], "Repair started")


def action(no, text, u):
    text = _txt(text, 4000)
    if not text:
        raise Invalid("Write what was done.", {"text": "required"})
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "DIAGNOSIS", "REPAIR", "AWAITING_PART", "WITH_VENDOR", "TESTING")
        _event(con, job["job_no"], u["username"], "ACTION", text)


def add_part(no, b, u):
    part, cov = (_txt(b.get("part"), 200) or "").upper(), b.get("coverage")
    bad = {}
    if not part:
        bad["part"] = "required"
    if cov not in COVERAGE:
        bad["coverage"] = "choose one"
    cost = None
    if cov == "CHARGEABLE":
        try:
            cost = round(float(b.get("cost")), 2)
            if cost < 0:
                raise ValueError
        except (TypeError, ValueError):
            bad["cost"] = "enter the cost of a chargeable part"
    if bad:
        raise Invalid("Fill in the part.", bad)
    disposal = b.get("disposal") or None
    if disposal and disposal not in DISPOSAL:
        raise Invalid("Choose what happened to the faulty part.", {"disposal": "invalid"})
    if re.search(r"\b(HDD|SSD|HARD ?DISK|DISK)\b", part.upper()) and disposal and disposal != "KEPT BY ONGC (DATA SECURITY)":
        raise Invalid("A faulty hard disk or SSD stays with ONGC (data security).", {"disposal": "must be Kept by ONGC (data security)"})
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "REPAIR", "AWAITING_PART", "WITH_VENDOR", "TESTING")
        pid = _rows(con, """INSERT INTO maint_part (job_no, part, old_serial, new_serial, source, coverage, cost, ref, disposal, added_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING part_id""",
                    (job["job_no"], part, _txt(b.get("old_serial"), 80), _txt(b.get("new_serial"), 80), b.get("source") if b.get("source") in SOURCES else None, cov, cost,
                     _txt(b.get("ref"), 120), disposal, u["username"]))[0]["part_id"]
        _event(con, job["job_no"], u["username"], "PART", f"Part replaced: {part} ({COVERAGE[cov]})", {"part_id": pid})


def part_names(q, u):
    """Part names used on earlier jobs, for the Part box; a new name is simply typed and saved with the part."""
    require_any(u)
    q = re.sub(r"\s+", " ", str(q or "")).strip().upper()
    return {"rows": [r["part"] for r in db.query("SELECT part, count(*) n FROM maint_part WHERE void_reason IS NULL AND part LIKE %s GROUP BY part ORDER BY n DESC, part LIMIT 30",
                                                  [f"%{q}%"])]}


def void_part(no, part_id, reason, u):
    reason = _txt(reason, 300)
    if not reason:
        raise Invalid("Say why this line is wrong.", {"reason": "required"})
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, *OPEN)
        n = con.execute("UPDATE maint_part SET void_reason = %s, voided_by = %s WHERE part_id = %s AND job_no = %s AND void_reason IS NULL", (reason, u["username"], int(part_id), job["job_no"])).rowcount
        if not n:
            raise NotFound("That part line was not found.")
        _event(con, job["job_no"], u["username"], "PART_VOID", f"Part line {part_id} marked as entered by mistake: {reason}")


def wait(no, kind, b, u):
    """Awaiting part / With vendor: the clock of the wait runs separately; the owner gets a delay notice."""
    if kind not in ("AWAITING_PART", "WITH_VENDOR"):
        raise Invalid("Choose the kind of wait.", {"kind": "invalid"})
    detail = {"note": _txt(b.get("note"), 500), "expected": _txt(b.get("expected"), 10)}
    if kind == "WITH_VENDOR":
        detail.update(vendor=_txt(b.get("vendor"), 120), docket=_txt(b.get("docket"), 80))
        if not detail["vendor"]:
            raise Invalid("Enter the vendor.", {"vendor": "required"})
    if detail["expected"]:
        try:
            detail["expected"] = dt.date.fromisoformat(detail["expected"]).isoformat()
        except ValueError:
            raise Invalid("Enter a valid expected date.", {"expected": "invalid date"}) from None
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "REPAIR", "TESTING")
        con.execute("UPDATE maint_job SET wait_since = now(), wait_kind = %s, wait_detail = %s::jsonb WHERE job_no = %s", (kind, json.dumps(detail), job["job_no"]))
        _status(con, job, kind, u["username"], STATUS[kind] + (f": {detail['vendor']}" if detail.get("vendor") else ""), detail)
    return detail


def resume(no, u, note=None):
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "AWAITING_PART", "WITH_VENDOR")
        con.execute("UPDATE maint_job SET wait_total_s = wait_total_s + greatest(0, extract(epoch FROM now() - wait_since))::bigint, wait_since = NULL WHERE job_no = %s", (job["job_no"],))
        _status(con, job, "REPAIR", u["username"], ("Part received" if job["status"] == "AWAITING_PART" else "Back from vendor") + (f": {_txt(note, 300)}" if _txt(note) else ""))


def repair_done(no, u):
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "REPAIR")
        _status(con, job, "TESTING", u["username"], "Repair done, sent to testing")
        con.execute("UPDATE maint_job SET test_result = NULL WHERE job_no = %s", (job["job_no"],))


def test(no, b, u):
    res = b.get("result")
    if res not in ("PASS", "FAIL"):
        raise Invalid("Choose Pass or Fail.", {"result": "required"})
    findings = _txt(b.get("findings"), 4000)
    if not findings:
        raise Invalid("Write the test findings.", {"findings": "required"})
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        _must_be(job, "TESTING")
        allowed = lists(job["kind"])["TEST"]
        checks = {k: v for k, v in (b.get("checks") or {}).items() if k in allowed and v in ("PASS", "FAIL", "NA")}
        if res == "PASS" and any(v == "FAIL" for v in checks.values()):
            raise Invalid("A check failed - the result cannot be Pass.", {"result": "a check failed"})
        con.execute("UPDATE maint_job SET test_checks=%s::jsonb, test_findings=%s, test_result=%s, tested_by=%s, tested_at=now() WHERE job_no=%s",
                    (json.dumps(checks), findings, res, u["username"], job["job_no"]))
        _event(con, job["job_no"], u["username"], "TEST", f"Test {'passed' if res == 'PASS' else 'failed'}: {findings}", {"checks": checks, "result": res})
        if res == "FAIL":
            _status(con, job, "REPAIR", u["username"], "Test failed - back to repair")


# ---------------------------------------------------------------- stage 5: closing report
def close(no, b, u):
    outcome = b.get("outcome")
    if outcome not in OUTCOMES:
        raise Invalid("Choose the final outcome.", {"outcome": "required"})
    resolution = _txt(b.get("resolution"), 4000)
    if not resolution:
        raise Invalid("Write the resolution summary.", {"resolution": "required"})
    with db.write() as con:
        job = _load(con, no)
        _need_work(u, job)
        if outcome == "REPAIRED":
            _must_be(job, "TESTING")
            if job["test_result"] != "PASS":
                raise Conflict("A repaired asset needs a passed test before the report can be closed.", {})
        else:
            _must_be(job, "DIAGNOSIS", "REPAIR", "TESTING")
        if not job["fault_cat"]:
            raise Conflict("Save the diagnosis (stage 2) before the closing report.", {})
        con.execute("UPDATE maint_job SET outcome=%s, resolution=%s, advice=%s, ready_at=now(), closed_by=%s WHERE job_no=%s",
                    (outcome, resolution, _txt(b.get("advice"), 1000), u["username"], job["job_no"]))
        _status(con, job, "READY", u["username"], f"Closing report saved ({OUTCOMES[outcome].lower()}) - ready for hand over")
        pdf = report_pdf(_load(con, no, lock=False), _parts(con, no), con)
        con.execute("UPDATE maint_job SET report_pdf = %s WHERE job_no = %s", (pdf, job["job_no"]))
        _event(con, job["job_no"], u["username"], "REPORT", "Diagnosis report saved (waiting for review)")


def review(no, u):
    if access(u) != "ADMIN":
        _deny("Only an administrator can mark a report reviewed.")
    with db.write() as con:
        job = _load(con, no)
        if job["report_pdf"] is None:
            raise Conflict("This job has no diagnosis report yet.", {})
        if job["reviewed_at"]:
            return
        con.execute("UPDATE maint_job SET reviewed_by = %s, reviewed_at = now() WHERE job_no = %s", (u["username"], job["job_no"]))
        _event(con, job["job_no"], u["username"], "REVIEWED", "Diagnosis report reviewed")


# ---------------------------------------------------------------- stage 6: hand over
def handover(no, b, u):
    _need_desk(u)
    with db.write() as con:
        job = _load(con, no)
        _must_be(job, "READY")
        to_other = b.get("to") == "OTHER"
        if to_other:
            p = _person(b.get("to_cpf"))
            reason = _txt(b.get("reason"), 300)
            bad = {}
            if not p:
                bad["to_cpf"] = "enter the CPF no of the person collecting"
            if not reason:
                bad["reason"] = "why someone else is collecting"
            if bad:
                raise Invalid("Who is collecting?", bad)
            to_cpf, to_name = str(p["cpf_no"]), p["employee_name"]
        else:
            to_cpf, to_name, reason = job["owner_cpf"], job["owner_name"] or "Asset owner", None
        received = job["accessories"] or []
        returned = [a for a in (b.get("accessories_returned") or []) if a in received]
        note = _txt(b.get("accessories_note"), 500)
        if set(received) - set(returned) and not note:
            raise Invalid("Not every accessory received is being returned - say why.", {"accessories_note": "explain the missing accessories"})
        checks = [c for c in (b.get("handover_checks") or []) if c in lists(job["kind"])["HANDOVER"]]
        fb = b.get("feedback")
        fb = int(fb) if str(fb or "").isdigit() and 1 <= int(fb) <= 5 else None
        helpdesk = _txt(b.get("helpdesk"), 80) or "Helpdesk"
        if job["wait_since"]:          # a wait never resumed still counts until now
            con.execute("UPDATE maint_job SET wait_total_s = wait_total_s + greatest(0, extract(epoch FROM now() - wait_since))::bigint, wait_since = NULL WHERE job_no = %s", (job["job_no"],))
        con.execute("""UPDATE maint_job SET handed_to_cpf=%s, handed_to_name=%s, handed_reason=%s, handed_at=now(), handed_engineer=engineer_key, handed_helpdesk=%s,
                         accessories_returned=%s::jsonb, accessories_note=%s, handover_checks=%s::jsonb, feedback=%s, user_remarks=%s WHERE job_no=%s""",
                    (to_cpf, to_name, reason, helpdesk, json.dumps(returned), note, json.dumps(checks), fb, _txt(b.get("user_remarks"), 500), job["job_no"]))
        _status(con, job, "HANDED_OVER", u["username"], f"Handed over to {to_name} - job closed")
        pdf = handover_pdf(_load(con, no, lock=False), con)
        con.execute("UPDATE maint_job SET handover_pdf = %s WHERE job_no = %s", (pdf, job["job_no"]))


def cancel(no, reason, u):
    if access(u) != "ADMIN":
        _deny("Only an administrator can cancel a job.")
    reason = _txt(reason, 300)
    if not reason:
        raise Invalid("Give the reason.", {"reason": "required"})
    with db.write() as con:
        job = _load(con, no)
        _must_be(job, *OPEN)
        con.execute("UPDATE maint_job SET cancel_reason = %s, wait_since = NULL WHERE job_no = %s", (reason, job["job_no"]))
        _status(con, job, "CANCELLED", u["username"], f"Job cancelled: {reason}")


def reopen(no, reason, u):
    if access(u) != "ADMIN":
        _deny("Only an administrator can reopen a job.")
    reason = _txt(reason, 300)
    if not reason:
        raise Invalid("Give the reason.", {"reason": "required"})
    with db.write() as con:
        job = _load(con, no)
        _must_be(job, "READY", "HANDED_OVER")
        if _rows(con, "SELECT 1 FROM maint_job WHERE asset_key = %s AND status = ANY(%s) AND job_no <> %s", (job["asset_key"], list(OPEN), job["job_no"])):
            raise Conflict("This asset already has another open job.", {})
        con.execute("UPDATE maint_job SET ready_at = NULL, test_result = NULL, reviewed_at = NULL, reviewed_by = NULL, handed_at = NULL WHERE job_no = %s", (job["job_no"],))
        _status(con, job, "REPAIR", u["username"], f"Job reopened: {reason}")


def add_photo(no, name, mime, data, u):
    _need_desk(u)
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        raise Invalid("Only JPEG, PNG or WebP pictures.", {"photo": "picture type"})
    if not data or len(data) > PHOTO_MAX:
        raise Invalid("The picture is too large.", {"photo": f"at most {PHOTO_MAX // 1000} KB"})
    with db.write() as con:
        job = _load(con, no)
        _must_be(job, *OPEN)
        if _rows(con, "SELECT count(*) n FROM maint_photo WHERE job_no = %s", (job["job_no"],))[0]["n"] >= 4:
            raise Conflict("A job keeps up to 4 condition photos.", {})
        con.execute("INSERT INTO maint_photo (job_no, name, mime, data, added_by) VALUES (%s,%s,%s,%s,%s)", (job["job_no"], _txt(name, 120), mime, data, u["username"]))
        _event(con, job["job_no"], u["username"], "PHOTO", "Condition photo added")


def photo(no, pid, u):
    job = _visible(no, u)
    r = db.one("SELECT mime, data FROM maint_photo WHERE photo_id = %s AND job_no = %s", [int(pid), job["job_no"]])
    if not r:
        raise NotFound("Photo not found.")
    return r["mime"], bytes(r["data"])


# ---------------------------------------------------------------- reading
def _parts(con_or_none, no):
    sql, p = "SELECT * FROM maint_part WHERE job_no = %s ORDER BY part_id", (no,)
    return _rows(con_or_none, sql, p) if con_or_none is not None else db.query(sql, list(p))


def _visible(no, u):
    require_any(u)
    job = db.one("SELECT * FROM maint_job WHERE job_no = %s", [str(no or "").strip().upper()])
    if not job:
        raise NotFound(f"Job '{no}' was not found.")
    if not _can_see(u, job):
        _deny("This job is not assigned to you.")
    return job


def turnaround(job, now=None):
    now = now or _now()
    end = job.get("ready_at") or job.get("handed_at") or now
    total = max(0, (end - job["received_at"]).total_seconds())
    waiting = (job.get("wait_total_s") or 0) + (max(0, (now - job["wait_since"]).total_seconds()) if job.get("wait_since") else 0)
    return {"total_s": int(total), "net_s": int(max(0, total - waiting)), "wait_s": int(waiting)}


def _overdue(job, now):
    return job["status"] in OPEN and job["status"] != "READY" and (now - job["received_at"]).total_seconds() > PRIORITY_DAYS[job["priority"]] * 86400


def job_detail(no, u):
    job = _visible(no, u)
    now = _now()
    out = {k: v for k, v in job.items() if k not in ("report_pdf", "handover_pdf")}
    out["has_report"], out["has_handover"] = job["report_pdf"] is not None, job["handover_pdf"] is not None
    out["events"] = db.query("SELECT event_id, at, by_user, kind, text, detail FROM maint_event WHERE job_no = %s ORDER BY event_id DESC", [job["job_no"]])
    out["parts"] = _parts(None, job["job_no"])
    out["photos"] = [r["photo_id"] for r in db.query("SELECT photo_id FROM maint_photo WHERE job_no = %s ORDER BY photo_id", [job["job_no"]])]
    out["lists"] = lists(job["kind"])
    out["turnaround"] = turnaround(job, now)
    out["overdue"] = _overdue(job, now)
    out["engineer_name"] = (db.one("SELECT display_name FROM portal_engineer WHERE engineer_key = %s", [job["engineer_key"]]) or {}).get("display_name") if job["engineer_key"] else None
    out["can"] = {"desk": is_desk(u), "work": bool(_can_work(u, job)), "admin": access(u) == "ADMIN"}
    return out


STEP_OF = {"RECEIVED": 0, "DIAGNOSIS": 1, "REPAIR": 2, "AWAITING_PART": 2, "WITH_VENDOR": 2, "TESTING": 3, "READY": 4, "HANDED_OVER": 5}


def card(no, u):
    """Hover card on a job no: the job at a glance (approved demo: samples/Maintenance_Job_Hover_Demo.html). Same visibility as the job card."""
    job = _visible(no, u)
    now = _now()
    ev = db.query("SELECT at, by_user, kind, text, detail FROM maint_event WHERE job_no = %s ORDER BY event_id", [job["job_no"]])
    reached = {}                                   # step -> when it was last reached (a reopened job keeps its latest dates)
    tests = []
    for e in ev:
        d = e["detail"] or {}
        if e["kind"] == "RECEIVED":
            reached[0] = e["at"]
        elif e["kind"] == "STATUS" and d.get("to") in STEP_OF:
            reached[STEP_OF[d["to"]]] = e["at"]
        elif e["kind"] == "TEST":
            tests.append({"at": e["at"], "result": d.get("result")})
    step = STEP_OF.get(job["status"])
    dates = [reached.get(i) if step is not None and i <= step else None for i in range(6)]
    snap = job["snapshot"] or {}
    eng = db.one("SELECT display_name FROM portal_engineer WHERE engineer_key = %s", [job["engineer_key"]]) if job["engineer_key"] else None
    repeat = db.query("""SELECT job_no, received_at, problem_cat, fault_cat, outcome, status, engineer_key FROM maint_job WHERE asset_key = %s AND job_no <> %s
                         AND status <> 'CANCELLED' AND received_at > %s - interval '365 days' ORDER BY received_at DESC LIMIT 6""", [job["asset_key"], job["job_no"], job["received_at"]])
    if access(u) == "ENGINEER":
        repeat = [r for r in repeat if r["engineer_key"] == u.get("engineer_key")]
    last = ev[-1] if ev else None
    received = job["accessories"] or []
    return {
        "job_no": job["job_no"], "status": job["status"], "priority": job["priority"], "kind": job["kind"], "received_at": job["received_at"],
        "overdue": _overdue(job, now), "target_days": PRIORITY_DAYS[job["priority"]], "turnaround": turnaround(job, now),
        "uncollected_days": (now - job["ready_at"]).days if job["status"] == "READY" and job["ready_at"] else None,
        "step": step, "dates": dates,
        "wait": {"kind": job["wait_kind"], "since": job["wait_since"], **(job["wait_detail"] or {})} if job["wait_since"] else None,
        "asset": {"key": job["asset_key"], "make": snap.get("make"), "model": snap.get("model"), "type": snap.get("asset_type"), "serial": snap.get("serial_no"),
                  "hostname": snap.get("hostname"), "coverage": snap.get("coverage"), "cover_ends": snap.get("cover_expiry_date")},
        "owner": {"name": job["owner_name"], "cpf": job["owner_cpf"], "department": snap.get("user_department"),
                  "place": " · ".join(x for x in (snap.get("location_code"), snap.get("floor_area"), snap.get("room")) if x), "mobile": job["mobile"], "ext": job["ext"],
                  "brought_by": job["brought_name"] if job["brought_by"] == "OTHER" else None},
        "problem": {"cat": job["problem_cat"], "text": job["problem_text"], "accessories": received},
        "work": {"engineer": (eng or {}).get("display_name") or job["engineer_key"], "fault": job["fault_cat"], "route": ROUTES.get(job["repair_route"]),
                 "parts": [{"part": p["part"], "coverage": COVERAGE.get(p["coverage"]), "cost": p["cost"]} for p in _parts(None, job["job_no"]) if not p.get("void_reason")],
                 "tests": tests, "outcome": OUTCOMES.get(job["outcome"])},
        "paper": {"noc": job["noc_ticket"], "report": job["report_pdf"] is not None, "reviewed_at": job["reviewed_at"]},
        "handover": {"to": job["handed_to_name"], "other": bool(job["handed_to_cpf"] and job["handed_to_cpf"] != job["owner_cpf"]), "reason": job["handed_reason"],
                     "at": job["handed_at"], "missing": [a for a in received if a not in (job["accessories_returned"] or [])], "feedback": job["feedback"]} if job["handed_at"] else None,
        "cancel_reason": job["cancel_reason"],
        "repeat": repeat,
        "last": {"at": last["at"], "by": last["by_user"], "text": last["text"]} if last else None,
    }


def jobs(f, u):
    """The register: every job the person may see, newest first, plus the figures for the strip at the top."""
    require_any(u)
    where, p = ["TRUE"], []
    if access(u) == "ENGINEER":
        where.append("j.engineer_key = %s"); p.append(u.get("engineer_key") or "\x00")
    st = f.get("status") or "OPEN"
    if st == "OPEN":
        where.append("j.status = ANY(%s)"); p.append(list(OPEN))
    elif st == "CLOSED":
        where.append("j.status IN ('HANDED_OVER','CANCELLED')")
    elif st in STATUS:
        where.append("j.status = %s"); p.append(st)
    if f.get("kind") in KINDS:
        where.append("j.kind = %s"); p.append(f["kind"])
    if f.get("engineer"):
        where.append("j.engineer_key = %s"); p.append(f["engineer"])
    flag = f.get("flag")
    if flag == "NOC":
        where.append("j.noc_ticket IS NULL AND j.status <> 'CANCELLED'")
    elif flag == "REVIEW":
        where.append("j.report_pdf IS NOT NULL AND j.reviewed_at IS NULL")
    elif flag == "UNCOLLECTED":
        where.append(f"j.status = 'READY' AND j.ready_at < now() - interval '{UNCOLLECTED_DAYS} days'")
    q = re.sub(r"\s+", " ", str(f.get("q") or "")).strip().upper()
    if q:
        like = f"%{q}%"
        where.append("(j.job_no ILIKE %s OR coalesce(j.noc_ticket,'') ILIKE %s OR coalesce(j.owner_cpf,'') = %s OR j.asset_key ILIKE %s OR coalesce(j.snapshot->>'serial_no','') ILIKE %s "
                     "OR coalesce(j.snapshot->>'hostname','') ILIKE %s OR coalesce(j.owner_name,'') ILIKE %s)")
        p += [like, like, q, like, like, like, like]
    # rows=0: only the figures for the strip (the page lists jobs through the shared register, /api/registers/maint)
    rows = [] if f.get("rows") == "0" else db.query("SELECT j.job_no, j.received_at, j.kind, j.asset_key, j.snapshot->>'serial_no' AS serial_no, j.snapshot->>'model' AS model, j.snapshot->>'coverage' AS coverage, "
                    "j.owner_name, j.owner_cpf, j.problem_cat, j.noc_ticket, j.engineer_key, j.status, j.priority, j.outcome, j.ready_at, j.handed_at, j.wait_since, j.wait_total_s, "
                    "j.report_pdf IS NOT NULL AS has_report, j.reviewed_at FROM maint_job j WHERE " + " AND ".join(where) + " ORDER BY j.received_at DESC LIMIT 1000", p)
    now = _now()
    for r in rows:
        r["overdue"] = _overdue(r, now)
        r["uncollected"] = r["status"] == "READY" and r["ready_at"] and (now - r["ready_at"]).days >= UNCOLLECTED_DAYS
        r["age_days"] = ((r["handed_at"] or now) - r["received_at"]).days
    scope, sp = ("WHERE engineer_key = %s", [u.get("engineer_key") or "\x00"]) if access(u) == "ENGINEER" else ("", [])
    k = db.one(f"""SELECT count(*) FILTER (WHERE status = ANY(%s)) open, count(*) FILTER (WHERE status IN ('AWAITING_PART','WITH_VENDOR')) waiting,
                   count(*) FILTER (WHERE status <> 'CANCELLED' AND noc_ticket IS NULL) noc, count(*) FILTER (WHERE report_pdf IS NOT NULL AND reviewed_at IS NULL) review,
                   count(*) FILTER (WHERE status = 'READY' AND ready_at < now() - interval '{UNCOLLECTED_DAYS} days') uncollected,
                   avg(extract(epoch FROM handed_at - received_at) / 86400) FILTER (WHERE status = 'HANDED_OVER' AND handed_at > now() - interval '30 days') avg_days
                   FROM maint_job {scope}""", [list(OPEN), *sp])
    every = db.query(f"SELECT status, priority, received_at FROM maint_job {scope}", sp)
    k["overdue"] = sum(1 for r in every if _overdue(r, now))
    return {"rows": rows, "kpi": k}


def asset_history(asset_key, u):
    """Repair history shown on the asset's own page (only to people who may use the module)."""
    if access(u) == "NONE":
        return {"rows": [], "allowed": False}
    rows = db.query("SELECT job_no, received_at, status, problem_cat, fault_cat, outcome, handed_at, engineer_key FROM maint_job WHERE asset_key = %s ORDER BY received_at DESC",
                    [str(asset_key).upper()])
    if access(u) == "ENGINEER":
        rows = [r for r in rows if r["engineer_key"] == u.get("engineer_key")]
    return {"rows": rows, "allowed": True, "open": next((r["job_no"] for r in rows if r["status"] in OPEN), None)}


def meta(u):
    require_any(u)
    return {"access": access(u), "kinds": list(KINDS), "status": STATUS, "routes": ROUTES, "outcomes": OUTCOMES, "coverage": COVERAGE, "sources": list(SOURCES),
            "disposal": list(DISPOSAL), "priority_days": PRIORITY_DAYS, "uncollected_days": UNCOLLECTED_DAYS,
            "engineers": [{"key": r["engineer_key"], "name": r["display_name"]} for r in db.query(
                "SELECT engineer_key, display_name FROM portal_engineer WHERE source IN ('MAPPED','ROSTER_ONLY') ORDER BY display_name")]}


def summary(u):
    """Reports: turnaround by engineer and asset type, parts by coverage, repeat failures, most-faulty models."""
    if access(u) not in ("ADMIN", "HELPDESK"):
        _deny()
    return {
        "by_engineer": db.query("""SELECT engineer_key, count(*) jobs, round(avg(extract(epoch FROM handed_at - received_at) / 86400)::numeric, 1) avg_days,
                                   round(avg(extract(epoch FROM handed_at - received_at - wait_total_s * interval '1 second') / 86400)::numeric, 1) avg_net_days,
                                   round(avg(feedback)::numeric, 1) feedback FROM maint_job WHERE status = 'HANDED_OVER' GROUP BY 1 ORDER BY 2 DESC"""),
        "by_kind": db.query("""SELECT kind, count(*) jobs, count(*) FILTER (WHERE status = ANY(%s)) open,
                               round(avg(extract(epoch FROM handed_at - received_at) / 86400)::numeric, 1) avg_days FROM maint_job WHERE status <> 'CANCELLED' GROUP BY 1 ORDER BY 2 DESC""", [list(OPEN)]),
        "parts": db.query("SELECT coverage, count(*) parts, sum(cost) cost FROM maint_part WHERE void_reason IS NULL GROUP BY 1 ORDER BY 2 DESC"),
        "repeat": db.query("""SELECT asset_key, max(snapshot->>'model') model, count(*) jobs FROM maint_job WHERE status <> 'CANCELLED' AND received_at > now() - interval '90 days'
                              GROUP BY 1 HAVING count(*) >= 2 ORDER BY 3 DESC LIMIT 50"""),
        "models": db.query("""SELECT snapshot->>'model' model, kind, count(*) jobs FROM maint_job WHERE status <> 'CANCELLED' AND snapshot->>'model' IS NOT NULL
                              GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 20"""),
    }


# ---------------------------------------------------------------- lists (administrators)
def save_list_item(kind, name, item, active, u):
    if access(u) != "ADMIN":
        _deny("Only an administrator can change the lists.")
    item = _txt(item, 120)
    if kind not in KINDS or name not in LISTS or not item:
        raise Invalid("Choose the asset type and list, and type the item.", {"item": "required"})
    with db.write() as con:
        con.execute("""INSERT INTO maint_list (kind, list, item, sort, active) VALUES (%s,%s,%s,(SELECT coalesce(max(sort),0)+10 FROM maint_list WHERE kind=%s AND list=%s),%s)
                       ON CONFLICT (kind, list, item) DO UPDATE SET active = EXCLUDED.active""", (kind, name, item, kind, name, bool(active)))


# ---------------------------------------------------------------- documents (PDF)
def _d(v, with_time=True):
    if not v:
        return "-"
    if isinstance(v, str):
        try:
            v = dt.datetime.fromisoformat(v)
        except ValueError:
            return v
    if isinstance(v, dt.datetime):
        v = v.astimezone()
        return v.strftime("%d-%m-%Y %H:%M") if with_time else v.strftime("%d-%m-%Y")
    return v.strftime("%d-%m-%Y")


def _pdf(title, subtitle, blocks, signatures=None):
    """A plain A4 document: title, sub-line, then blocks of ("h", heading) / ("kv", [(label, value) ...]) / ("p", text) / ("t", header, rows)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ink, petrol, grey = colors.HexColor("#14202B"), colors.HexColor("#0B5D63"), colors.HexColor("#4A5864")
    st_t = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=ink)
    st_s = ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=12, textColor=grey)
    st_h = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=10.5, leading=13, textColor=petrol, spaceBefore=9, spaceAfter=3)
    st_p = ParagraphStyle("p", fontName="Helvetica", fontSize=9, leading=12)
    st_l = ParagraphStyle("l", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=grey)
    esc = lambda s: html.escape(str(s if s is not None else "-")).replace("\n", "<br/>")  # noqa: E731
    story = [Paragraph(esc(title), st_t), Paragraph(esc(subtitle), st_s), Spacer(1, 4)]
    line = Table([[""]], colWidths=[180 * mm], rowHeights=[1])
    line.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1, ink)]))
    story.append(line)
    for b in blocks:
        if b[0] == "h":
            story.append(Paragraph(esc(b[1]), st_h))
        elif b[0] == "p":
            story.append(Paragraph(esc(b[1]), st_p))
        elif b[0] == "kv":
            cells = [[Paragraph(esc(k), st_l), Paragraph(esc(v), st_p)] for k, v in b[1]]
            pairs = [cells[i] + (cells[i + 1] if i + 1 < len(cells) else ["", ""]) for i in range(0, len(cells), 2)]
            t = Table(pairs, colWidths=[30 * mm, 60 * mm, 30 * mm, 60 * mm])
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#D3D8D9")), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
            story.append(t)
        elif b[0] == "t":
            head, rows = b[1], b[2]
            data = [[Paragraph(f"<b>{esc(c)}</b>", st_p) for c in head]] + [[Paragraph(esc(c), st_p) for c in r] for r in rows]
            t = Table(data, repeatRows=1)
            t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, ink), ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#D3D8D9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story.append(t)
    if signatures:
        story.append(Spacer(1, 26))
        t = Table([[f"{s}: ______________________" for s in signatures]], colWidths=[90 * mm] * len(signatures))
        t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
        story.append(t)
    buf = io.BytesIO()

    def foot(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(grey)
        canvas.drawString(15 * mm, 10 * mm, f"ONGC Ankleshwar - IT Maintenance Register - printed {_now():%d-%m-%Y %H:%M}")
        canvas.drawRightString(195 * mm, 10 * mm, f"Page {doc.page}")
        canvas.restoreState()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=title).build(story, onFirstPage=foot, onLaterPages=foot)
    return buf.getvalue()


def _asset_kv(job):
    s = job["snapshot"]
    return [("Asset (CI)", s.get("asset_key")), ("Serial no", s.get("serial_no")), ("Type / model", f"{job['kind'].title()} / {s.get('make') or ''} {s.get('model') or ''}".strip()),
            ("Host name", s.get("hostname") or "-"), ("Owner", f"{job['owner_name'] or '-'}" + (f", CPF {job['owner_cpf']}" if job["owner_cpf"] else "")),
            ("Coverage at receipt", COVERAGE.get(s.get("coverage"), "Out of cover") + (f" till {_d(s.get('cover_expiry_date'), False)}" if s.get("coverage") != "OUT_OF_COVER" else ""))]


def slip_pdf(job):
    return _pdf("IT Maintenance - Receipt Slip", f"Job {job['job_no']} - keep this slip to collect your asset", [
        ("kv", [("Job no", job["job_no"]), ("Received on", _d(job["received_at"])), *_asset_kv(job),
                ("Brought by", "Self" if job["brought_by"] == "SELF" else f"{job['brought_name']} (on behalf of the owner)"), ("Contact", f"{job['mobile']}" + (f" / ext {job['ext']}" if job["ext"] else "")),
                ("Priority", job["priority"].title()), ("Received by", "Helpdesk")]),
        ("h", "Problem reported"), ("p", f"{job['problem_cat']} - {job['problem_text']}"),
        ("h", "Accessories received"), ("p", ", ".join(job["accessories"] or []) + (f"; {job['accessories_other']}" if job["accessories_other"] else "") or "None"),
        ("h", "Condition on receipt"), ("p", job["condition_text"] or "-"),
        ("p", "The user agrees the disk may be formatted if needed; data backup is the user's responsibility." if job["format_consent"] else ""),
        ("p", "Quote the job no for any enquiry. You will be e-mailed when the asset is ready."),
    ], signatures=["Helpdesk", "User / bearer"])


def _checklist_order(kind, tests):
    """Checks in the list's own order (JSONB keeps keys sorted by length, not as entered); retired items go last."""
    order = {t: i for i, t in enumerate(lists(kind)["TEST"])}
    return sorted(tests, key=lambda t: order.get(t, len(order)))


def report_pdf(job, parts, con=None):
    live = [p for p in parts if not p["void_reason"]]
    tests = job["test_checks"] or {}
    actions = _rows(con, "SELECT at, by_user, text FROM maint_event WHERE job_no = %s AND kind = 'ACTION' ORDER BY event_id", (job["job_no"],)) if con is not None else \
        db.query("SELECT at, by_user, text FROM maint_event WHERE job_no = %s AND kind = 'ACTION' ORDER BY event_id", [job["job_no"]])
    t = turnaround(job)
    blocks = [("kv", [("Job no", job["job_no"]), ("NOC ticket no", job["noc_ticket"] or "-"), *_asset_kv(job), ("Received on", _d(job["received_at"])),
                      ("Engineer", job["engineer_key"] or "-"), ("Outcome", OUTCOMES.get(job["outcome"], "-")),
                      ("Turnaround", f"{t['total_s'] / 86400:.1f} days ({t['net_s'] / 86400:.1f} excluding waiting)")]),
              ("h", "Problem reported"), ("p", f"{job['problem_cat']} - {job['problem_text']}"),
              ("h", "Diagnosis"), ("kv", [("Fault", job["fault_cat"] or "-"), ("Repair route", ROUTES.get(job["repair_route"], "-"))]),
              ("p", f"Observations: {job['observations'] or '-'}"), ("p", f"Root cause: {job['root_cause'] or '-'}")]
    if actions:
        blocks += [("h", "Actions taken"), ("t", ["When", "By", "Action"], [[_d(a["at"]), a["by_user"], a["text"]] for a in actions])]
    blocks += [("h", "Parts replaced"), ("t", ["Part", "Old serial", "New serial", "Covered under", "Ref", "Faulty part"],
                                         [[p["part"], p["old_serial"] or "-", p["new_serial"] or "-", COVERAGE[p["coverage"]] + (f" (Rs {p['cost']})" if p["cost"] is not None else ""),
                                           p["ref"] or "-", (p["disposal"] or "-").capitalize().replace("ongc", "ONGC")] for p in live]) if live else ("p", "No parts replaced.")]
    if tests or job["test_findings"]:
        blocks += [("h", "Testing"), ("t", ["Check", "Result"], [[k, {"PASS": "Pass", "FAIL": "Fail", "NA": "N/A"}[tests[k]]] for k in _checklist_order(job["kind"], tests)]) if tests else ("p", ""),
                   ("p", f"Findings: {job['test_findings'] or '-'} (tested by {job['tested_by'] or '-'}, {_d(job['tested_at'])})")]
    blocks += [("h", "Resolution"), ("p", job["resolution"] or "-")]
    if job["advice"]:
        blocks += [("h", "Advice to the user"), ("p", job["advice"])]
    return _pdf(f"Diagnosis Report - Job {job['job_no']}", f"Closed by {job['closed_by'] or '-'} on {_d(job['ready_at'])}", blocks)


def handover_pdf(job, con=None):
    received = job["accessories"] or []
    returned = set(job["accessories_returned"] or [])
    return _pdf(f"Hand-Over Note - Job {job['job_no']}", f"Handed over on {_d(job['handed_at'])}", [
        ("kv", [("Job no", job["job_no"]), ("NOC ticket no", job["noc_ticket"] or "-"), *_asset_kv(job), ("Handed to", job["handed_to_name"] + (f", CPF {job['handed_to_cpf']}" if job["handed_to_cpf"] else "")),
                ("Engineer", job["handed_engineer"] or "-"), ("Helpdesk", job["handed_helpdesk"] or "Helpdesk"), ("Outcome", OUTCOMES.get(job["outcome"], "-"))]),
        *([("p", f"Collected on the owner's behalf: {job['handed_reason']}")] if job["handed_reason"] else []),
        ("h", "Accessories returned"), ("t", ["Accessory", "Returned"], [[a, "Yes" if a in returned else "No"] for a in received]) if received else ("p", "None were received."),
        *([("p", f"Note: {job['accessories_note']}")] if job["accessories_note"] else []),
        ("h", "Hand-over checks"), ("p", ", ".join(job["handover_checks"] or []) or "-"),
        ("h", "Work done"), ("p", job["resolution"] or "-"),
        *([("p", f"User feedback: {job['feedback']} / 5" + (f" - {job['user_remarks']}" if job["user_remarks"] else ""))] if job["feedback"] or job["user_remarks"] else []),
    ], signatures=["Engineer / Helpdesk", "Received by"])


def document(no, which, u):
    job = _visible(no, u)
    if which == "slip":
        return f"Receipt_Slip_{job['job_no']}.pdf", slip_pdf(job)
    if which == "report" and job["report_pdf"] is not None:
        return f"Diagnosis_Report_{job['job_no']}.pdf", bytes(job["report_pdf"])
    if which == "handover" and job["handover_pdf"] is not None:
        return f"Hand_Over_Note_{job['job_no']}.pdf", bytes(job["handover_pdf"])
    raise NotFound("That document does not exist for this job yet.")


# ---------------------------------------------------------------- e-mail to the owner
MAILS = {"RECEIVED": "receipt slip", "DELAY": "delay notice", "READY": "diagnosis report", "CLOSED": "final e-mail with all reports", "REMINDER": "collection reminder"}


def _mail_content(job, what):
    s = job["snapshot"]
    asset = f"{job['kind'].title()} {s.get('asset_key')}"
    hello = f"Dear {job['owner_name'] or 'Sir / Madam'},"
    att = []
    if what == "RECEIVED":
        subject = f"Job {job['job_no']}: your {asset} received for repair"
        text = f"{hello}\n\nYour {asset} has been received at the IT helpdesk on {_d(job['received_at'])}. Job no {job['job_no']}.\nThe receipt slip is attached. We will inform you when it is ready."
        att = [(f"Receipt_Slip_{job['job_no']}.pdf", slip_pdf(job), "application/pdf")]
    elif what == "DELAY":
        w = job["wait_detail"] or {}
        why = f"sent to the vendor ({w.get('vendor')}) for repair" if job["wait_kind"] == "WITH_VENDOR" else "waiting for a replacement part"
        subject = f"Job {job['job_no']}: your {asset} is {why.split(' (')[0]}"
        text = f"{hello}\n\nYour {asset} (job {job['job_no']}) is {why}." + (f" Expected by {_d(dt.date.fromisoformat(w['expected']))}." if w.get("expected") else "") + "\nWe will inform you when it is ready."
    elif what == "READY":
        subject = f"Job {job['job_no']}: repair complete - ready for collection"
        text = f"{hello}\n\nYour {asset} is ready for collection at the IT helpdesk ({OUTCOMES.get(job['outcome'], '').lower()}). The diagnosis report is attached.\nPlease bring the receipt slip or quote the job no."
        att = [(f"Diagnosis_Report_{job['job_no']}.pdf", bytes(job["report_pdf"]), "application/pdf")]
    elif what == "REMINDER":
        subject = f"Reminder - job {job['job_no']}: your {asset} is waiting for collection"
        text = f"{hello}\n\nYour {asset} has been ready for collection at the IT helpdesk since {_d(job['ready_at'])}. Please collect it."
    else:
        subject = f"Job {job['job_no']} closed: your {asset} has been handed over"
        text = f"{hello}\n\nYour {asset} was handed over to {job['handed_to_name']} on {_d(job['handed_at'])}. All reports for this job are attached.\nThank you."
        att = [(f"Receipt_Slip_{job['job_no']}.pdf", slip_pdf(job), "application/pdf")]
        if job["report_pdf"] is not None:
            att.append((f"Diagnosis_Report_{job['job_no']}.pdf", bytes(job["report_pdf"]), "application/pdf"))
        if job["handover_pdf"] is not None:
            att.append((f"Hand_Over_Note_{job['job_no']}.pdf", bytes(job["handover_pdf"]), "application/pdf"))
    body = "<div style='font-family:Arial;font-size:13px'>" + html.escape(text).replace("\n", "<br>") + "<p style='color:#777;font-size:11px'>ONGC Ankleshwar - IT Maintenance Register (automatic message)</p></div>"
    return subject, text, body, att


def notify(no, what, by):
    """E-mail the owner (cc the person who brought it). Never raises: the job is already saved; the result is on the timeline, with Resend."""
    job = db.one("SELECT * FROM maint_job WHERE job_no = %s", [no])
    if not job:
        return {"ok": False, "error": "job not found"}
    cc = [job["brought_email"]] if job["brought_email"] else []
    try:
        cfg = mailer.get_smtp()
        if not cfg.get("enabled"):
            raise mailer.MailError("e-mail is switched off (Administration > E-mail and alerts)")
        subject, text, body, att = _mail_content(job, what)
        mailer.send(job["owner_email"], subject, text, body, attachments=att, cfg=cfg, cc=cc)
        ok, err = True, None
    except Exception as e:  # noqa: BLE001 - a failed e-mail must never undo or block the job
        ok, err = False, str(e)[:300]
    with db.write() as con:
        _event(con, no, by, "MAIL", (f"{MAILS[what].capitalize()} e-mailed to {job['owner_email']}" + (f" (cc {', '.join(cc)})" if cc else "")) if ok
               else f"{MAILS[what].capitalize()} NOT e-mailed to {job['owner_email']}: {err}", {"what": what, "ok": ok})
    return {"ok": ok, "error": err}


def resend(no, what, u):
    job = _visible(no, u)
    if what not in MAILS or (what == "READY" and job["report_pdf"] is None) or (what == "CLOSED" and job["status"] != "HANDED_OVER"):
        raise Invalid("That e-mail cannot be sent for this job.", {"what": "invalid"})
    if what == "DELAY" and not job["wait_kind"]:
        raise Invalid("That e-mail cannot be sent for this job.", {"what": "invalid"})
    if not (is_desk(u) or _can_work(u, job)):
        _deny()
    return notify(job["job_no"], what, u["username"])


def remind_uncollected():
    """Daily: one reminder per job that has been ready for collection for UNCOLLECTED_DAYS or more (and again every UNCOLLECTED_DAYS)."""
    due = db.query(f"""SELECT job_no FROM maint_job WHERE status = 'READY' AND ready_at < now() - interval '{UNCOLLECTED_DAYS} days'
                       AND (reminded_at IS NULL OR reminded_at < now() - interval '{UNCOLLECTED_DAYS} days')""")
    for r in due:
        with db.write() as con:
            con.execute("UPDATE maint_job SET reminded_at = now() WHERE job_no = %s", (r["job_no"],))
        notify(r["job_no"], "REMINDER", "SCHEDULER")
    return len(due)
