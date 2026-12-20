"""Maintenance Register (app/maint.py): the whole job life cycle, job numbering, who may do what, and the e-mails. Every test runs inside the
rolled-back `box` transaction and creates its own assets and engineer - nothing depends on the development data."""
import datetime as dt

import pytest

from portal.app import auth, mailer, maint
from portal.app.edit import Conflict, Invalid

TODAY = dt.date.today()
ENG, ENG2 = "ZZ MAINT ENGINEER", "ZZ OTHER ENGINEER"
ADMIN = {"username": "T_ADMIN", "role": "ADMIN"}
DESK = {"username": "T_DESK", "role": "USER", "maint_access": "HELPDESK", "engineer_key": None}
ENGU = {"username": "T_ENG", "role": "USER", "maint_access": "ENGINEER", "engineer_key": ENG}
OTHER = {"username": "T_OTHER", "role": "USER", "maint_access": "ENGINEER", "engineer_key": ENG2}
NOBODY = {"username": "T_NONE", "role": "USER", "maint_access": "NONE", "engineer_key": ENG}


def _asset(con, key, cls="DESKTOP", typ="OFFICE LAPTOP", cover="WRTY", ends=TODAY + dt.timedelta(days=400), serial=None, host=None, cpf=999001):
    con.execute("""INSERT INTO asset (snapshot_date, asset_key, ci_no, asset_class, asset_type, record_level, is_current, first_seen_date, last_seen_date,
                     serial_no, hostname, cpf_no, user_name, cover_type, cover_expiry_date, engineer_name, make, model)
                   VALUES (%s,%s,%s,%s,%s,'ASSET',1,%s,%s,%s,%s,%s,'TEST OWNER',%s,%s,%s,'HP','ELITEBOOK 840')""",
                (TODAY, key, key, cls, typ, TODAY, TODAY, serial or key + "SN", host, cpf, cover, ends, ENG))


@pytest.fixture()
def env(box, monkeypatch):
    maint.seed_lists(box)
    for k in (ENG, ENG2):
        box.execute("INSERT INTO portal_engineer (engineer_key, display_name, source) VALUES (%s,%s,'DATA_ONLY') ON CONFLICT DO NOTHING", (k, k.title()))
    _asset(box, "ZZMR-LT-1", serial="ZZSERIAL1", host="ZZHOST1")
    _asset(box, "ZZMR-PR-1", cls="PRINTER", typ="PRINTER", cover="AMC")
    _asset(box, "ZZMR-SW-1", cls="SWITCH", typ="L2 SWITCH")
    sent = []
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": True, "host": "x", "from_addr": "itam@x"})
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, html_body=None, attachments=(), cfg=None, cc=(): sent.append({"to": to, "subject": subject, "att": [a[0] for a in attachments], "cc": cc}))
    monkeypatch.setattr(auth, "log", lambda *a, **k: None)
    return {"con": box, "sent": sent}


def _receive(key="ZZMR-LT-1", **over):
    b = {"asset_key": key, "mobile": "98250 12345", "ext": "2234", "problem_cat": "No power", "problem_text": "Dead since Monday",
         "accessories": ["Adapter / charger", "Laptop bag", "Monitor"], "condition_text": "Dent on lid", "format_consent": True}
    b.update(over)
    return maint.receive(b, DESK)


def _events(con, no):
    return [r[0] for r in con.execute("SELECT kind FROM maint_event WHERE job_no = %s ORDER BY event_id", (no,)).fetchall()]


def test_kind_of_maps_register_classes():
    assert maint.kind_of({"asset_class": "DESKTOP", "asset_type": "OFFICE LAPTOP"}) == "LAPTOP"
    assert maint.kind_of({"asset_class": "WORKSTATION", "asset_type": "WORKSTATION"}) == "DESKTOP"
    assert maint.kind_of({"asset_class": "PRINTER", "asset_type": "PRINTER"}) == "PRINTER"
    assert maint.kind_of({"asset_class": "SWITCH", "asset_type": "L2 SWITCH"}) is None
    assert maint.kind_of({"asset_class": "UPS", "asset_type": "UPS"}) == "UPS"
    for cls in ("LAPTOP", "SERVER"):                                  # only desktop/workstation/printer/UPS/scanner classes are handled
        assert maint.kind_of({"asset_class": cls, "asset_type": cls}) is None


