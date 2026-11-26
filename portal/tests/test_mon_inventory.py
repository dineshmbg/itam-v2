"""Monitoring inventory: adding real assets, credential NAMES, targets, SNMP safeguard confirmation, switching on/off. Rolled back (conftest.box)."""
import pytest

from portal.app import auth, db, mon, mon_inventory as inv

ALL = {k: True for k in mon.SNMP_SAFEGUARDS}


def _asset(box, host="inv-sw-1", atype="NETWORK_DEVICE", addr="10.0.0.5"):
    return inv.add_asset({"hostname": host, "asset_type": atype, "mgmt_addr": addr}, "T")


def _snmp_target(box, aid):
    inv.add_credential({"ref_name": "inv-snmp-test", "kind": "SNMP_V2C_COMMUNITY"}, "T")
    return inv.save_target(aid, {"adapter": "snmp", "credential_ref": "inv-snmp-test", "interval_s": 60}, "T")


def test_asset_is_manual_and_not_demo(box):
    a = db.one("SELECT origin, is_demo, lifecycle FROM mon.asset WHERE asset_id = %s", [_asset(box)])
    assert (a["origin"], a["is_demo"], a["lifecycle"]) == ("MANUAL", False, "ACTIVE")


@pytest.mark.parametrize("b", [{"hostname": "", "asset_type": "STORAGE"}, {"hostname": "bad name!", "asset_type": "STORAGE"}, {"hostname": "x", "asset_type": "TOASTER"},
                               {"hostname": "x", "asset_type": "STORAGE", "mgmt_addr": "not an address!"}, {"hostname": "x" * 64, "asset_type": "STORAGE"}])
def test_bad_asset_input_is_refused(box, b):
    with pytest.raises(auth.AuthError) as e:
        inv.add_asset(b, "T")
    assert e.value.status == 400


def test_duplicate_host_name_is_a_conflict_not_a_crash(box):
    _asset(box)
    with pytest.raises(auth.AuthError) as e:
        _asset(box)
    assert e.value.status == 409


def test_credential_is_a_name_only(box):
    assert "secret" not in {r["column_name"] for r in db.query("SELECT column_name FROM information_schema.columns WHERE table_schema='mon' AND table_name='credential_ref'")}
    for bad in ("A", "has space", "UPPER-case", "x"):
        with pytest.raises(auth.AuthError):
            inv.add_credential({"ref_name": bad, "kind": "SNMP_V2C_COMMUNITY"}, "T")


def test_adapter_must_suit_the_asset_and_credential(box):
    sw, srv = _asset(box), _asset(box, "inv-srv-1", "PHYSICAL_SERVER", "10.0.0.6")
    inv.add_credential({"ref_name": "inv-winrm-test", "kind": "WINRM_ACCOUNT"}, "T")
    inv.add_credential({"ref_name": "inv-snmp-test", "kind": "SNMP_V2C_COMMUNITY"}, "T")
    for aid, b in ((sw, {"adapter": "windows"}), (srv, {"adapter": "snmp"}), (srv, {"adapter": "hyperv"}),
                   (sw, {"adapter": "snmp", "credential_ref": "inv-winrm-test"}), (sw, {"adapter": "snmp", "credential_ref": "nope-nope"}),
                   (sw, {"adapter": "snmp", "interval_s": 5}), (sw, {"adapter": "snmp", "interval_s": "abc"})):
        with pytest.raises(auth.AuthError):
            inv.save_target(aid, b, "T")
    assert inv.save_target(srv, {"adapter": "windows", "credential_ref": "inv-winrm-test"}, "T")


def test_target_needs_a_management_address(box):
    aid = _asset(box, addr=None)
    with pytest.raises(auth.AuthError):
        inv.save_target(aid, {"adapter": "snmp"}, "T")


def test_new_and_resaved_targets_are_off(box):
    aid = _asset(box)
    tid = _snmp_target(box, aid)
    assert db.one("SELECT enabled FROM mon.target WHERE target_id = %s", [tid])["enabled"] is False


