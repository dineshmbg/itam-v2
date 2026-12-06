"""Fabricated Maintenance Register jobs, for checking that the register can be trusted (DEV database only).

Every job is driven through the real workflow functions in portal/app/maint.py (receive, assign, diagnose,
wait, part, test, close, review, hand over, cancel, reopen), so the audit trail, rules and PDFs are the
module's own. Afterwards each job's event times are spread over a back-dated timeline and the job's date
columns are re-derived from those events, so the strip at the top (over target, uncollected, average
days) has something to show. Repeat jobs on the same asset are included.

Every fabricated job's problem text starts with "TEST DATA - " so it can be found (and, with the user's
consent, removed) later. Run with the portal's venv Python from the project root:

    portal\\.venv\\Scripts\\python tools\\maint_test_data.py --dev              # the hand-made cases
    portal\\.venv\\Scripts\\python tools\\maint_test_data.py --dev --bulk 1000  # a year of ordinary jobs (--dry-run to try first)
"""
import argparse
import contextlib
import datetime as dt
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from portal.app import config, db, maint  # noqa: E402

U = {"username": "QA.ADMIN", "role": "ADMIN"}
TAG = "TEST DATA - "
ENGINEERS = ["HITESH PARMAR", "HIREN PATEL", "BHAVESH PATEL", "RINKAL PARMAR", "TITUS JOSEPH", "MINHAZ PATEL"]
TYPES = {"DESKTOP": ("DESKTOP", "ALL IN ONE", "WORKSTATION"), "LAPTOP": ("OFFICE LAPTOP",), "PRINTER": ("PRINTER",), "SCANNER": ("SCANNER",),
         "UPS": ("UPS", "NETWORK UPS")}
PARTS = {"DESKTOP": [("SMPS 300W", None), ("RAM 8GB DDR4", None), ("SSD 512GB", "KEPT BY ONGC (DATA SECURITY)")],
         "LAPTOP": [("LAPTOP BATTERY", "RETURNED TO OEM"), ("KEYBOARD (LAPTOP)", None)],
         "PRINTER": [("FUSER ASSEMBLY", "RETURNED TO VENDOR"), ("PICKUP ROLLER", "SCRAPPED")],
         "SCANNER": [("ADF ROLLER KIT", "SCRAPPED")], "UPS": [("SMF BATTERY 12V 7AH", "SCRAPPED"), ("UPS CONTROL CARD", "RETURNED TO VENDOR")]}