def test_lookup_finds_by_serial_host_and_cpf_and_flags_uncovered_types(env):
    assert [r["asset_key"] for r in maint.lookup("zzserial1", DESK)["rows"]] == ["ZZMR-LT-1"]
    assert [r["asset_key"] for r in maint.lookup("ZZHOST1", DESK)["rows"]] == ["ZZMR-LT-1"]
    keys = {r["asset_key"]: r for r in maint.lookup("999001", DESK)["rows"]}
    assert {"ZZMR-LT-1", "ZZMR-PR-1"} <= set(keys) and "ZZMR-SW-1" not in keys     # a switch is not listed at all
    assert not keys["ZZMR-LT-1"]["blocked"] and keys["ZZMR-LT-1"]["kind"] == "LAPTOP"     # desktop-class office laptop keeps laptop lists
    assert "switch" in maint.lookup("ZZMR-SW-1", DESK)["note"]
    assert keys["ZZMR-PR-1"]["coverage"] == "AMC" and keys["ZZMR-LT-1"]["coverage"] == "WARRANTY"


def test_suggest_lists_people_by_cpf_or_name_and_assets_by_serial(env):
    s = maint.suggest("99900", DESK)
    assert {"cpf": "999001", "name": "TEST OWNER", "n": 2} in s["people"]
    assert maint.suggest("test own", DESK)["people"][0]["cpf"] == "999001"
    assert [a["asset_key"] for a in maint.suggest("zzseria", DESK)["assets"]] == ["ZZMR-LT-1"]
    assert maint.suggest("z", DESK) == {"people": [], "assets": []}
    assert maint.suggest("%%", DESK)["assets"] == []                 # LIKE wildcards are matched literally
    _asset(env["con"], "ZZMR-LP-1", cls="LAPTOP", typ="LAPTOP", serial="ZZLAPSER1", cpf=999002)
    assert maint.suggest("zzlapser", DESK)["assets"] == [] and maint.suggest("999002", DESK)["people"] == []
    r = maint.lookup("ZZLAPSER1", DESK)
    assert r["rows"] == [] and "laptop" in r["note"]


def test_receive_numbers_jobs_without_gaps_and_only_lists_of_the_asset_type(env):
    con = env["con"]
    with pytest.raises(Invalid):                    # missing mobile: refused, and no number is used up
        _receive(mobile="")
    a = _receive()
    b = _receive("ZZMR-PR-1", problem_cat="Paper jam", accessories=["Power cord"])
    ya, sa = a.split("-")[1:]
    assert ya == str(dt.date.today().year) and int(b.split("-")[2]) == int(sa) + 1
    job = maint.job_detail(a, ADMIN)
    assert job["status"] == "RECEIVED" and job["received_by"] == DESK["username"]
    assert job["accessories"] == ["Adapter / charger", "Laptop bag"]          # "Monitor" is not a laptop accessory: dropped
    assert "Paper jam" not in job["lists"]["PROBLEM"]
    with pytest.raises(Invalid):
        _receive("ZZMR-PR-1", problem_cat="Battery not charging")             # a laptop problem on a printer
    assert env["sent"] == []                                                   # receive() itself never mails; the route does
    assert _events(con, a) == ["RECEIVED"]


def test_one_open_job_per_asset_and_uncovered_types_refused(env):
    _receive()
    with pytest.raises(Conflict):
        _receive()
    with pytest.raises(Invalid):
        _receive("ZZMR-SW-1", problem_cat="Other")


