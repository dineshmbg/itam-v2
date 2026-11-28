"""Monitoring: the Hyper-V adapter - read-only script, strict parser, simulated polling. SYNTHETIC data only. Rolled back (conftest.box)."""
import datetime as dt

import pytest
from conftest import quiet_live_targets

from portal.app import mon, mon_collector, mon_hyperv, mon_transport
from portal.app.mon_windows import ParseError

NOW = dt.datetime(2026, 11, 24, 12, 0, tzinfo=dt.timezone.utc)


def _doc(vms=None, **over):
    d = {"schema": 1, "collected_at": NOW.isoformat(), "host": {"logical_processors": 32, "memory_total_bytes": 1000},
         "vms": vms if vms is not None else [
             {"name": "APP", "state": "Running", "cpu_used_pct": 20.5, "memory_assigned_bytes": 1000, "memory_demand_bytes": 250,
              "oldest_checkpoint": (NOW - dt.timedelta(days=3)).isoformat(), "replication": "Warning"},
             {"name": "TEST", "state": "Off", "cpu_used_pct": 0, "memory_assigned_bytes": 0, "memory_demand_bytes": 0, "oldest_checkpoint": None, "replication": None}]}
    d.update(over)
    return d


def test_script_only_reads():
    assert not mon_hyperv.CHANGING_VERB.search(mon_hyperv.SCRIPT)
    for cmdlet in ("Get-VMHost", "Get-VM", "Get-VMSnapshot", "Get-VMReplication"):
        assert cmdlet in mon_hyperv.SCRIPT


def test_parse_labels_every_vm_and_leaves_absent_things_absent():
    facts, samples = mon_hyperv.parse(_doc(), NOW)
    by = {(m, i): (v, u, q) for m, i, v, u, q in samples}
    assert by[("vm_state", "APP")] == (1.0, "state", "ok") and by[("vm_state", "TEST")][0] == 0.0
    assert by[("vm_cpu_used_pct", "APP")][0] == 20.5 and by[("vm_memory_used_pct", "APP")][0] == 25.0
    assert by[("checkpoint_age", "APP")][0] == pytest.approx(3.0) and by[("replication_health", "APP")][0] == 0.5
    assert ("vm_cpu_used_pct", "TEST") not in by and ("checkpoint_age", "TEST") not in by and ("replication_health", "TEST") not in by     # absent, never zero
    assert facts["vm_state@TEST"] == "Off" and facts["hv_vm_count"] == "2" and facts["hv_logical_processors"] == "32"


def test_a_refused_vm_list_is_denied_not_empty():
    _, samples = mon_hyperv.parse(_doc(vms={"error": "denied"}), NOW)
    assert samples == [("vm_state", "", None, "state", "denied")]


@pytest.mark.parametrize("bad", [
    _doc(vms=[{"name": "x; Stop-VM *", "state": "Running"}]), _doc(vms=[{"name": "ok", "state": "Running", "cpu_used_pct": "high"}]),
    _doc(vms=[{"name": "ok", "state": "Off", "replication": "Fine"}]), _doc(vms=[{"name": "ok", "state": "Off", "oldest_checkpoint": "long ago"}]),
    _doc(vms="many"), {"schema": 9}, "garbage",
])
def test_hostile_or_broken_documents_are_rejected(bad):
    with pytest.raises(ParseError):
        mon_hyperv.parse(bad, NOW)


def _hv_target(box):
    mon.set_mode("demo", "T")
    mon.ensure_sample_partitions(box, NOW.date(), 1)
    quiet_live_targets(box)
    box.execute("UPDATE mon.target SET last_poll_at = NULL, last_ok_at = NULL, last_error = NULL, consecutive_failures = 0")
    return next(t for t in mon_collector.due_targets(box) if t["adapter"] == "hyperv")


def test_simulated_hyperv_polling_stores_vm_series(box):
    t = _hv_target(box)
    assert t["hostname"] == "DEMO-HV-01" and mon_collector.poll_target(box, t, NOW) is True
    got = {r[0]: r[1] for r in box.execute("SELECT metric, value FROM mon.sample WHERE asset_id = %s", (t["asset_id"],)).fetchall()}
    assert got["vm_state@DEMO-VM-TEST"] == 0.0 and got["vm_state@DEMO-VM-APP"] == 1.0
    assert got["checkpoint_age@DEMO-VM-OLD"] == pytest.approx(45.0) and "checkpoint_age@DEMO-VM-APP" not in got
    assert got["replication_health@DEMO-VM-OLD"] == 0.5
    assert box.execute("SELECT DISTINCT source FROM mon.sample WHERE asset_id = %s", (t["asset_id"],)).fetchall() == [("simulated",)]


def test_a_non_hyperv_simulated_host_cannot_answer_for_hyperv(box):
    with pytest.raises(mon_transport.TransportError):
        mon_transport.SimTransport().run({"hostname": "DEMO-SRV-DB", "adapter": "hyperv", "options": {}}, "", NOW)


def test_real_hyperv_target_fails_honestly(box):
    quiet_live_targets(box)      # only this test's own target may be due
    a = box.execute("INSERT INTO mon.asset (hostname, asset_type, origin) VALUES ('REAL-HV','HYPERVISOR','CONFIGURED') RETURNING asset_id").fetchone()[0]
    box.execute("INSERT INTO mon.target (asset_id, adapter, interval_s, enabled) VALUES (%s,'hyperv',60,TRUE)", (a,))
    t = next(x for x in mon_collector.due_targets(box) if x["asset_id"] == a)
    assert mon_collector.poll_target(box, t, NOW) is False
    assert "not implemented" in box.execute("SELECT last_error FROM mon.target WHERE asset_id = %s", (a,)).fetchone()[0]