# (slot, kind, priority, started days ago, last step days ago, problem no, steps, notes)
# slot: a name shared by jobs on the SAME asset (repeat repairs); jobs on one slot must run oldest first.
S = [
    # ---- repeat asset 1: a desktop whose SMPS keeps failing (2 handed over, 1 open again)
    ("R1", "DESKTOP", "NORMAL", 75, 71, 0, "assign diag:IN_HOUSE part pass close:REPAIRED review handover", "SMPS failed"),
    ("R1", "DESKTOP", "HIGH", 38, 35, 0, "assign diag:PART wait_part resume part pass close:REPAIRED review handover", "same SMPS fault again"),
    ("R1", "DESKTOP", "HIGH", 6, 4, 0, "assign diag:PART wait_part", "third time, part on order"),
    # ---- repeat asset 2: a printer, two paper-jam jobs then a third now ready
    ("R2", "PRINTER", "NORMAL", 60, 57, 1, "assign diag:IN_HOUSE part pass close:REPAIRED review handover", "paper jam"),
    ("R2", "PRINTER", "NORMAL", 25, 20, 1, "assign diag:VENDOR vendor resume pass close:REPAIRED handover_other", "paper jam again"),
    ("R2", "PRINTER", "NORMAL", 3, 1, 1, "assign diag:IN_HOUSE part pass close:REPAIRED", "ready, not yet collected"),
    # ---- repeat asset 3: a UPS - handed over, a cancelled duplicate, then received again
    ("R3", "UPS", "NORMAL", 50, 46, 0, "assign diag:PART wait_part resume part pass close:REPAIRED review handover", "battery backup low"),
    ("R3", "UPS", "NORMAL", 30, 30, 0, "cancel", "booked twice by mistake"),
    ("R3", "UPS", "CRITICAL", 2, 2, 0, "", "server-room UPS, no engineer yet"),
    # ---- one of each open status
    ("A1", "DESKTOP", "NORMAL", 0, 0, 1, "", "just received"),
    ("A2", "DESKTOP", "CRITICAL", 3, 3, 2, "", "over target: critical, unassigned 3 days"),
    ("A3", "LAPTOP", "NORMAL", 1, 0, 0, "assign", "under diagnosis"),
    ("A4", "SCANNER", "HIGH", 4, 3, 0, "assign diag:IN_HOUSE", "under repair, over target (high = 2 days)"),
    ("A5", "PRINTER", "NORMAL", 12, 9, 0, "assign diag:VENDOR vendor", "with vendor 9 days, over target"),
    ("A6", "DESKTOP", "NORMAL", 2, 1, 3, "assign diag:IN_HOUSE done", "testing"),
    ("A7", "LAPTOP", "HIGH", 5, 1, 1, "assign diag:IN_HOUSE fail part done", "failed test once, back in testing"),
    ("A8", "UPS", "NORMAL", 9, 6, 1, "assign diag:IN_HOUSE part pass close:REPAIRED", "ready 6 days, uncollected"),
    ("A9", "DESKTOP", "NORMAL", 7, 4, 4, "assign diag:NOT_REPAIRABLE close:NOT_REPAIRABLE", "not repairable, uncollected"),
    ("A10", "SCANNER", "NORMAL", 3, 1, 1, "assign diag:IN_HOUSE close:NO_FAULT review", "no fault found, reviewed, ready"),
    # ---- closed history
    ("C1", "DESKTOP", "NORMAL", 20, 18, 2, "assign diag:IN_HOUSE pass close:REPAIRED review handover", "OS reload"),
    ("C2", "LAPTOP", "HIGH", 15, 10, 0, "assign diag:VENDOR vendor resume part pass close:REPAIRED review handover_other", "board repair at OEM"),
    ("C3", "PRINTER", "NORMAL", 40, 36, 2, "assign diag:NOT_REPAIRABLE close:RETURNED_UNREPAIRED handover", "returned unrepaired"),
    ("C4", "DESKTOP", "NORMAL", 11, 9, 0, "assign diag:IN_HOUSE part pass close:REPAIRED handover reopen", "reopened after hand over"),
    ("C5", "SCANNER", "NORMAL", 9, 9, 0, "assign cancel", "owner withdrew the request"),
    ("C6", "UPS", "HIGH", 28, 24, 1, "assign diag:PART wait_part resume part pass close:REPAIRED review handover", "ups beeping"),
]


def pick(kind, name, i):
    items = maint.lists(kind)[name]
    return items[i % len(items)]


def assets(kind, n, rng, used):
    rows = db.query("""SELECT a.asset_key, a.cpf_no FROM asset a WHERE a.is_current = 1 AND upper(a.asset_type) = ANY(%s) AND a.cpf_no IS NOT NULL
                       AND NOT EXISTS (SELECT 1 FROM maint_job j WHERE j.asset_key = a.asset_key) ORDER BY a.asset_key""", [list(TYPES[kind])])
    rows = [r for r in rows if r["asset_key"] not in used]
    return rng.sample(rows, n)


