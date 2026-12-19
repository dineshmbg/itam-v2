"""The JSON every API answer goes through: the types PostgreSQL returns, and never NaN (browsers cannot read it)."""
import datetime as dt
from decimal import Decimal

import pytest

from portal.app.web import dumps


def test_dumps_database_types():
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    row = {"d": dt.date(2026, 12, 19), "t": dt.datetime(2026, 12, 19, 9, 5, tzinfo=ist), "n": Decimal("1.50"), "s": "अंक", 1: None}
    assert dumps(row).decode() == '{"d":"2026-12-19","t":"2026-12-19T09:05:00+05:30","n":1.5,"s":"अंक","1":null}'


def test_dumps_refuses_nan():
    with pytest.raises(ValueError):
        dumps([float("nan")])
