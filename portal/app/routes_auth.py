"""Sign-in, second factor, password, account self-service, administration of users and settings, activity log."""
import re

from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, db, domain
from .web import client_ip, current_user, error, guarded, json_response, public_write, read, write


def _me(user):
    s = auth.settings()
    return {"authenticated": True, "state": user["state"], "user": auth.public_user(user), "idle_timeout_s": s["idle_timeout_min"] * 60, "idle_left_s": user.get("idle_left"),
            "policy": auth.policy_text(), "policy_min": s["pw_min_length"], "is_admin": user["role"] == "ADMIN",
            "is_full_admin": auth.is_full_admin(user), "has_lead_tools": auth.is_lead(user)}


def _set_cookie(request, response, token):
    secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie(auth.COOKIE, token, httponly=True, samesite="strict", secure=secure, path="/")
    return response


async def me(request):
    user = await current_user(request)
    if not user:
        return json_response({"authenticated": False, "policy": auth.policy_text(), "policy_min": auth.settings()["pw_min_length"]})
    return json_response(_me(user))


async def login(request):
    b = request.state.body
    ip = client_ip(request)
    username = str(b.get("username") or "")
    how = domain.login if await run_in_threadpool(domain.route_for, username) == "domain" else auth.login      # decided here, not by the browser
    token = await run_in_threadpool(how, username, str(b.get("password") or ""), ip, request.headers.get("user-agent"))
    user = await run_in_threadpool(auth.session_user, token)
    return _set_cookie(request, json_response(_me(user)), token)


async def start(request):
    """Which password does this user name use? Only changes the label on the sign-in page; /api/auth/login decides again on its own."""
    return json_response({"method": await run_in_threadpool(domain.route_for, str(request.state.body.get("username") or ""))})


async def forgot_password(request):
    """Same answer whether or not the user name exists, has an address, or the mail went - the page must not reveal which accounts exist."""
    await run_in_threadpool(auth.request_password_reset, str(request.state.body.get("username") or ""), client_ip(request))
    return json_response({"ok": True, "message": "If that user name is valid, a temporary password has been e-mailed to the address on the account. "
                          "If the account has no e-mail address, your request has been passed to the portal administrator, who will give you a temporary password."})


async def second_factor(request):
    token = request.cookies.get(auth.COOKIE)
    await run_in_threadpool(auth.verify_second_factor, token, str(request.state.body.get("code") or ""), client_ip(request))
    user = await run_in_threadpool(auth.session_user, token)
    return json_response(_me(user))


async def logout(request):
    user = await current_user(request)
    await run_in_threadpool(auth.logout, request.cookies.get(auth.COOKIE), user["username"] if user else None, client_ip(request))
    r = json_response({"ok": True})
    r.delete_cookie(auth.COOKIE, path="/")
    return r


async def logout_others(request):
    u = request.state.user
    n = await run_in_threadpool(auth.logout_others, u, request.cookies.get(auth.COOKIE))
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "LOGOUT_OTHERS", detail={"sessions": n})
    return json_response({"ended": n})


async def keepalive(request):
    return json_response({"ok": True, "idle_timeout_s": auth.settings()["idle_timeout_min"] * 60})


async def change_password(request):
    b, u = request.state.body, request.state.user
    await run_in_threadpool(auth.change_password, u, str(b.get("current") or ""), str(b.get("new") or ""), request.cookies.get(auth.COOKIE))
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "PASSWORD_CHANGED")
    return json_response(_me(await run_in_threadpool(auth.session_user, request.cookies.get(auth.COOKIE))))


async def totp_begin(request):
    return json_response(await run_in_threadpool(auth.totp_begin, request.state.user))


async def totp_enable(request):
    u = request.state.user
    out = await run_in_threadpool(auth.totp_enable, u, str(request.state.body.get("code") or ""))
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "2FA_ENABLED")
    return json_response(out)


async def totp_disable(request):
    b, u = request.state.body, request.state.user
    await run_in_threadpool(auth.totp_disable, u, str(b.get("password") or ""), str(b.get("code") or ""))
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "2FA_DISABLED")
    return json_response({"ok": True})


async def view_log(request):
    """The browser reports which page a person opened - part of the per-user activity trail."""
    path = re.sub(r"[^\w/#?=&.%|~:-]", "", str(request.state.body.get("path") or ""))[:200]
    await run_in_threadpool(auth.log, request.state.user["username"], client_ip(request), "VIEW", path)
    return json_response({"ok": True})