def run(no, kind, steps, rng, note):
    job = lambda: db.one("SELECT * FROM maint_job WHERE job_no = %s", [no])  # noqa: E731
    parts = iter(PARTS[kind] * 3)
    marks = [_last(no)]                            # last event id after each step: one step = one point on the timeline
    for st in steps.split():
        step, _, arg = st.partition(":")
        if step == "assign":
            maint.assign(no, rng.choice(ENGINEERS), U)
        elif step == "diag":
            f = pick(kind, "FAULT", rng.randrange(8)) if arg != "NOT_REPAIRABLE" else pick(kind, "FAULT", 0)
            maint.diagnose(no, {"fault_cat": f, "observations": f"{TAG}checked: {f.lower()}", "root_cause": f"{TAG}{note}", "repair_route": arg}, U)
        elif step == "part":
            name, disp = next(parts)
            cov = job()["snapshot"].get("coverage")
            cov = cov if cov in maint.COVERAGE else rng.choice(["STOCK", "CHARGEABLE"])
            maint.add_part(no, {"part": name, "coverage": cov, "cost": rng.choice([850, 1450, 2300, 3900]) if cov == "CHARGEABLE" else None,
                                "source": "OWN STOCK" if cov == "STOCK" else "AMC VENDOR", "old_serial": f"OLD{rng.randrange(10**6):06d}",
                                "new_serial": f"NEW{rng.randrange(10**6):06d}", "disposal": disp}, U)
        elif step == "wait_part":
            maint.wait(no, "AWAITING_PART", {"note": f"{TAG}part indented", "expected": (dt.date.today() + dt.timedelta(days=5)).isoformat()}, U)
        elif step == "vendor":
            maint.wait(no, "WITH_VENDOR", {"vendor": rng.choice(["HP SERVICE CENTRE", "DELL CARE", "CANON AUTHORISED", "APC SERVICE"]),
                                           "docket": f"DKT{rng.randrange(10**5):05d}", "note": f"{TAG}sent for board-level repair"}, U)
        elif step == "resume":
            maint.resume(no, U, "received back")
        elif step in ("pass", "fail", "done"):
            if job()["status"] == "REPAIR":
                maint.repair_done(no, U)
            if step != "done":
                tests = maint.lists(kind)["TEST"]
                checks = {t: "PASS" for t in tests}
                if step == "fail":
                    checks[tests[0]] = "FAIL"
                maint.test(no, {"result": step.upper(), "findings": f"{TAG}{'all checks passed' if step == 'pass' else tests[0] + ' failed'}", "checks": checks}, U)
        elif step == "close":
            maint.close(no, {"outcome": arg, "resolution": f"{TAG}{maint.OUTCOMES[arg]}: {note}", "advice": "Shut down properly; keep vents clear."}, U)
        elif step == "review":
            maint.review(no, U)
        elif step in ("handover", "handover_other"):
            j = job()
            b = {"accessories_returned": j["accessories"], "handover_checks": maint.lists(kind)["HANDOVER"], "feedback": rng.choice([3, 4, 4, 5, 5]),
                 "helpdesk": "QA HELPDESK", "user_remarks": f"{TAG}collected"}
            other = db.one("SELECT cpf_no FROM v_employee_current WHERE cpf_no <> %s ORDER BY cpf_no LIMIT 1 OFFSET %s",
                           [int(j["owner_cpf"] or 0), rng.randrange(200)]) if step == "handover_other" else None
            if other:
                b.update(to="OTHER", to_cpf=str(other["cpf_no"]), reason="Owner on leave, collected by colleague")
            maint.handover(no, b, U)
        elif step == "cancel":
            maint.cancel(no, f"{TAG}{note}", U)
        elif step == "reopen":
            maint.reopen(no, f"{TAG}user reported the same fault the next day", U)
        if rng.random() < 0.75 and step == "assign":    # about a quarter stay without a NOC ticket no
            maint.set_noc(no, f"NOC{rng.randrange(10**6):06d}", U)
        marks.append(_last(no))
    return marks


def _last(no):
    return db.one("SELECT max(event_id) m FROM maint_event WHERE job_no = %s", [no])["m"]