def test_full_life_cycle_with_reports_and_mails(env):
    con, sent = env["con"], env["sent"]
    no = _receive(brought_by="OTHER", brought_name="P SOLANKI", brought_email="bearer@example.com")
    maint.notify(no, "RECEIVED", "T_DESK")
    assert sent[-1]["att"] == [f"Receipt_Slip_{no}.pdf"] and sent[-1]["cc"] == ["bearer@example.com"]
    assert sent[-1]["to"] == "999001@ongc.co.in"                               # the owner's mailbox comes from the asset's CPF no, never typed
    maint.assign(no, ENG, DESK)
    assert maint.job_detail(no, ENGU)["status"] == "DIAGNOSIS"
    maint.diagnose(no, {"fault_cat": "RAM", "observations": "3 beeps", "root_cause": "RAM failed", "repair_route": "PART"}, ENGU)
    maint.action(no, "Logged warranty case", ENGU)
    maint.wait(no, "AWAITING_PART", {"expected": (TODAY + dt.timedelta(days=2)).isoformat()}, ENGU)
    maint.notify(no, "DELAY", "T_ENG")
    assert "waiting for a replacement part" in sent[-1]["subject"] or "waiting" in sent[-1]["subject"]
    maint.resume(no, ENGU)
    maint.add_part(no, {"part": "RAM 16 GB", "old_serial": "OLD1", "new_serial": "NEW1", "coverage": "WARRANTY", "disposal": "RETURNED TO OEM"}, ENGU)
    with pytest.raises(Invalid):                                               # a faulty disk never leaves ONGC
        maint.add_part(no, {"part": "SSD 512 GB", "coverage": "AMC", "disposal": "RETURNED TO VENDOR"}, ENGU)
    maint.repair_done(no, ENGU)
    maint.test(no, {"result": "FAIL", "findings": "Still beeps", "checks": {"Powers on, no beep codes": "FAIL"}}, ENGU)
    assert maint.job_detail(no, ENGU)["status"] == "REPAIR"                    # failed test goes back to repair
    maint.repair_done(no, ENGU)
    maint.test(no, {"result": "PASS", "findings": "All good", "checks": {"Powers on, no beep codes": "PASS"}}, ENGU)
    maint.close(no, {"outcome": "REPAIRED", "resolution": "RAM replaced", "advice": "Use a padded bag"}, ENGU)   # the NOC ticket no can come later
    job = maint.job_detail(no, ADMIN)
    assert job["status"] == "READY" and job["has_report"] and job["noc_ticket"] is None
    assert maint.jobs({"flag": "NOC"}, ADMIN)["kpi"]["noc"] >= 1
    maint.set_noc(no, "noc-884213", ENGU)
    assert maint.job_detail(no, ADMIN)["noc_ticket"] == "NOC-884213"
    assert maint.document(no, "report", ADMIN)[1][:4] == b"%PDF"
    maint.notify(no, "READY", "T_ENG")
    assert sent[-1]["att"] == [f"Diagnosis_Report_{no}.pdf"]
    with pytest.raises(Invalid):                                               # the bag was received but is not being returned, with no note
        maint.handover(no, {"accessories_returned": ["Adapter / charger"]}, DESK)
    maint.handover(no, {"accessories_returned": ["Adapter / charger", "Laptop bag"], "handover_checks": ["Asset tag intact"], "feedback": "5"}, DESK)
    job = maint.job_detail(no, ADMIN)
    assert job["status"] == "HANDED_OVER" and job["has_handover"] and job["handed_engineer"] == ENG and job["feedback"] == 5
    maint.notify(no, "CLOSED", "T_DESK")
    assert sent[-1]["att"] == [f"Receipt_Slip_{no}.pdf", f"Diagnosis_Report_{no}.pdf", f"Hand_Over_Note_{no}.pdf"]
    maint.review(no, ADMIN)
    assert maint.job_detail(no, ADMIN)["reviewed_by"] == "T_ADMIN"
    assert maint.asset_history("ZZMR-LT-1", DESK)["rows"][0]["job_no"] == no
    _receive()                                                                 # the asset can come back for a new job now


