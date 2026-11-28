"""The portal's one date format, DD-MM-YYYY (the user's rule, 2026-11-28): exports write it, and the importer reads it back as well as ISO."""
import datetime as dt

from portal.app import export


def test_importer_reads_the_portals_own_format_and_iso():
    import itam_rules as R
    assert R.to_date("07-10-2026") == dt.date(2026, 10, 7) == R.to_date("2026-10-07") == R.to_date("2026-10-07 14:05:00")


def test_csv_export_writes_dd_mm_yyyy():
    t = {"columns": [("pm_date", "PM date"), ("at", "At")], "rows": [{"pm_date": dt.date(2026, 10, 7), "at": dt.datetime(2026, 10, 7, 14, 5)}]}
    assert "07-10-2026,07-10-2026 14:05" in export.csv_bytes(t).decode("utf-8-sig")