def retime(no, marks, start, end):
    """Spread the job's steps evenly between start and end, then re-derive the date columns from the events."""
    with db.write() as con:
        ev = maint._rows(con, "SELECT event_id, at, kind, detail FROM maint_event WHERE job_no = %s ORDER BY event_id", (no,))
        span = (end - start) / max(1, len(marks) - 1)
        for e in ev:
            e["at"] = start + span * next(i for i, m in enumerate(marks) if e["event_id"] <= m)
            con.execute("UPDATE maint_event SET at = %s WHERE event_id = %s", (e["at"], e["event_id"]))
        col = {"received_at": ev[0]["at"], "updated_at": ev[-1]["at"], "diag_at": None, "tested_at": None, "ready_at": None, "reviewed_at": None,
               "handed_at": None, "wait_since": None}
        total, ws = 0, None
        for e in ev:
            d = e["detail"] or {}
            if e["kind"] == "STATUS":
                if d.get("to") == "DIAGNOSIS" and not col["diag_at"]:
                    col["diag_at"] = e["at"]
                if ws and d.get("from") in ("AWAITING_PART", "WITH_VENDOR"):
                    total += (e["at"] - ws).total_seconds()
                    ws = None
                if d.get("to") in ("AWAITING_PART", "WITH_VENDOR"):
                    ws = e["at"]
                if d.get("to") == "READY":
                    col["ready_at"] = e["at"]
                if d.get("to") == "HANDED_OVER":
                    col["handed_at"] = e["at"]
                if d.get("to") == "REPAIR" and d.get("from") in ("READY", "HANDED_OVER"):     # reopened
                    col["ready_at"] = col["handed_at"] = col["reviewed_at"] = None
            elif e["kind"] == "TEST":
                col["tested_at"] = e["at"]
            elif e["kind"] == "REVIEWED":
                col["reviewed_at"] = e["at"]
            elif e["kind"] == "PART":
                con.execute("UPDATE maint_part SET added_at = %s WHERE part_id = %s", (e["at"], d["part_id"]))
        job = maint._load(con, no)
        col["wait_since"] = ws if job["wait_since"] else None
        for k in ("diag_at", "tested_at", "ready_at", "reviewed_at", "handed_at"):
            if job[k] is None:
                col[k] = None                      # keep NULL where the workflow left it NULL (e.g. reopened, not reviewed)
        con.execute("UPDATE maint_job SET " + ", ".join(f"{k} = %s" for k in col) + ", wait_total_s = %s WHERE job_no = %s", (*col.values(), int(total), no))
        job = maint._load(con, no)                 # the PDFs print dates, so build them again from the moved times
        if job["report_pdf"] is not None:
            con.execute("UPDATE maint_job SET report_pdf = %s WHERE job_no = %s", (maint.report_pdf(job, maint._parts(con, no), con), no))
        if job["handover_pdf"] is not None:
            con.execute("UPDATE maint_job SET handover_pdf = %s WHERE job_no = %s", (maint.handover_pdf(job, con), no))

# ---- bulk mode (--bulk N): a year of ordinary traffic on top of the hand-made cases above
CLOSED = [("assign diag:IN_HOUSE pass close:REPAIRED review handover", 30), ("assign diag:IN_HOUSE part pass close:REPAIRED review handover", 20),
          ("assign diag:PART wait_part resume part pass close:REPAIRED review handover", 12), ("assign diag:VENDOR vendor resume pass close:REPAIRED review handover", 8),
          ("assign diag:IN_HOUSE fail part pass close:REPAIRED review handover", 5), ("assign diag:NOT_REPAIRABLE close:NOT_REPAIRABLE review handover", 4),
          ("assign diag:IN_HOUSE close:NO_FAULT review handover", 4), ("assign diag:IN_HOUSE part pass close:REPAIRED review handover_other", 3),
          ("assign diag:IN_HOUSE pass close:REPAIRED handover", 8), ("cancel", 2), ("assign cancel", 2)]
OPEN_PATHS = [("", 3), ("assign", 3), ("assign diag:IN_HOUSE", 4), ("assign diag:PART wait_part", 3), ("assign diag:VENDOR vendor", 2), ("assign diag:IN_HOUSE done", 2),
              ("assign diag:IN_HOUSE part pass close:REPAIRED", 3), ("assign diag:IN_HOUSE pass close:REPAIRED review", 2)]
KIND_W = {"DESKTOP": 45, "PRINTER": 20, "LAPTOP": 12, "UPS": 13, "SCANNER": 10}


