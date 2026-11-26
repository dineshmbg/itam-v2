"""Monitoring inventory routes: add/edit real assets, sites, credential NAMES, targets, SNMP safeguard confirmations, switch a target on/off.
Needs the `configure` grant (view to read). Every change is audited. Nothing here contacts a monitored system."""
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, mon_inventory as inv
from .routes_mon import _need
from .web import client_ip, json_response, read, write


def _log(request, action, target, detail=None):
    return run_in_threadpool(auth.log, request.state.user["username"], client_ip(request), action, str(target), detail)


@_need("view")
async def inventory(request):
    return json_response(await run_in_threadpool(inv.inventory))


@_need("configure")
async def site_add(request):
    sid = await run_in_threadpool(inv.add_site, request.state.body, request.state.user["username"])
    await _log(request, "MON_SITE_ADD", sid, {"name": request.state.body.get("name")})
    return json_response({"site_id": sid})


@_need("configure")
async def credential_add(request):
    name = await run_in_threadpool(inv.add_credential, request.state.body, request.state.user["username"])
    await _log(request, "MON_CREDENTIAL_ADD", name, {"kind": request.state.body.get("kind")})    # the name only; there is no secret to log
    return json_response({"ref_name": name})


@_need("configure")
async def asset_add(request):
    b = request.state.body
    aid = await run_in_threadpool(inv.add_asset, b, request.state.user["username"])
    await _log(request, "MON_ASSET_ADD", aid, {"hostname": b.get("hostname"), "asset_type": b.get("asset_type"), "mgmt_addr": b.get("mgmt_addr")})
    return json_response({"asset_id": aid})


@_need("configure")
async def asset_edit(request):
    aid, b = int(request.path_params["asset_id"]), request.state.body
    before = await run_in_threadpool(inv.update_asset, aid, b, request.state.user["username"])
    await _log(request, "MON_ASSET_EDIT", aid, {"before": before, "after": {k: b.get(k) for k in before}})
    return json_response({"asset_id": aid})


@_need("configure")
async def target_save(request):
    aid, b = int(request.path_params["asset_id"]), request.state.body
    tid = await run_in_threadpool(inv.save_target, aid, b, request.state.user["username"])
    await _log(request, "MON_TARGET_SAVE", tid, {"asset_id": aid, "adapter": b.get("adapter"), "interval_s": b.get("interval_s"), "credential_ref": b.get("credential_ref")})
    return json_response({"target_id": tid, "enabled": False, "note": "Saved switched OFF. Switch it on when you are ready."})


@_need("configure")
async def safeguards_set(request):
    tid = int(request.path_params["target_id"])
    out = await run_in_threadpool(inv.set_safeguards, tid, request.state.body, request.state.user["username"])
    await _log(request, "MON_SAFEGUARDS_SET", tid, out)
    return json_response(out)


@_need("configure")
async def target_enable(request):
    tid = int(request.path_params["target_id"])
    out = await run_in_threadpool(inv.set_enabled, tid, bool(request.state.body.get("enabled")), request.state.user["username"])
    await _log(request, "MON_TARGET_ON" if out["enabled"] else "MON_TARGET_OFF", tid, out)
    return json_response(out)


routes = [
    Route("/api/mon/inventory", read(inventory)),
    Route("/api/mon/sites", write(site_add), methods=["POST"]),
    Route("/api/mon/credentials", write(credential_add), methods=["POST"]),
    Route("/api/mon/inventory/assets", write(asset_add), methods=["POST"]),
    Route("/api/mon/inventory/assets/{asset_id:int}", write(asset_edit), methods=["POST"]),
    Route("/api/mon/inventory/assets/{asset_id:int}/target", write(target_save), methods=["POST"]),
    Route("/api/mon/inventory/targets/{target_id:int}/safeguards", write(safeguards_set), methods=["POST"]),
    Route("/api/mon/inventory/targets/{target_id:int}/enable", write(target_enable), methods=["POST"]),
]