# ---------------------------------------------------------------- administration
def _lead_limits(actor, target_id=None, changes=None):
    """A Team Leader/SI User reaches Users and security (admin="lead_strict") but must not be able to climb out of the User group: no
    administrator or extended-access accounts (so no password reset / 2FA reset of one), no own account, no granting Administrator or
    extended access. A real administrator is never limited."""
    if auth.is_full_admin(actor):
        return
    if target_id is not None:
        t = db.one("SELECT user_id, role, extended_access FROM portal_user WHERE user_id = %s", [target_id])
        if t and (t["role"] == "ADMIN" or t["extended_access"] or t["user_id"] == actor["user_id"]):
            raise auth.AuthError("A team leader can manage other User accounts only - not an administrator, an account with extended access, or their own.", 403, code="forbidden")
    if changes and (changes.get("role", "USER") != "USER" or changes.get("extended_access")):
        raise auth.AuthError("Only an administrator can make an account an Administrator or give it extended access.", 403, code="forbidden")


async def users_list(request):
    return json_response({"users": await run_in_threadpool(auth.list_users), "settings": await run_in_threadpool(auth.settings, True), "policy": auth.policy_text(), "reset_requests": await run_in_threadpool(auth.reset_requests),
                          "engineers": [r["engineer_key"] for r in await run_in_threadpool(db.query, "SELECT engineer_key FROM portal_engineer ORDER BY 1")]})


async def user_create(request):
    """A manual account for someone not on the CIPL roster (a general ONGC employee, say) - sync_from_roster covers
    everyone who is. `engineer_key` is optional either way."""
    b, u = request.state.body, request.state.user
    _lead_limits(u, changes={"role": b.get("role") or "USER"})
    out = await run_in_threadpool(auth.create_user, b.get("username"), b.get("display_name"), b.get("email"), b.get("role") or "USER", u["username"], b.get("engineer_key") or None)
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "USER_CREATED", out["username"])
    return json_response({**out, "users": await run_in_threadpool(auth.list_users)})


async def user_sync(request):
    u = request.state.user
    out = await run_in_threadpool(auth.sync_from_roster, u["username"])
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "USERS_SYNCED",
                            detail={"created": len(out["created"]), "updated": len(out["updated"]), "skipped": len(out["skipped_no_login"]), "errors": len(out["errors"])})
    return json_response({**out, "users": await run_in_threadpool(auth.list_users)})


async def user_update(request):
    b, u = request.state.body, request.state.user
    uid = int(b.get("user_id"))
    changes_in = {k: b[k] for k in ("role", "extended_access") if k in b}
    await run_in_threadpool(_lead_limits, u, uid, changes_in)
    if uid == u["user_id"] and (b.get("active") is False or (b.get("role") and b["role"] != u["role"])):
        return error(409, "You cannot deactivate or demote your own account.")
    changes = {k: b[k] for k in ("display_name", "email", "role", "active", "unlock", "reset_2fa", "engineer_key", "call_parts_access", "extended_access", "maint_access") if k in b}
    out = await run_in_threadpool(auth.update_user, uid, changes, u["username"], True)
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "USER_UPDATED", out["username"], changes)
    return json_response({"user": out})


async def user_reset_password(request):
    b, u = request.state.body, request.state.user
    await run_in_threadpool(_lead_limits, u, int(b.get("user_id")))
    out = await run_in_threadpool(auth.reset_password, int(b.get("user_id")), u["username"], bool(b.get("email")))
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "PASSWORD_RESET", out["username"],
                            {"emailed_to": out["emailed_to"]} if "emailed_to" in out else None)
    return json_response(out)


async def settings_save(request):
    u = request.state.user
    out = await run_in_threadpool(auth.save_settings, request.state.body.get("settings") or {}, u["username"])
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "SETTINGS_CHANGED", "security", request.state.body.get("settings"))
    return json_response({"settings": out, "policy": auth.policy_text()})


async def domain_get(request):
    return json_response({"domain": await run_in_threadpool(domain.config)})


async def domain_save(request):
    u = request.state.user
    out = await run_in_threadpool(domain.save_config, request.state.body.get("domain") or {}, u["username"])
    await run_in_threadpool(auth.log, u["username"], client_ip(request), "SETTINGS_CHANGED", "domain sign-in", out)
    return json_response({"domain": out})


