"""Maintenance Register routes (see app/maint.py for the rules). E-mails are sent after the change is saved, so a mail failure never undoes it."""
import base64

from starlette.concurrency import run_in_threadpool
from starlette.responses import Response
from starlette.routing import Route

from . import auth, maint
from .web import client_ip, json_response, read, write


def _run(fn):
    return run_in_threadpool(fn)


def _log(request, action, target, detail=None):
    auth.log(request.state.user["username"], client_ip(request), action, target, detail)


async def meta(request):
    return json_response(await _run(lambda: maint.meta(request.state.user)))


async def lookup(request):
    return json_response(await _run(lambda: maint.lookup(request.query_params.get("q"), request.state.user)))


async def suggest(request):
    return json_response(await _run(lambda: maint.suggest(request.query_params.get("q"), request.state.user)))


async def person(request):
    u = request.state.user
    def run():
        maint.require_any(u)
        return maint.person(request.query_params.get("cpf"))
    return json_response(await _run(run))


async def part_names(request):
    return json_response(await _run(lambda: maint.part_names(request.query_params.get("q"), request.state.user)))


async def jobs(request):
    return json_response(await _run(lambda: maint.jobs(dict(request.query_params), request.state.user)))


async def card(request):
    return json_response(await _run(lambda: maint.card(request.path_params["no"], request.state.user)))


async def job(request):
    return json_response(await _run(lambda: maint.job_detail(request.path_params["no"], request.state.user)))


async def summary(request):
    return json_response(await _run(lambda: maint.summary(request.state.user)))


async def history(request):
    return json_response(await _run(lambda: maint.asset_history(request.path_params["key"], request.state.user)))


async def lists(request):
    u = request.state.user
    def run():
        maint.require_any(u)
        k = (request.query_params.get("kind") or "").upper()
        if k not in maint.KINDS:
            raise maint.Invalid("Choose an asset type.", {"kind": "invalid"})
        return maint.lists(k, active_only=request.query_params.get("all") != "1")
    return json_response(await _run(run))


async def document(request):
    name, data = await _run(lambda: maint.document(request.path_params["no"], request.path_params["which"], request.state.user))
    disp = "attachment" if request.query_params.get("download") == "1" else "inline"
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'{disp}; filename="{name}"', "Cache-Control": "no-store"})


async def photo(request):
    mime, data = await _run(lambda: maint.photo(request.path_params["no"], request.path_params["pid"], request.state.user))
    return Response(data, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})


async def receive(request):
    b, u = request.state.body, request.state.user
    no = await _run(lambda: maint.receive(b, u))
    await _run(lambda: _log(request, "MAINT_RECEIVE", no, {"asset": b.get("asset_key")}))
    mail = await _run(lambda: maint.notify(no, "RECEIVED", u["username"]))
    return json_response({"job_no": no, "mail": mail})


def _act(fn, action, mail=None):
    """One POST /api/maint/jobs/{no}/<step> handler: run the step, log it, then send the matching e-mail (if any)."""
    async def handler(request):
        b, u, no = request.state.body, request.state.user, request.path_params["no"].upper()
        out = await _run(lambda: fn(no, b, u))
        await _run(lambda: _log(request, action, no))
        m = await _run(lambda: maint.notify(no, mail, u["username"])) if mail else None
        return json_response({"ok": True, "result": out, "mail": m})
    handler.__name__ = action.lower()
    return handler


async def resend(request):
    b, u = request.state.body, request.state.user
    return json_response(await _run(lambda: maint.resend(request.path_params["no"], b.get("what"), u)))


async def add_photo(request):
    b, u, no = request.state.body, request.state.user, request.path_params["no"]
    try:
        data = base64.b64decode(str(b.get("data") or ""), validate=True)
    except ValueError:
        raise maint.Invalid("The picture could not be read.", {"photo": "invalid"}) from None
    await _run(lambda: maint.add_photo(no, b.get("name"), b.get("mime"), data, u))
    return json_response({"ok": True})


async def save_list(request):
    b, u = request.state.body, request.state.user
    await _run(lambda: maint.save_list_item((b.get("kind") or "").upper(), (b.get("list") or "").upper(), b.get("item"), b.get("active", True), u))
    await _run(lambda: _log(request, "MAINT_LIST", f"{b.get('kind')}/{b.get('list')}", {"item": b.get("item"), "active": b.get("active", True)}))
    return json_response({"ok": True})


P = "/api/maint/jobs/{no}"
routes = [
    Route("/api/maint/meta", read(meta)),
    Route("/api/maint/lookup", read(lookup)),
    Route("/api/maint/suggest", read(suggest)),
    Route("/api/maint/person", read(person)),
    Route("/api/maint/parts", read(part_names)),
    Route("/api/maint/jobs", read(jobs)),
    Route("/api/maint/summary", read(summary)),
    Route("/api/maint/lists", read(lists)),
    Route("/api/maint/lists", write(save_list), methods=["POST"]),
    Route("/api/maint/asset/{key:path}", read(history)),
    Route("/api/maint/receive", write(receive), methods=["POST"]),
    Route(P, read(job)),
    Route(P + "/card", read(card)),
    Route(P + "/doc/{which}", read(document)),
    Route(P + "/photo/{pid:int}", read(photo)),
    Route(P + "/photo", write(add_photo), methods=["POST"]),
    Route(P + "/resend", write(resend), methods=["POST"]),
    Route(P + "/assign", write(_act(lambda no, b, u: maint.assign(no, b.get("engineer_key"), u), "MAINT_ASSIGN")), methods=["POST"]),
    Route(P + "/noc", write(_act(lambda no, b, u: maint.set_noc(no, b.get("noc_ticket"), u), "MAINT_NOC")), methods=["POST"]),
    Route(P + "/diagnose", write(_act(maint.diagnose, "MAINT_DIAGNOSE")), methods=["POST"]),
    Route(P + "/action", write(_act(lambda no, b, u: maint.action(no, b.get("text"), u), "MAINT_ACTION")), methods=["POST"]),
    Route(P + "/part", write(_act(maint.add_part, "MAINT_PART")), methods=["POST"]),
    Route(P + "/part/void", write(_act(lambda no, b, u: maint.void_part(no, b.get("part_id"), b.get("reason"), u), "MAINT_PART_VOID")), methods=["POST"]),
    Route(P + "/wait", write(_act(lambda no, b, u: maint.wait(no, b.get("kind"), b, u), "MAINT_WAIT", mail="DELAY")), methods=["POST"]),
    Route(P + "/resume", write(_act(lambda no, b, u: maint.resume(no, u, b.get("note")), "MAINT_RESUME")), methods=["POST"]),
    Route(P + "/repair-done", write(_act(lambda no, b, u: maint.repair_done(no, u), "MAINT_REPAIR_DONE")), methods=["POST"]),
    Route(P + "/test", write(_act(maint.test, "MAINT_TEST")), methods=["POST"]),
    Route(P + "/close", write(_act(maint.close, "MAINT_CLOSE", mail="READY")), methods=["POST"]),
    Route(P + "/review", write(_act(lambda no, b, u: maint.review(no, u), "MAINT_REVIEW")), methods=["POST"]),
    Route(P + "/handover", write(_act(maint.handover, "MAINT_HANDOVER", mail="CLOSED")), methods=["POST"]),
    Route(P + "/cancel", write(_act(lambda no, b, u: maint.cancel(no, b.get("reason"), u), "MAINT_CANCEL")), methods=["POST"]),
    Route(P + "/reopen", write(_act(lambda no, b, u: maint.reopen(no, b.get("reason"), u), "MAINT_REOPEN")), methods=["POST"]),
]