def bulk(n, rng, now):
    """n scenarios in the same shape as S, spread over this year; about 1 in 7 is a repeat on an asset already used."""
    days = (now.date() - dt.date(now.year, 1, 2)).days
    jobs, by_kind = [], {k: [] for k in KIND_W}
    for i in range(n):
        kind = rng.choices(list(KIND_W), list(KIND_W.values()))[0]
        slot = rng.choice(by_kind[kind]) if by_kind[kind] and rng.random() < 0.15 else f"B{i}"
        if slot == f"B{i}":
            by_kind[kind].append(slot)
        jobs.append([slot, kind, rng.choices(["NORMAL", "HIGH", "CRITICAL"], [80, 15, 5])[0], rng.randrange(days), 0, rng.randrange(20)])
    jobs.sort(key=lambda j: -j[3])
    last = {j[0]: j for j in jobs}                         # an asset's newest job is the only one that may still be open
    for j in jobs:
        recent = last[j[0]] is j and j[3] <= 14 and rng.random() < 0.6
        steps = rng.choices(*zip(*(OPEN_PATHS if recent else CLOSED)))[0]
        if recent:
            end_ago = rng.randrange(0, min(j[3], 6) + 1) if "close" in steps else rng.randrange(0, j[3] + 1)
        else:
            end_ago = max(0, j[3] - rng.randint(1, 12 if "vendor" in steps or "wait" in steps else 6))
        j[4] = end_ago
        j += [steps, f"BULK {maint.lists(j[1])['PROBLEM'][j[5] % len(maint.lists(j[1])['PROBLEM'])].lower()}"]
    return [tuple(j) for j in jobs]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dev", action="store_true", help="confirm this is the development database")
    ap.add_argument("--bulk", type=int, metavar="N", help="add N ordinary jobs spread over this year instead of the hand-made set")
    ap.add_argument("--dry-run", action="store_true", help="do everything, print the jobs, then roll back")
    args = ap.parse_args()
    if not args.dev:
        sys.exit("Refusing to run without --dev: this writes fabricated jobs. Never run it against production.")
    # one transaction for the lot: all jobs are saved, or (on any error, or --dry-run) none
    con = psycopg.connect(psycopg.conninfo.make_conninfo(**config.PG, password=db.password(), connect_timeout=8, options="-c application_name=maint-test-data"))
    print(f"Database: {config.PG.get('dbname')} on {config.PG.get('host')}")
    con.execute("SELECT 1")

    @contextlib.contextmanager
    def write():
        with con.transaction():
            yield con

    def rows(sql, params=None):
        with con.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    db.write, db.query, db.one = write, rows, lambda sql, params=None: (rows(sql, params) or [None])[0]
    try:
        mark = TAG + ("BULK" if args.bulk else "")
        if db.one("SELECT 1 FROM maint_job WHERE problem_text LIKE %s LIMIT 1", [mark + "%"]):
            sys.exit(f"These test jobs are already in this database (problem text starts '{mark}'); not adding them twice.")
        rng = random.Random(20261206 + (args.bulk or 0))
        now = maint._now()
        scen = bulk(args.bulk, rng, now) if args.bulk else S
        slots, used = {}, set()
        for slot, kind, *_ in scen:
            if slot not in slots:
                slots[slot] = assets(kind, 1, rng, used)[0]
                used.add(slots[slot]["asset_key"])
        made = []
        for slot, kind, pr, ago, end_ago, pi, steps, note in sorted(scen, key=lambda s: -s[3]):   # oldest first, so job nos follow each other in time
            a = slots[slot]
            acc = maint.lists(kind)["ACCESSORY"][:2]
            other = slot == "A5"
            no = maint.receive({"asset_key": a["asset_key"], "mobile": f"98{rng.randrange(10**8):08d}", "ext": str(rng.randrange(2000, 2999)),
                                "problem_cat": pick(kind, "PROBLEM", pi), "problem_text": f"{TAG}{note}", "priority": pr, "accessories": acc,
                                "condition_text": "Minor scratches on body", "format_consent": rng.random() < 0.5,
                                **({"brought_by": "OTHER", "brought_name": "OFFICE ATTENDANT"} if other else {})}, U)
            marks = run(no, kind, steps, rng, note)
            start = (now - dt.timedelta(days=ago)).replace(hour=9, minute=30) + dt.timedelta(minutes=rng.randrange(420))
            start = min(start, now - dt.timedelta(hours=3))          # "today" jobs must not start in the future
            end = min(max(start, (now - dt.timedelta(days=end_ago)).replace(hour=11) + dt.timedelta(minutes=rng.randrange(300))), now)
            retime(no, marks, start, end)
            made.append((no, slot, kind, db.one("SELECT status FROM maint_job WHERE job_no = %s", [no])["status"], note))
        if args.bulk:
            import collections
            print(dict(collections.Counter(m[3] for m in made)), dict(collections.Counter(m[2] for m in made)))
        else:
            for m in made:
                print(" ".join(f"{x:<14}" for x in m[:4]), m[4])
        if args.dry_run:
            con.rollback()
            print(f"{len(made)} test jobs built and rolled back (dry run).")
        else:
            con.commit()
            print(f"{len(made)} test jobs added.")
    finally:
        con.close()


if __name__ == "__main__":
    main()