async def domain_test(request):
    """Tries the values on the form (saved or not). No real password is involved: the controller is asked to bind a made-up account."""
    c = {**domain.config(), **{k: v for k, v in (request.state.body.get("domain") or {}).items() if k in domain.DEFAULTS}}
    try:
        port = int(c["domain_port"])
    except (TypeError, ValueError):
        return error(400, "Port: enter a number.")
    if not str(c["domain_host"] or "").strip():
        return error(400, "Enter the domain controller host first.")
    d = domain.LdapDirectory(str(c["domain_host"]).strip(), port, str(c["domain_netbios"] or "").strip().upper(), [], bool(c["domain_allow_simple"]), ca_pem=str(c.get("domain_ca_pem") or "").strip())
    return json_response(await run_in_threadpool(d.probe))


async def activity_list(request):
    a = dict(request.query_params)
    limit = max(1, min(int(a.get("limit", 100)), 200))
    offset = max(0, int(a.get("offset", 0)))
    parts, params = ["true"], []
    for k, col in (("user", "username"), ("action", "action"), ("hostname", "hostname")):
        if a.get(k):
            parts.append(f"{col} = ANY(%s)")
            params.append([x for x in a[k].split("|") if x])
    if a.get("ok") in ("0", "1"):
        parts.append("ok = %s")
        params.append(a["ok"] == "1")
    for tok in re.findall(r"\S+", (a.get("q") or "").lower())[:6]:
        parts.append("lower(coalesce(username,'') || ' ' || action || ' ' || coalesce(target,'') || ' ' || coalesce(ip,'') || ' ' || coalesce(hostname,'') || ' ' || coalesce(detail::text,'')) LIKE %s")
        params.append("%" + tok.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    w = " AND ".join(parts)

    def run():
        rows = db.query(f"SELECT activity_id AS id, at, username, ip, hostname, action, target, detail, ok FROM portal_activity WHERE {w} ORDER BY activity_id DESC LIMIT %s OFFSET %s", params + [limit, offset])
        out = {"rows": rows, "total": db.one(f"SELECT count(*) AS n FROM portal_activity WHERE {w}", params)["n"]}
        if a.get("facets") == "1":
            out["facets"] = {"user": db.query("SELECT username AS v, count(*) AS n FROM portal_activity WHERE username IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 30"),
                             "action": db.query("SELECT action AS v, count(*) AS n FROM portal_activity GROUP BY 1 ORDER BY 2 DESC LIMIT 30"),
                             "hostname": db.query("SELECT hostname AS v, count(*) AS n FROM portal_activity WHERE hostname IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 30")}
        return out
    return json_response(await run_in_threadpool(run))


routes = [
    Route("/api/auth/me", guarded(me)),
    Route("/api/auth/login", public_write(login), methods=["POST"]),
    Route("/api/auth/start", public_write(start), methods=["POST"]),
    Route("/api/auth/forgot", public_write(forgot_password), methods=["POST"]),
    Route("/api/auth/totp", public_write(second_factor), methods=["POST"]),
    Route("/api/auth/logout", public_write(logout), methods=["POST"]),
    Route("/api/auth/logout-others", write(logout_others), methods=["POST"]),
    Route("/api/auth/keepalive", write(keepalive, mutates=False), methods=["POST"]),
    Route("/api/auth/password", write(change_password, states=("ok", "change_password", "setup_2fa")), methods=["POST"]),
    Route("/api/auth/2fa/begin", write(totp_begin, states=("ok", "setup_2fa")), methods=["POST"]),
    Route("/api/auth/2fa/enable", write(totp_enable, states=("ok", "setup_2fa")), methods=["POST"]),
    Route("/api/auth/2fa/disable", write(totp_disable), methods=["POST"]),
    Route("/api/activity/view", write(view_log, mutates=False), methods=["POST"]),
    Route("/api/admin/users", read(users_list, admin="lead_strict")),
    Route("/api/admin/users/create", write(user_create, admin="lead_strict"), methods=["POST"]),
    Route("/api/admin/users/sync", write(user_sync, admin="strict"), methods=["POST"]),
    Route("/api/admin/users/update", write(user_update, admin="lead_strict"), methods=["POST"]),
    Route("/api/admin/users/reset-password", write(user_reset_password, admin="lead_strict"), methods=["POST"]),
    Route("/api/admin/settings", write(settings_save, admin="strict"), methods=["POST"]),
    Route("/api/admin/domain", read(domain_get, admin="strict")),
    Route("/api/admin/domain/save", write(domain_save, admin="strict"), methods=["POST"]),
    Route("/api/admin/domain/test", write(domain_test, admin="strict", mutates=False), methods=["POST"]),
    Route("/api/admin/activity", read(activity_list, admin="lead_strict")),
]