def test_who_may_do_what(env):
    no = _receive()
    with pytest.raises(auth.AuthError):
        maint.jobs({}, NOBODY)
    with pytest.raises(auth.AuthError):
        maint.receive({"asset_key": "ZZMR-PR-1"}, ENGU)                         # engineers do not receive
    maint.assign(no, ENG, DESK)
    with pytest.raises(auth.AuthError):
        maint.job_detail(no, OTHER)                                             # someone else's job
    assert all(r["job_no"] != no for r in maint.jobs({}, OTHER)["rows"])
    assert any(r["job_no"] == no for r in maint.jobs({}, ENGU)["rows"])
    with pytest.raises(auth.AuthError):
        maint.diagnose(no, {"fault_cat": "RAM", "observations": "x", "root_cause": "y", "repair_route": "PART"}, DESK)   # helpdesk does not diagnose
    with pytest.raises(auth.AuthError):
        maint.cancel(no, "mistake", DESK)                                       # administrators only
    maint.cancel(no, "Entered by mistake", ADMIN)
    assert maint.job_detail(no, ADMIN)["status"] == "CANCELLED"


def test_mail_failure_is_recorded_and_never_raises(env, monkeypatch):
    no = _receive()
    monkeypatch.setattr(mailer, "get_smtp", lambda: {"enabled": False})
    r = maint.notify(no, "RECEIVED", "T_DESK")
    assert not r["ok"] and "switched off" in r["error"]
    last = env["con"].execute("SELECT text FROM maint_event WHERE job_no = %s ORDER BY event_id DESC LIMIT 1", (no,)).fetchone()[0]
    assert "NOT e-mailed" in last


def test_not_repairable_closes_without_a_test(env):
    no = _receive()
    maint.assign(no, ENG, ADMIN)
    maint.diagnose(no, {"fault_cat": "Motherboard", "observations": "Burnt", "root_cause": "Liquid", "repair_route": "NOT_REPAIRABLE"}, ADMIN)
    maint.set_noc(no, "NOC-1", ADMIN)
    with pytest.raises(Conflict):
        maint.close(no, {"outcome": "REPAIRED", "resolution": "x"}, ADMIN)      # "repaired" still needs a passed test
    maint.close(no, {"outcome": "NOT_REPAIRABLE", "resolution": "Beyond economical repair"}, ADMIN)
    assert maint.job_detail(no, ADMIN)["status"] == "READY"


def test_checklist_prints_in_list_order(monkeypatch):
    # JSONB returns keys sorted by length; the report must follow the list as the engineer saw it
    monkeypatch.setattr(maint, "lists", lambda kind: {"TEST": ["Powers on", "Wi-Fi", "Every key works"]})
    assert maint._checklist_order("LAPTOP", {"Wi-Fi": "PASS", "Old retired check": "NA", "Every key works": "PASS", "Powers on": "FAIL"}) == \
        ["Powers on", "Wi-Fi", "Every key works", "Old retired check"]


def test_owner_without_cpf_cannot_be_received_and_noc_can_be_set_after_hand_over(env):
    _asset(env["con"], "ZZMR-LT-9", serial="ZZSERIAL9", cpf=None)
    with pytest.raises(Invalid):                                               # no CPF no and nothing typed = no mailbox for the slip
        _receive("ZZMR-LT-9")
    no = _receive("ZZMR-LT-9", owner_email="Someone.Else@ongc.co.in")         # the helpdesk may type or correct it
    assert maint.job_detail(no, ADMIN)["owner_email"].lower() == "someone.else@ongc.co.in"
    assert maint.cpf_mail("072686") == "72686@ongc.co.in" and maint.cpf_mail("") is None and maint.cpf_mail("ABC") is None


def test_part_names_are_upper_case_and_offered_again(env):
    no = _receive()
    maint.assign(no, ENG, DESK)
    maint.diagnose(no, {"fault_cat": maint.lists("LAPTOP")["FAULT"][0], "repair_route": "IN_HOUSE", "observations": "x", "root_cause": "y"}, ADMIN)
    maint.add_part(no, {"part": "ram 8 gb ddr4", "coverage": "AMC"}, ADMIN)
    assert maint.job_detail(no, ADMIN)["parts"][0]["part"] == "RAM 8 GB DDR4"
    assert "RAM 8 GB DDR4" in maint.part_names("ddr4", ADMIN)["rows"]


