"""Spreadsheet formula injection: every CSV and Excel export shows a value that starts like a formula as text, never runs it.
Negative numbers and a lone dash stay as they are."""
import csv
import io

import pytest
from openpyxl import load_workbook

from portal.app import export

EVIL = ['=HYPERLINK("http://x","click")', "+cmd|' /C calc'!A0", "-2+3+cmd|' /C calc'!A0", "@SUM(1+1)*cmd|' /C calc'!A0", "\t=1+1", "\r=1+1"]


@pytest.mark.parametrize("v", EVIL)
def test_formula_like_text_is_escaped(v):
    assert export.safe(v) == "'" + v


@pytest.mark.parametrize("v", ["-", "--", "+", "-5", "-1,234.50", "+12%", "ANK-NAS-BACKUP", "10.205.64.1", "", None, 42, -3.5])
def test_ordinary_values_are_left_alone(v):
    assert export.safe(v) == v


def _table():
    return {"title": "Data", "columns": [("model", "Model"), ("note", "Note"), ("qty", "Qty")],
            "rows": [{"model": EVIL[0], "note": "-", "qty": -5}, {"model": EVIL[2], "note": "fine", "qty": 3}]}


def test_csv_export_escapes_every_formula_cell():
    rows = list(csv.reader(io.StringIO(export.csv_bytes(_table()).decode("utf-8-sig"))))
    assert rows[1][0].startswith("'=") and rows[2][0].startswith("'-2+3") and rows[1][1] == "-" and rows[1][2] == "-5"


def test_excel_export_has_no_formula_cells():
    wb = load_workbook(io.BytesIO(export.xlsx_bytes([_table()], "T", kpis=[("Filter", "=1+1")], meta="=evil subtitle")))
    cells = [c for ws in wb.worksheets for row in ws.iter_rows() for c in row]
    assert not any(c.data_type == "f" for c in cells)                          # openpyxl marks formulas with type "f"
    values = [c.value for c in cells if isinstance(c.value, str)]
    assert any(v.startswith("'=HYPERLINK") for v in values) and "'=1+1" in values and "'=evil subtitle" in values
