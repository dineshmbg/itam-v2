"""The colour code of every Excel and PDF report: one word has one colour everywhere, only status columns are coloured, and the key is on the report."""
import io

from openpyxl import load_workbook

from portal.app import endpoint_report as er, export, inventory_match as im, trend_investigation as ti

T = {"title": "Calls", "columns": [("call_no", "Call"), ("call_status", "Status"), ("priority", "Priority"), ("remark", "Remark")],
     "rows": [{"call_no": "1", "call_status": "OPEN", "priority": "P1", "remark": "open"}, {"call_no": "2", "call_status": "CLOSED", "priority": "ODD", "remark": None}]}


def test_colour_of_stored_codes_and_report_words():
    c = export.colour_of
    assert [c("cover_status", v) for v in ("EXPIRED", "EXPIRING_90D", "ACTIVE", "REMOVED")] == ["R", "Y", "G", "X"]
    assert c("pm_status", "Completed late") == c("pm_status", "DONE_OUTSIDE_QUARTER") == "Y" and c("asset_status", "IN_STORE") == "B"
    assert c("pc_agent", "No") == "R" and c("pc_agent", "Not checked") == "X" and c("status", "No") is None
    assert c("remark", "OPEN") is None and c("status", "something new") is None and c("status", None) is None
    words = [w for ws in export._WORDS.values() for w in ws]
    assert len(words) == len(set(words))                      # one word never has two colours


def test_every_result_word_of_the_protection_reports_has_a_colour():
    for key, values in (("result", er.RESULTS), ("cmp", er.CMP), ("final", ti.CATS), ("prot", ti.PROT), ("state", im._ORDER), ("priority", (im.HIGH, im.MEDIUM, im.LOW))):
        assert [v for v in values if not export.colour_of(key, v)] == []


def test_excel_cells_and_key():
    wb = load_workbook(io.BytesIO(export.xlsx_bytes([T], "Calls")))
    ws = wb["Calls"]
    rgb = lambda cell: cell.fill.fgColor.rgb[-6:] if cell.fill.fill_type else None      # noqa: E731
    assert [[rgb(c) for c in row] for row in ws.iter_rows(min_row=2)] == [[None, "FFE08A", "F4B6B0", None], [None, "BFE3C6", None, None]]
    assert ws["B2"].value == "Raised"                         # the word always stays: a black-and-white print is still readable
    key = {r[0].value: rgb(r[0]) for r in wb["Summary"].iter_rows()}
    assert "What the colours mean" in key and {key[n] for n in ("Red", "Yellow", "Blue", "Green", "Grey")} == {v[1] for v in export.COLOURS.values()}
    plain = load_workbook(io.BytesIO(export.xlsx_bytes([{**T, "columns": T["columns"][:1]}], "Calls")))
    assert "What the colours mean" not in [r[0].value for r in plain["Summary"].iter_rows()]


def test_pdf_still_builds_with_many_coloured_rows():
    assert export.pdf_bytes("Calls", tables=[{**T, "rows": T["rows"] * 300}])[:4] == b"%PDF"