@pytest.mark.parametrize("role", ["ADMIN", "USER"])
@pytest.mark.parametrize("grant", ["HELPDESK", "ENGINEER", "NONE", None, "absent"])
@pytest.mark.parametrize("eng", [ENG, None])
def test_register_and_job_card_let_in_the_same_people(role, grant, eng):
    """queries.py keeps its own copy of maint.access() (importing it would be circular): the job list and the job card must never disagree."""
    from portal.app import datasets, queries
    u = {"username": "T", "role": role, "engineer_key": eng, **({} if grant == "absent" else {"maint_access": grant})}
    assert queries._maint_access(u) == maint.access(u)
    where = queries.scope_for("maint", datasets.DATASETS["maint"], u)
    for job_eng in (ENG, ENG2, None):
        listed = maint.access(u) != "NONE" and (where is None or (where[0] == "engineer_key = %s" and where[1] == [job_eng]))
        assert listed == bool(maint._can_see(u, {"engineer_key": job_eng}))

def test_register_dataset_matches_rules_and_scopes_by_access(env):
    """The job list is the shared register (dataset "maint"); its copies of the rules must match maint.py, and access follows the module's."""
    from portal.app import auth as _auth, datasets, queries
    assert datasets.MAINT_OPEN == list(maint.OPEN) and datasets.MAINT_STATUS == maint.STATUS
    assert maint.PRIORITY_DAYS == {"NORMAL": 5, "HIGH": 2, "CRITICAL": 1} and maint.UNCOLLECTED_DAYS == 3     # written into _M_ATTENTION
    mine = _receive()
    maint.assign(mine, ENG, DESK)
    theirs = _receive("ZZMR-PR-1", problem_cat="Paper jam", accessories=[])
    maint.assign(theirs, ENG2, DESK)
    args = {"q": "zzmr", "facets": "1"}
    ids = lambda u: {r["id"] for r in queries.list_rows("maint", args, u)["rows"]}  # noqa: E731
    assert ids(ADMIN) == ids(DESK) == {mine, theirs}
    assert ids(ENGU) == {mine} and ids(OTHER) == {theirs}
    res = queries.list_rows("maint", args, DESK)
    assert {i["v"] for i in res["facets"]["job_status"] if i["n"]} == {"DIAGNOSIS"} and {i["v"] for i in res["facets"]["kind"]} == {"LAPTOP", "PRINTER"}
    assert "NOC no pending" in {i["v"] for i in res["facets"]["attention"]}
    assert not queries.list_rows("maint", {**args, "f.job_status": "HANDED_OVER"}, DESK)["rows"]          # the default (open jobs) can be replaced
    with pytest.raises(_auth.AuthError):
        queries.check_access("maint", NOBODY)
    queries.check_access("maint", ENGU)
    with pytest.raises(queries.BadRequest):
        queries.detail("maint", mine, user=ADMIN)                                                           # opened as the job card only


def test_hover_card_summarises_the_job_for_those_who_may_see_it(env):
    first = _receive()
    maint.assign(first, ENG, DESK)
    maint.cancel(first, "booked twice", ADMIN)
    no = _receive()
    maint.assign(no, ENG, DESK)
    maint.diagnose(no, {"fault_cat": maint.lists("LAPTOP")["FAULT"][0], "observations": "x", "root_cause": "y", "repair_route": "VENDOR"}, ENGU)
    maint.wait(no, "WITH_VENDOR", {"vendor": "HP SERVICE", "docket": "D1"}, ENGU)
    c = maint.card(no, ENGU)
    assert c["status"] == "WITH_VENDOR" and c["step"] == 2 and all(c["dates"][:3]) and not any(c["dates"][3:])
    assert c["wait"]["vendor"] == "HP SERVICE" and c["asset"]["serial"] == "ZZSERIAL1" and c["paper"]["noc"] is None
    assert c["work"]["engineer"] == ENG and c["handover"] is None
    assert c["repeat"] == []                                          # a cancelled job is not a repeat repair
    assert maint.card(first, DESK)["step"] is None                    # cancelled: no progress line
    with pytest.raises(auth.AuthError):
        maint.card(no, OTHER)                                         # another engineer's job: same rule as the job card
    with pytest.raises(auth.AuthError):
        maint.card(no, NOBODY)

