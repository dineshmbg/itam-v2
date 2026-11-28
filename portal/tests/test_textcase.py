"""The portal's text-case rule for reports (mirrors frontend/src/js/core/case.js): Proper Case, except Asset (CI), serial numbers, codes and abbreviations."""
import pytest

from portal.app import textcase as tc


@pytest.mark.parametrize("raw,want", [
    ("RAMESH KUMAR", "Ramesh Kumar"), ("PREVENTIVE MAINTENANCE", "Preventive Maintenance"), ("CPU OVER 90%", "CPU Over 90%"),
    ("CISCO C9200-24PXG", "Cisco C9200-24PXG"), ("ANK_NEWBDG_A_NW", "ANK_NEWBDG_A_NW"), ("A-BULDING-DRILLING-ROOM-3", "A-BULDING-DRILLING-ROOM-3"),
    ("GGS III (CI)", "GGS III (CI)"), ("MR. R. K. SHARMA", "Mr. R. K. Sharma"), ("DATA-CENTRE/STORE", "Data-Centre/Store"), ("UPS", "UPS"), ("CCD SCANNER REQUIRE", "CCD Scanner Require"), ("WRTY", "WRTY"),
    ("john@ongc.co.in", "john@ongc.co.in"), ("ANK-NAS-BACKUP", "ANK-NAS-BACKUP"), ("PM OUTSIDE QUARTER", "PM Outside Quarter"), ("Already mixed Case", "Already mixed Case"), ("", ""),
])
def test_proper_case_rule(raw, want):
    assert tc.proper(raw) == want


def test_headings_are_forced_into_proper_case():
    assert tc.proper("asset key", force=True) == "Asset Key" and tc.proper("Cover expiry date", force=True) == "Cover Expiry Date"


@pytest.mark.parametrize("key", ["asset_key", "serial_no", "oem_serial", "company_email", "ip_address", "hostname", "location_code", "engineer_key"])
def test_identifier_columns_are_never_recased(key):
    assert tc.cell(key, "ANKAON24S2004 ABC") == "ANKAON24S2004 ABC"


def test_other_columns_are_recased_and_non_text_is_untouched():
    assert tc.cell("make", "HEWLETT PACKARD") == "Hewlett Packard" and tc.cell("qty", 5) == 5 and tc.cell("note", None) is None
