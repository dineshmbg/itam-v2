"""Session log tool for the Server Monitoring Portal planning work.

Source of truth: session-log.json. This script merges new entries into it and
regenerates the markdown files and session-log.xlsx, so the .md and .xlsx never drift.

  python session_log.py add new-entries.json   # merge entries, then render
  python session_log.py render                 # re-render only

new-entries.json may hold any of:
  "log":       [{"who","kind","topic","text", "ts"(optional)}]
  "questions": [{"id","group","priority","question","why","default"}]
  "answers":   {"Q-01": "the user's answer"}      (marks question Answered, logs it)
  "findings":  [{"id","severity","title","evidence","impact","action"}]
  "deliverables": [{"file","purpose","status"}]
"""
import json, sys, pathlib, datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter

D = pathlib.Path(__file__).parent
DB = D / "session-log.json"
now = lambda: datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def load():
    if DB.exists():
        return json.loads(DB.read_text(encoding="utf-8"))
    return {"log": [], "questions": [], "findings": [], "deliverables": []}


def merge(d, new):
    for e in new.get("log", []):
        e.setdefault("ts", now())
        e["id"] = "L-%03d" % (len(d["log"]) + 1)
        d["log"].append(e)
    for key in ("questions", "findings"):
        have = {x["id"]: i for i, x in enumerate(d[key])}
        for x in new.get(key, []):
            x.setdefault("status", "Open")
            x.setdefault("answer", "")
            if x["id"] in have:
                d[key][have[x["id"]]].update(x)
            else:
                d[key].append(x)
    have = {x["file"]: i for i, x in enumerate(d["deliverables"])}
    for x in new.get("deliverables", []):
        if x["file"] in have:
            d["deliverables"][have[x["file"]]].update(x)
        else:
            d["deliverables"].append(x)
    for qid, ans in new.get("answers", {}).items():
        for q in d["questions"]:
            if q["id"] == qid:
                q["status"], q["answer"] = "Answered", ans
        d["log"].append({"id": "L-%03d" % (len(d["log"]) + 1), "ts": now(), "who": "User",
                         "kind": "Answer", "topic": qid, "text": ans})
    return d


def render_md(d):
    out = ["# Session log\n", "Every instruction, question, answer, decision and action in this planning session, in order. "
           "Generated from `session-log.json` by `session_log.py` - do not edit by hand; add entries with `python session_log.py add <file>`. "
           "Same data is in `session-log.xlsx`.\n"]
    for e in d["log"]:
        out.append("### %s · %s · %s · %s - %s\n\n%s\n" % (e["id"], e["ts"], e["who"], e["kind"], e["topic"], e["text"]))
    (D / "00-session-log.md").write_text("\n".join(out), encoding="utf-8")

    out = ["# Open questions and decisions needed\n",
           "Each has a recommended default. If you reply \"accept defaults\", the defaults are used and recorded as assumptions. "
           "Generated from `session-log.json`.\n"]
    groups = {}
    for q in d["questions"]:
        groups.setdefault(q["group"], []).append(q)
    for g, qs in groups.items():
        out.append("## %s\n" % g)
        for q in qs:
            out.append("### %s · %s · %s\n\n- **Question:** %s\n- **Why it matters:** %s\n- **Recommended default:** %s\n- **Answer:** %s\n"
                       % (q["id"], q["priority"], q["status"], q["question"], q["why"], q["default"], q["answer"] or "_pending_"))
    (D / "07-open-questions.md").write_text("\n".join(out), encoding="utf-8")

    out = ["# Findings, conflicts and risks\n",
           "What was found while reading the prompt and inspecting the repository. Evidence is cited so each can be re-checked. "
           "Generated from `session-log.json`.\n",
           "| ID | Severity | Finding | Status |\n|---|---|---|---|"]
    for f in d["findings"]:
        out.append("| %s | %s | %s | %s |" % (f["id"], f["severity"], f["title"], f["status"]))
    out.append("")
    for f in d["findings"]:
        out.append("### %s · %s · %s\n\n- **Evidence:** %s\n- **Impact:** %s\n- **Action / recommendation:** %s\n"
                   % (f["id"], f["severity"], f["title"], f["evidence"], f["impact"], f["action"]))
    (D / "02-findings-conflicts.md").write_text("\n".join(out), encoding="utf-8")


def render_xlsx(d):
    wb = Workbook()
    wb.remove(wb.active)
    sheets = [
        ("Session Log", ["id", "ts", "who", "kind", "topic", "text"], d["log"], [8, 17, 11, 12, 34, 110]),
        ("Open Questions", ["id", "group", "priority", "status", "question", "why", "default", "answer"], d["questions"],
         [8, 22, 10, 10, 60, 50, 50, 40]),
        ("Findings", ["id", "severity", "status", "title", "evidence", "impact", "action"], d["findings"],
         [8, 10, 10, 45, 55, 45, 55]),
        ("Deliverables", ["file", "purpose", "status"], d["deliverables"], [38, 80, 14]),
    ]
    head = PatternFill("solid", fgColor="1E40AF")
    for name, cols, rows, widths in sheets:
        ws = wb.create_sheet(name)
        ws.append([c.upper() for c in cols])
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), head
        for r in rows:
            ws.append([r.get(c, "") for c in cols])
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(D / "session-log.xlsx")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "render"
    d = load()
    if cmd == "add":
        d = merge(d, json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")))
        DB.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    render_md(d)
    render_xlsx(d)
    print("ok: %d log, %d questions, %d findings" % (len(d["log"]), len(d["questions"]), len(d["findings"])))