def test_snmp_cannot_be_switched_on_without_all_safeguards_or_a_credential(box):
    aid = _asset(box)
    tid = _snmp_target(box, aid)
    with pytest.raises(auth.AuthError) as e:
        inv.set_enabled(tid, True, "T")
    assert "safeguards" in str(e.value)
    inv.set_safeguards(tid, {**{k: True for k in list(ALL)[:3]}, "confirm": True}, "T")
    with pytest.raises(auth.AuthError):
        inv.set_enabled(tid, True, "T")


def test_confirming_needs_the_explicit_tick_and_known_names(box):
    tid = _snmp_target(box, _asset(box))
    with pytest.raises(auth.AuthError):
        inv.set_safeguards(tid, dict(ALL), "T")
    with pytest.raises(auth.AuthError):
        inv.set_safeguards(tid, {**ALL, "confirm": True, "extra": True}, "T")


def test_full_path_on_then_taking_a_safeguard_back_switches_off(box):
    tid = _snmp_target(box, _asset(box))
    inv.set_safeguards(tid, {**ALL, "confirm": True}, "T")
    assert inv.set_enabled(tid, True, "T")["enabled"] is True
    inv.set_safeguards(tid, {**ALL, "source_acl": False}, "T")
    assert db.one("SELECT enabled FROM mon.target WHERE target_id = %s", [tid])["enabled"] is False


def test_changing_a_target_switches_it_off_again(box):
    aid = _asset(box)
    tid = _snmp_target(box, aid)
    inv.set_safeguards(tid, {**ALL, "confirm": True}, "T")
    inv.set_enabled(tid, True, "T")
    inv.save_target(aid, {"adapter": "snmp", "credential_ref": "inv-snmp-test", "interval_s": 120}, "T")
    assert db.one("SELECT enabled FROM mon.target WHERE target_id = %s", [tid])["enabled"] is False


def test_retiring_an_asset_switches_targets_off_and_deletes_nothing(box):
    aid = _asset(box)
    tid = _snmp_target(box, aid)
    inv.set_safeguards(tid, {**ALL, "confirm": True}, "T")
    inv.set_enabled(tid, True, "T")
    inv.update_asset(aid, {"hostname": "inv-sw-1", "asset_type": "NETWORK_DEVICE", "mgmt_addr": "10.0.0.5", "lifecycle": "RETIRED"}, "T")
    assert db.one("SELECT enabled FROM mon.target WHERE target_id = %s", [tid])["enabled"] is False
    with pytest.raises(auth.AuthError):
        inv.set_enabled(tid, True, "T")


def test_demo_rows_are_untouchable_here(box):
    mon.seed_demo(box)
    d = db.one("SELECT asset_id FROM mon.asset WHERE is_demo LIMIT 1")
    with pytest.raises(auth.AuthError) as e:
        inv.update_asset(d["asset_id"], {"hostname": "x", "asset_type": "STORAGE"}, "T")
    assert e.value.status == 404
    assert all(not a["hostname"].startswith("DEMO") for a in inv.inventory()["assets"])


def test_every_change_route_needs_the_configure_grant(box):
    """A view-only user (and a plain user) is refused by each change route before anything runs."""
    import asyncio
    import types
    from portal.app import routes_mon_inventory as r
    user = {"username": "NOBODY-HERE", "role": "USER", "state": "ok"}
    req = types.SimpleNamespace(state=types.SimpleNamespace(user=user, body={}), path_params={"asset_id": 1, "target_id": 1}, client=None, headers={})
    for fn in (r.site_add, r.credential_add, r.asset_add, r.asset_edit, r.target_save, r.safeguards_set, r.target_enable):
        with pytest.raises(auth.AuthError) as e:
            asyncio.run(fn(req))
        assert e.value.status == 403, fn.__name__
